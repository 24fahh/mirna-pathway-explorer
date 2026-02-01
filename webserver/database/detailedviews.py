import json
import re
from pathlib import Path

from django.conf import settings
from django.http import Http404, JsonResponse
from django.views.generic import TemplateView

#------------------------------------------------------------
# SIGNIFICANT FILE HELPERS
#------------------------------------------------------------
def _sig_by_mirna_file(species: str, mirna_slug: str) -> Path:
    base = Path(settings.FINAL_RESULTS_DIR) / "significant_by_mirna" / species
    if not base.exists():
        raise Http404(f"significant_by_mirna folder not found: {base}")

    fp = base / f"{mirna_slug}.json"
    if not fp.exists():
        # no results for this miRNA is normal
        return None
    return fp
# ------------------------------------------------------------
# PATHS
# ------------------------------------------------------------
SIGNIFICANT_DIR = Path(getattr(settings, "SIGNIFICANT_MIRNAS_DIR", ""))
TARGETS_DIR = Path(getattr(settings, "TARGETS_DIR", ""))


# ------------------------------------------------------------
# DATATABLES HELPERS
# ------------------------------------------------------------ 
def _get_datatables_paging(request):
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))
    search_value = request.GET.get("search[value]", "").strip()
    return draw, start, length, search_value


def _get_datatables_ordering(request, col_map, default):
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")
    field = col_map.get(order_col, default)
    reverse = (order_dir == "desc")
    return field, reverse


def _safe_sort(rows, field, reverse=False):
    def keyfn(x):
        v = x.get(field)

        # Always push None/empty to the end
        if v is None or v == "":
            return (1, 0, "")

        # If it's already numeric, sort numerically
        if isinstance(v, (int, float)):
            return (0, 0, float(v))

        # Try to coerce numeric strings ("0.03", "17.2709")
        if isinstance(v, str):
            try:
                return (0, 0, float(v))
            except ValueError:
                return (0, 1, v.lower())

        # Fallback: string comparison for any other type
        return (0, 1, str(v).lower())

    return sorted(rows, key=keyfn, reverse=reverse)



# ------------------------------------------------------------
# JSON NORMALIZATION
# ------------------------------------------------------------
def _parse_reference(reference_str: str) -> dict:
    """
    'reference' is a JSON string in your significant_mirnas entries.
    Also may contain "super-categories": "set(['..','..'])" (not JSON),
    so normalize it to a list if possible.
    """
    if not reference_str:
        return {}

    try:
        ref = json.loads(reference_str)
    except Exception:
        return {"raw": reference_str}

    sc = ref.get("super-categories")
    if isinstance(sc, str):
        m = re.match(r"^set\(\[(.*)\]\)$", sc.strip())
        if m:
            tokens = re.findall(r"'([^']+)'", m.group(1))
            if tokens:
                ref["super-categories"] = tokens
    return ref


def _normalize_significant_record(r: dict) -> dict:
    ref = _parse_reference(r.get("reference", ""))

    return {
        "mirna": r.get("mirna", ""),
        "database": r.get("database", ""),
        "evidence": r.get("evidence", ""),
        "hits": r.get("hits", 0),
        "expected_hits": r.get("expected-hits", 0),
        "p_value": r.get("p-value", None),
        "targets": r.get("targets", ""),
        "reference": ref,
        "pathway_id": ref.get("id", ""),
        "pathway_name": ref.get("name", ""),
        "namespace": ref.get("namespace", ""),
    }


def _iter_significant_files(species: str):
    base = SIGNIFICANT_DIR / species
    if not base.exists():
        raise Http404(f"significant_mirnas folder not found: {base}")
    return sorted(base.glob("*.json"))


def _iter_records_from_significant_file(fp: Path):
    """
    Each GO_*.json is a JSON list of dicts.
    Yield normalized records.
    """
    try:
        with fp.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        return

    if isinstance(payload, dict):
        # if wrapped
        payload = payload.get("data", []) if "data" in payload else [payload]

    if not isinstance(payload, list):
        return

    for item in payload:
        if isinstance(item, dict):
            yield _normalize_significant_record(item)


# ------------------------------------------------------------
# HTML VIEWS (no DB)
# ------------------------------------------------------------
class MirnaDetailView(TemplateView):
    template_name = "mirna_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["mirna_name"] = kwargs.get("name")
        ctx["species"] = self.request.GET.get("species", "hsa")
        return ctx


class PathwayDetailView(TemplateView):
    template_name = "pathway_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["pathway_key"] = kwargs.get("name")
        ctx["species"] = self.request.GET.get("species", "hsa")
        return ctx


# ------------------------------------------------------------
# TARGETS (miRNA detail: table 1)
# ------------------------------------------------------------
def _targets_file_for_mirna(species: str, mirna_slug: str) -> Path:
    """
    Your example shows:
      final_results/targets/hsa/m-4373.json
    So the URL slug param "name" for mirna detail should be like "m-4373".
    """
    base = TARGETS_DIR / species
    if not base.exists():
        raise Http404(f"targets folder not found: {base}")

    fp = base / f"{mirna_slug}.json"
    if not fp.exists():
        raise Http404(f"targets file not found: {fp}")
    return fp


def _evidence_from_target_flags(item: dict) -> str:
    """
    Convert boolean flags in targets JSON to an evidence label string.
    Example item:
      {"union": true, "miRTarBase_strong": false, "miRTarBase_all": false, "intersection": true, "target": "PLAA"}
    Evidence column should reflect which evidence datasets were true.
    """
    # Prefer specific evidence sources first
    ev_keys = ["miRTarBase_strong", "miRTarBase_all", "union", "intersection"]
    present = [k for k in ev_keys if item.get(k) is True]
    return ",".join(present) if present else ""


def mirna_targets_api(request, name):
    """
    miRNA detail - Targets table (target + evidence).
    Reads ONE file: targets/<species>/<name>.json (fast).
    """
    species = request.GET.get("species", "hsa")
    fp = _targets_file_for_mirna(species, name)

    draw, start, length, search_value = _get_datatables_paging(request)

    try:
        with fp.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        raise Http404(f"could not read targets json: {fp}")

    if isinstance(payload, dict):
        payload = payload.get("data", []) if "data" in payload else []

    if not isinstance(payload, list):
        payload = []

    rows = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        target = item.get("target")
        if not target:
            continue
        rows.append({
            "target": target,
            "evidence": _evidence_from_target_flags(item),
        })

    # search
    if search_value:
        sv = search_value.lower()
        rows = [r for r in rows if sv in r["target"].lower() or sv in (r["evidence"] or "").lower()]

    # order: 0 target, 1 evidence
    col_map = {"0": "target", "1": "evidence"}
    order_field, reverse = _get_datatables_ordering(request, col_map, default="target")
    rows = _safe_sort(rows, order_field, reverse=reverse)

    records_total = len(payload)
    records_filtered = len(rows)
    data = rows[start:start + length]

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": data,
    })

# ------------------------------------------------------------
# SIGNIFICANT PATHWAYS (miRNA detail: table 2)
# ------------------------------------------------------------
def mirna_significant_pathways_api(request, name):
    species = request.GET.get("species", "hsa")
    draw, start, length, search_value = _get_datatables_paging(request)

    base = Path(settings.FINAL_RESULTS_DIR) / "significant_by_mirna" / species
    fp = base / f"{name}.jsonl"

    if not fp.exists():
        return JsonResponse({"draw": draw, "recordsTotal": 0, "recordsFiltered": 0, "data": []})

    try:
        # ---- your existing code (read jsonl, filter, sort, page, build data) ----
        all_rows = []
        with fp.open("r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    all_rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        records_total = len(all_rows)

        rows = all_rows
        if search_value:
            sv = search_value.lower()
            rows = [
                r for r in rows
                if sv in (r.get("pathway_name", "") or "").lower()
                or sv in (r.get("pathway_id", "") or "").lower()
                or sv in (r.get("database", "") or "").lower()
                or sv in (r.get("evidence", "") or "").lower()
            ]

        col_map = {
            "0": "database",
            "1": "pathway_name",
            "2": "evidence",
            "3": "hits",
            "4": "expected_hits",
            "5": "p_value",
        }
        order_field, reverse = _get_datatables_ordering(request, col_map, default="p_value")
        rows = _safe_sort(rows, order_field, reverse=reverse)

        records_filtered = len(rows)

        page = rows[start:start + length]
        data = [{
            "database": r.get("database", ""),
            "pathway": (r.get("pathway_name") or "") or (r.get("pathway_id") or ""),
            "pathway_id": r.get("pathway_id", ""),
            "namespace": r.get("namespace", ""),
            "evidence": r.get("evidence", ""),
            "hits": r.get("hits", 0),
            "expected_hits": r.get("expected_hits", 0),
            "p_value": r.get("p_value", None),
            "targets": r.get("targets", ""),
        } for r in page]

        return JsonResponse({
            "draw": draw,
            "recordsTotal": records_total,
            "recordsFiltered": records_filtered,
            "data": data,
        })

    except Exception as e:
        # This will show the real reason in the Network tab response
        return JsonResponse(
            {"error": str(e), "type": e.__class__.__name__, "file": str(fp)},
            status=500
        )


# ------------------------------------------------------------
# PATHWAY DETAIL TABLE (pathway detail page)
# ------------------------------------------------------------
def pathway_detail_api(request, name):
    """
    pathway detail - miRNAs table for a pathway.
    `name` might be:
      - GO ID like "GO:0010507"
      - pathway name like "negative regulation of autophagy"
    We match against reference.id or reference.name.
    """
    species = request.GET.get("species", "hsa")
    files = _iter_significant_files(species)

    draw, start, length, search_value = _get_datatables_paging(request)

    def _pathway_matches(rec: dict) -> bool:
        return rec.get("pathway_id") == name or rec.get("pathway_name") == name

    matched = []
    total_for_pathway = 0  # total before search

    for fp in files:
        for rec in _iter_records_from_significant_file(fp) or []:
            if not _pathway_matches(rec):
                continue

            total_for_pathway += 1

            if search_value:
                sv = search_value.lower()
                if sv not in (rec.get("mirna", "").lower()) and sv not in (rec.get("evidence", "").lower()):
                    continue

            matched.append(rec)

    # ordering: 0 mirna, 1 evidence, 2 hits, 3 expected_hits, 4 p_value
    col_map = {"0": "mirna", "1": "evidence", "2": "hits", "3": "expected_hits", "4": "p_value"}
    order_field, reverse = _get_datatables_ordering(request, col_map, default="p_value")
    matched = _safe_sort(matched, order_field, reverse=reverse)

    records_total = total_for_pathway
    records_filtered = len(matched)

    page = matched[start:start + length]
    data = [{
        "mirna": r.get("mirna", ""),
        "evidence": r.get("evidence", ""),
        "hits": r.get("hits", 0),
        "expected_hits": r.get("expected_hits", 0),
        "p_value": r.get("p_value", None),
        "targets": r.get("targets", ""),
    } for r in page]

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": data,
    })
