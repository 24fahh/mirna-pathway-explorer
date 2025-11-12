from django.core.management.base import BaseCommand
from django.db import transaction
from random import Random
import math

from database.models import (
    SourceDatabase,
    SourceEntry,
    mirna as Mirna,
    pathway as Pathway,
)

# adjust this import to where you placed it:
from ...aggregate import rebuild_aggregates

BATCH = 2_000


class Command(BaseCommand):
    help = "Create fake SourceDatabase + SourceEntry rows, then rebuild aggregates."

    def add_arguments(self, parser):
        parser.add_argument(
            "--databases", type=int, default=10, help="Number of source databases."
        )
        parser.add_argument(
            "--mirnas", type=int, default=50, help="Unique miRNA string count."
        )
        parser.add_argument(
            "--pathways", type=int, default=40, help="Unique Pathway string count."
        )
        parser.add_argument(
            "--rows", type=int, default=2_000, help="Number of SourceEntry rows."
        )
        parser.add_argument(
            "--truncate", action="store_true", help="Delete existing data first."
        )
        parser.add_argument("--seed", type=int, default=42, help="Random seed.")

    def handle(self, *args, **opts):
        rng = Random(opts["seed"])

        if opts["truncate"]:
            self.stdout.write("Truncating tables: Enries, Pathways, Mirnas, Databases…")
            SourceEntry.objects.all().delete()
            Pathway.objects.all().delete()
            Mirna.objects.all().delete()
            SourceDatabase.objects.all().delete()

        # 1) Databases
        db_count = max(1, opts["databases"])
        db_objs = [SourceDatabase(name=f"DB_{i+1}") for i in range(db_count)]
        SourceDatabase.objects.bulk_create(db_objs, ignore_conflicts=True)
        db_objs = list(SourceDatabase.objects.all())
        if not db_objs:
            self.stdout.write(
                self.style.ERROR("No SourceDatabase rows exist; aborting.")
            )
            return
        self.stdout.write(self.style.SUCCESS(f"Databases ready: {len(db_objs)}"))

        # 2) Prepare pools of mirna/pathway strings
        mirna_pool = [f"miR-{i:04d}" for i in range(max(1, opts["mirnas"]))]
        pathway_pool = [f"Pathway_{i:04d}" for i in range(max(1, opts["pathways"]))]

        # 3) Create SourceEntry rows
        total_rows = max(1, opts["rows"])
        batch, total = [], 0

        def rand_metric(a=0, b=1000):
            return rng.randint(a, b)

        def rand_pvalue():
            # log-uniform-ish over [1e-6, 0.5]
            x = rng.uniform(-6.0, -0.3)
            return 10**x

        conf_opts = ["weak", "strong", "any"]

        self.stdout.write(f"Creating {total_rows:,} SourceEntry rows…")
        with transaction.atomic():
            for _ in range(total_rows):
                db = rng.choice(db_objs)
                m = rng.choice(mirna_pool)
                p = rng.choice(pathway_pool)


                batch.append(
                    SourceEntry(
                        database=db,
                        mirna_str=m,
                        pathway_str=p,
                        predicted_intersection=rand_metric(0, 1000),
                        predicted_union=rand_metric(0, 1000),
                        weak_experimental_evidence=rand_metric(0, 1000),
                        strong_experimental_evidence=rand_metric(0, 1000),
                        any_experimental_evidence=rand_metric(0, 1000),

                    )
                )

                if len(batch) >= BATCH:
                    SourceEntry.objects.bulk_create(
                        batch, batch_size=BATCH, ignore_conflicts=True
                    )
                    total += len(batch)
                    batch.clear()
                    self.stdout.write(f"Inserted {total:,} …")

            if batch:
                SourceEntry.objects.bulk_create(
                    batch, batch_size=BATCH, ignore_conflicts=True
                )
                total += len(batch)

        self.stdout.write(self.style.SUCCESS(f"Total SourceEntry inserted: {total:,}"))

        # 4) Rebuild aggregates -> fills mirna + pathway tables
        self.stdout.write("Rebuilding aggregates …")
        rebuild_aggregates()
        self.stdout.write(self.style.SUCCESS("Aggregates rebuilt. Done."))


#docker-compose -f webserver/local.yml run --rm django python manage.py fill_fake_sources --truncate --databases 10 --mirnas 80 --pathways 60 --rows 1000