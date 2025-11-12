import csv
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from database.models import mirna, pathway  # keep your actual model names

# from config.settings.base import MIRNA_DEFAULT_CSV  # not used right now

BATCH_SIZE = 5000


def iter_fake_rows_mirna(n: int):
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


def iter_fake_rows_pathway(n: int):
    from random import randint

    for i in range(n):
        yield {
            "Database": f"db-{i % 5}",  # small set of db names
            "Pathway": f"pathway-{i:05d}",
            "predicted_intersection": randint(0, 1000),
            "predicted_union": randint(0, 1000),
            "weak_experimental_evidence": randint(0, 1000),
            "strong_experimental_evidence": randint(0, 1000),
            "any_experimental_evidence": randint(0, 1000),
        }


class Command(BaseCommand):
    help = "Fill the database with fake mirna/pathway rows (no CSV)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fakemirna",
            type=int,
            default=0,
            help="Generate N fake miRNA rows.",
        )
        parser.add_argument(
            "--fakepathway",
            type=int,
            default=0,
            help="Generate N fake pathway rows.",
        )
        parser.add_argument(
            "--truncate-mirna",
            action="store_true",
            help="Delete existing mirna rows before insert.",
        )
        parser.add_argument(
            "--truncate-pathway",
            action="store_true",
            help="Delete existing pathway rows before insert.",
        )

    def handle(self, *args, **opts):
        fake_n_mirna = int(opts["fakemirna"] or 0)
        fake_n_pathway = int(opts["fakepathway"] or 0)

        if opts.get("truncate_mirna"):
            self.stdout.write("Truncating mirna…")
            mirna.objects.all().delete()
        if opts.get("truncate_pathway"):
            self.stdout.write("Truncating pathway…")
            pathway.objects.all().delete()

        did_anything = False

        if fake_n_mirna > 0:
            self.stdout.write(f"Generating {fake_n_mirna:,} fake miRNA rows…")
            self._bulk_load(model=mirna, row_iter=iter_fake_rows_mirna(fake_n_mirna))
            self.stdout.write(self.style.SUCCESS("Done generating miRNA rows."))
            did_anything = True

        if fake_n_pathway > 0:
            self.stdout.write(f"Generating {fake_n_pathway:,} fake pathway rows…")
            self._bulk_load(
                model=pathway, row_iter=iter_fake_rows_pathway(fake_n_pathway)
            )
            self.stdout.write(self.style.SUCCESS("Done generating pathway rows."))
            did_anything = True

        if not did_anything:
            self.stdout.write(
                self.style.WARNING(
                    "Nothing to do. Use --fakemirna N and/or --fakepathway N."
                )
            )

    def _bulk_load(self, *, model, row_iter):
        batch = []
        total = 0
        with transaction.atomic():
            for row in row_iter:
                batch.append(model(**row))
                if len(batch) >= BATCH_SIZE:
                    model.objects.bulk_create(batch, batch_size=BATCH_SIZE)
                    total += len(batch)
                    batch.clear()
                    self.stdout.write(f"Imported {total:,}…")
            if batch:
                model.objects.bulk_create(batch, batch_size=BATCH_SIZE)
                total += len(batch)
        self.stdout.write(
            self.style.SUCCESS(f"Total inserted into {model.__name__}: {total:,}")
        )
