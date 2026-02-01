import json
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


def _parse_reference(reference_str: str) -> dict:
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


class Command(BaseCommand):
    help = "Precompute significant pathways per miRNA (streaming, low memory). Writes .jsonl files."

    def add_arguments(self, parser):
        parser.add_argument("--species", nargs="*", default=["hsa", "mmu"])
        parser.add_argument("--out-subdir", default="significant_by_mirna")

    def handle(self, *args, **opts):
        final_results = Path(settings.FINAL_RESULTS_DIR)
        sig_root = final_results / "significant_mirnas"
        out_root = final_results / opts["out_subdir"]

        for sp in opts["species"]:
            sp_in = sig_root / sp
            if not sp_in.exists():
                self.stdout.write(self.style.WARNING(f"[{sp}] missing input dir: {sp_in}"))
                continue

            sp_out = out_root / sp
            sp_out.mkdir(parents=True, exist_ok=True)

            files = sorted(sp_in.glob("*.json"))
            self.stdout.write(f"[{sp}] scanning {len(files)} files in {sp_in}")

            # Write one record per line to <mirna>.jsonl
            open_handles = {}  # mirna -> file handle (we'll keep limited by OS; can be optimized)

            def _get_fh(mirna: str):
                fh = open_handles.get(mirna)
                if fh is None:
                    fh = (sp_out / f"{mirna}.jsonl").open("a", encoding="utf-8")
                    open_handles[mirna] = fh
                return fh

            written = 0
            try:
                for fp in files:
                    try:
                        payload = json.loads(fp.read_text(encoding="utf-8"))
                    except Exception:
                        continue

                    if isinstance(payload, dict):
                        payload = payload.get("data", []) if "data" in payload else [payload]
                    if not isinstance(payload, list):
                        continue

                    for item in payload:
                        if not isinstance(item, dict):
                            continue
                        mirna = item.get("mirna")
                        if not mirna:
                            continue
                        rec = _normalize_significant_record(item)
                        _get_fh(mirna).write(json.dumps(rec) + "\n")
                        written += 1

                self.stdout.write(self.style.SUCCESS(f"[{sp}] wrote {written} records into {sp_out} (*.jsonl)"))
            finally:
                for fh in open_handles.values():
                    try:
                        fh.close()
                    except Exception:
                        pass

            # optional list of miRNAs created
            mirnas = sorted({p.stem for p in sp_out.glob("*.jsonl")})
            (sp_out / "_mirnas.json").write_text(json.dumps(mirnas), encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"[{sp}] total miRNAs: {len(mirnas)}"))
