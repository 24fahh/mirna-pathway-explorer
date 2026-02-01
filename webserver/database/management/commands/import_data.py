import logging
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand

from database.aggregate import (
    load_mirna_main,
    load_pathway_main,
    load_significant_interactions_chunked,
)

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Import miRPathDB final_results JSON files from DATA_DIR (no ZIP)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--species",
            nargs="*",
            default=["hsa", "mmu"],
            help="Species codes to import (default: hsa mmu)",
        )
        parser.add_argument(
            "--skip-interactions",
            action="store_true",
            help="Skip significant interactions import (if not available).",
        )

    def handle(self, *args, **options):
        species_list = options["species"]
        base = Path(settings.DATA_DIR) / "miRPathDB" / "final_results"

        mirnas_dir = base / "mirnas"
        pathways_dir = base / "pathways"
        sig_dir = base / "significant_mirnas"  # only if you have it
        targets_dir = base / "targets"

        if not mirnas_dir.exists() or not pathways_dir.exists():
            self.stdout.write(
                self.style.ERROR(
                    f"Expected folders not found.\n"
                    f"Checked:\n  {mirnas_dir}\n  {pathways_dir}\n"
                    f"settings.DATA_DIR={settings.DATA_DIR}"
                )
            )
            return

        # 1) Import miRNAs
        for sp in species_list:
            p = mirnas_dir / f"{sp}.json"
            if p.exists():
                self.stdout.write(f"Importing {sp} miRNAs from {p} ...")
                with p.open("rb") as f:
                    count = load_mirna_main(f)
                self.stdout.write(self.style.SUCCESS(f"Loaded {count} {sp} miRNAs"))
            else:
                self.stdout.write(self.style.WARNING(f"Missing: {p}"))

        # 2) Import pathways
        for sp in species_list:
            p = pathways_dir / f"{sp}.json"
            if p.exists():
                self.stdout.write(f"Importing {sp} pathways from {p} ...")
                with p.open("rb") as f:
                    count = load_pathway_main(f)
                self.stdout.write(self.style.SUCCESS(f"Loaded {count} {sp} pathways"))
            else:
                self.stdout.write(self.style.WARNING(f"Missing: {p}"))

        # 3) Import significant interactions (optional)
        if options["skip_interactions"]:
            self.stdout.write(self.style.WARNING("Skipping interactions import (requested)."))
        else:
            if sig_dir.exists():
                files = sorted(sig_dir.glob("*.json"))
                self.stdout.write(self.style.MIGRATE_LABEL(f"Found {len(files)} interaction files in {sig_dir}"))
                for p in files:
                    self.stdout.write(f"Processing {p.name} ...")
                    with p.open("rb") as f:
                        load_significant_interactions_chunked(f)
            else:
                self.stdout.write(self.style.WARNING(f"No interactions folder found at {sig_dir} (skipping)."))

        
        self.stdout.write(self.style.SUCCESS("Import completed successfully!"))
        
        
        # 4) Import targets files (optional)
        if targets_dir.exists():
            for sp in species_list:
                sp_dir = targets_dir / sp
                if not sp_dir.exists():
                    self.stdout.write(self.style.WARNING(
                        f"Missing targets species dir: {sp_dir}"
                    ))
                    continue

                files = sorted(sp_dir.glob("*.json"))
                self.stdout.write(self.style.MIGRATE_LABEL(
                    f"[{sp}] Found {len(files)} targets files in {sp_dir}"
                ))

                for p in files:
                    self.stdout.write(f"[{sp}] (targets) Seen file {p.name}")
                    # optional DB loader here

        else:
            self.stdout.write(self.style.WARNING(
                f"No targets folder found at {targets_dir} (skipping)."
            ))

        # 5) Done
        self.stdout.write(self.style.SUCCESS("Import completed successfully!"))