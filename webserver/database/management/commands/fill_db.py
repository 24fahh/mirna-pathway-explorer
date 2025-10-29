import csv
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from database.models import mirna  # adjust if your app name differs
from config.settings.base import MIRNA_DEFAULT_CSV  # path constants

BATCH_SIZE = 5000


def load_df_csv(path: Path):
    """
    Reads a CSV file and yields dicts for bulk insertion.
    Expects column headers matching model fields.
    """
    try:
        import pandas as pd

        df = pd.read_csv(path)
        rename = {
            "miRNA": "mirna",
            "Predicted Intersection": "predicted_intersection",
            "Predicted Union": "predicted_union",
            "Weak Experimental Evidence": "weak_experimental_evidence",
            "Strong Experimental Evidence": "strong_experimental_evidence",
            "Any Experimental Evidence": "any_experimental_evidence",
        }
        df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
        usecols = [
            c
            for c in [
                "mirna",
                "predicted_intersection",
                "predicted_union",
                "weak_experimental_evidence",
                "strong_experimental_evidence",
                "any_experimental_evidence",
            ]
            if c in df.columns
        ]
        for _, row in df[usecols].fillna(0).iterrows():
            yield {
                "mirna": str(row.get("mirna", "")),
                "predicted_intersection": int(row.get("predicted_intersection", 0)),
                "predicted_union": int(row.get("predicted_union", 0)),
                "weak_experimental_evidence": int(
                    row.get("weak_experimental_evidence", 0)
                ),
                "strong_experimental_evidence": int(
                    row.get("strong_experimental_evidence", 0)
                ),
                "any_experimental_evidence": int(
                    row.get("any_experimental_evidence", 0)
                ),
            }
    except Exception:
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for r in reader:
                yield {
                    "mirna": r.get("mirna", "") or r.get("miRNA", ""),
                    "predicted_intersection": int(r.get("predicted_intersection") or 0),
                    "predicted_union": int(r.get("predicted_union") or 0),
                    "weak_experimental_evidence": int(
                        r.get("weak_experimental_evidence") or 0
                    ),
                    "strong_experimental_evidence": int(
                        r.get("strong_experimental_evidence") or 0
                    ),
                    "any_experimental_evidence": int(
                        r.get("any_experimental_evidence") or 0
                    ),
                }


def iter_fake_rows(n: int):
    """
    Generates N fake rows with random numeric data for testing.
    """
    from random import randint

    for i in range(n):
        yield {
            "mirna": f"miR-{i:05d}",
            "predicted_intersection": randint(0, 1000),
            "predicted_union": randint(0, 1000),
            "weak_experimental_evidence": randint(0, 1000),
            "strong_experimental_evidence": randint(0, 1000),
            "any_experimental_evidence": randint(0, 1000),
        }


class Command(BaseCommand):
    help = "Fill the database with mirna rows from CSV or generate fake rows."

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv",
            type=str,
            default=None,
            help="Path to CSV (defaults to MIRNA_DEFAULT_CSV).",
        )
        parser.add_argument(
            "--fake",
            type=int,
            default=0,
            help="Generate N fake rows instead of reading CSV.",
        )
        parser.add_argument(
            "--truncate",
            action="store_true",
            help="Delete existing mirna rows before import.",
        )

    def handle(self, *args, **opts):
        csv_path = opts["csv"]
        fake_n = int(opts["fake"] or 0)
        truncate = bool(opts["truncate"])

        if truncate:
            self.stdout.write("Truncating table…")
            mirna.objects.all().delete()

        if fake_n > 0:
            self.stdout.write(f"Generating {fake_n:,} fake rows…")
            self._bulk_load(iter_fake_rows(fake_n))
            self.stdout.write(self.style.SUCCESS("Done generating fake rows."))
            return

        path = Path(csv_path) if csv_path else MIRNA_DEFAULT_CSV
        if not path.exists():
            raise CommandError(f"CSV not found: {path}")

        self.stdout.write(f"Loading CSV: {path}")
        self._bulk_load(load_df_csv(path))
        self.stdout.write(self.style.SUCCESS("CSV import completed."))

    def _bulk_load(self, row_iter):
        batch = []
        total = 0
        with transaction.atomic():
            for row in row_iter:
                batch.append(mirna(**row))
                if len(batch) >= BATCH_SIZE:
                    mirna.objects.bulk_create(batch, batch_size=BATCH_SIZE)
                    total += len(batch)
                    batch.clear()
                    self.stdout.write(f"Imported {total:,}…")
            if batch:
                mirna.objects.bulk_create(batch, batch_size=BATCH_SIZE)
                total += len(batch)
        self.stdout.write(self.style.SUCCESS(f"Total inserted: {total:,}"))
