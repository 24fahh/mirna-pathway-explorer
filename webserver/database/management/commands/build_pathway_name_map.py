# webserver/database/management/commands/build_pathway_name_map.py

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """
    Builds a lookup map for resolving a pathway NAME (from the general pathways table)
    to a stable pathway_id (e.g. GO:0030857, hsa04010, WP284...) and the corresponding
    jsonl filename stem (e.g. GO_0030857).

    Output (per species):
      <FINAL_RESULTS_DIR>/<in_subdir>/<species>/_pathway_map.json

    Structure:
      {
        "keratinocyte development": [
          {"name": "...", "pathway_id": "GO:....", "file_id": "GO_...."},
          ...
        ],
        ...
      }
    """

    help = "Build pathway name -> pathway_id/file_id map from significant_by_pathway/*.jsonl"

    def add_arguments(self, parser):
        parser.add_argument(
            "--species",
            nargs="*",
            default=["hsa", "mmu"],
            help="Species to process (default: hsa mmu)",
        )
        parser.add_argument(
            "--in-subdir",
            default="significant_by_pathway",
            help="Subdirectory under FINAL_RESULTS_DIR that contains <species>/*.jsonl",
        )

    def handle(self, *args, **opts):
        final_results = Path(settings.FINAL_RESULTS_DIR)
        in_root = final_results / opts["in_subdir"]

        for sp in opts["species"]:
            sp_dir = in_root / sp
            if not sp_dir.exists():
                self.stdout.write(self.style.WARNING(f"[{sp}] missing dir: {sp_dir}"))
                continue

            mapping: dict[str, list[dict]] = {}

            jsonl_files = sorted([p for p in sp_dir.glob("*.jsonl") if not p.name.startswith("_")])
            self.stdout.write(f"[{sp}] scanning {len(jsonl_files)} jsonl files in {sp_dir}")

            for fp in jsonl_files:
                # Read only the first record (enough to learn pathway_name and pathway_id)
                try:
                    with fp.open("r", encoding="utf-8") as f:
                        first = f.readline().strip()
                    if not first:
                        continue
                    rec = json.loads(first)
                except Exception:
                    continue

                name = (rec.get("pathway_name") or "").strip()
                pathway_id = (rec.get("pathway_id") or "").strip()
                file_id = fp.stem  # e.g. GO_0030857, WP284, hsa04010 -> whatever your safe filename stem is

                # Skip malformed lines
                if not name or not pathway_id:
                    continue

                mapping.setdefault(name, []).append(
                    {
                        "name": name,
                        "pathway_id": pathway_id,
                        "file_id": file_id,
                    }
                )

            out_file = sp_dir / "_pathway_map.json"
            out_file.write_text(json.dumps(mapping, indent=2), encoding="utf-8")

            # also write a simple list of pathway names (optional convenience)
            (sp_dir / "_pathway_names.json").write_text(
                json.dumps(sorted(mapping.keys())), encoding="utf-8"
            )

            self.stdout.write(
                self.style.SUCCESS(f"[{sp}] wrote {out_file} with {len(mapping)} pathway names")
            )
