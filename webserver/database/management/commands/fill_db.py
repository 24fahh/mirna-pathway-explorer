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
    Returns an iterator of dict rows. Uses pandas if available, otherwise csv module.
    """
    try:
        import pandas as pd  # optional

        df = pd.read_csv(path)
        # normalize expected columns
        rename = {
            "species": "organism",
            "size": "size",
            "Size(MB)": "size",
        }
        df = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
        # pick safe subset if present
        usecols = [
            c for c in ["name", "species", "category", "size"] if c in df.columns
        ]
        for _, row in df[usecols].fillna("").iterrows():
            yield {
                "name": str(row.get("name", "")),
                "organism": str(row.get("organism", "")),
                "category": str(row.get("category", "")),
                "size": float(row.get("size", 0) or 0),
                "created_at": timezone.now(),
            }
    except Exception:
        # fallback to csv module for very large files / minimal deps
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for r in reader:
                yield {
                    "name": r.get("name", ""),
                    "organism": r.get("organism", "") or r.get("species", ""),
                    "category": r.get("category", ""),
                    "size": float((r.get("size") or r.get("size") or 0) or 0),
                    "created_at": timezone.now(),
                }


def iter_fake_rows(n: int):
    try:
        from faker import Faker
    except ImportError:
        Faker = None
    fake = Faker() if "Faker" in globals() else None
    cats = ["oncogene", "tumor_suppressor", "housekeeping"]
    organism = ["Homo sapiens", "Mus musculus", "Rattus norvegicus"]

    from random import choice, random

    now = timezone.now()
    for i in range(n):
        yield {
            "name": f"miR-{i:05d}",
            "organism": choice(organism) if not fake else fake.random_element(organism),
            "category": choice(cats) if not fake else fake.random_element(cats),
            "size": round(0.1 + 5.0 * random(), 4),
            "created_at": now,
        }


class Command(BaseCommand):
    help = "Fill the database with miRNA rows from CSV or generate fake rows."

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

        # CSV mode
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


"""
# make migrations & migrate
docker-compose -f webserver/local.yml run --rm django python manage.py makemigrations
docker-compose -f webserver/local.yml run --rm django python manage.py migrate --run-syncdb

# Option A: generate fake rows (e.g., 10k)
docker-compose -f webserver/local.yml run --rm django python manage.py fill_db --fake 10000 --truncate

# Option B: import CSV (place file at webserver/data/mirna.csv)
docker-compose -f webserver/local.yml run --rm django python manage.py fill_db --csv /app/data/mirna.csv --truncate

"""
