# database/aggregate.py
from django.db.models import Sum
from .models import SourceEntry, mirna as MirnaModel, pathway as PathwayModel


def rebuild_aggregates():
    # ---- MIRNA totals across ALL databases ----
    agg_m = SourceEntry.objects.values("mirna_str").annotate(
        pred_i=Sum("predicted_intersection"),
        pred_u=Sum("predicted_union"),
        weak=Sum("weak_experimental_evidence"),
        strong=Sum("strong_experimental_evidence"),
        anye=Sum("any_experimental_evidence"),
    )
    existing_m = {m.mirna: m for m in MirnaModel.objects.all()}
    create_m, update_m = [], []
    for a in agg_m:
        nm = a["mirna_str"]
        obj = existing_m.get(nm) or MirnaModel(mirna=nm)
        obj.predicted_intersection = a["pred_i"] or 0
        obj.predicted_union = a["pred_u"] or 0
        obj.weak_experimental_evidence = a["weak"] or 0
        obj.strong_experimental_evidence = a["strong"] or 0
        obj.any_experimental_evidence = a["anye"] or 0
        (update_m if obj.pk else create_m).append(obj)
    if create_m:
        MirnaModel.objects.bulk_create(create_m, batch_size=1000)
    if update_m:
        MirnaModel.objects.bulk_update(
            update_m,
            [
                "predicted_intersection",
                "predicted_union",
                "weak_experimental_evidence",
                "strong_experimental_evidence",
                "any_experimental_evidence",
            ],
            batch_size=1000,
        )

    # ---- PATHWAY totals per (DB, pathway_str) ----
    # In SourceEntry the FK is ALWAYS 'database' -> use 'database_id' here.
    agg_p = SourceEntry.objects.values("database_id", "pathway_str").annotate(
        pred_i=Sum("predicted_intersection"),
        pred_u=Sum("predicted_union"),
        weak=Sum("weak_experimental_evidence"),
        strong=Sum("strong_experimental_evidence"),
        anye=Sum("any_experimental_evidence"),
    )

    # For the PATHWAY model, the FK could be 'database' (new) or 'Database' (legacy).
    p_field_names = {f.name for f in PathwayModel._meta.get_fields()}
    p_fk = (
        "database"
        if "database" in p_field_names
        else ("Database" if "Database" in p_field_names else None)
    )
    if p_fk is None:
        raise RuntimeError(
            "pathway model must have a FK named 'database' (or legacy 'Database')."
        )
    p_fk_id = f"{p_fk}_id"  # e.g. 'database_id' or 'Database_id'

    existing = {(getattr(p, p_fk_id), p.Pathway): p for p in PathwayModel.objects.all()}
    create_p, update_p = [], []
    for a in agg_p:
        db_id = a["database_id"]  # from SourceEntry (always this)
        pw = a["pathway_str"]
        key = (db_id, pw)

        obj = existing.get(key)
        if obj is None:
            kwargs = {p_fk_id: db_id, "Pathway": pw}
            obj = PathwayModel(**kwargs)

        obj.predicted_intersection = a["pred_i"] or 0
        obj.predicted_union = a["pred_u"] or 0
        obj.weak_experimental_evidence = a["weak"] or 0
        obj.strong_experimental_evidence = a["strong"] or 0
        obj.any_experimental_evidence = a["anye"] or 0

        (update_p if obj.pk else create_p).append(obj)

    if create_p:
        PathwayModel.objects.bulk_create(create_p, batch_size=1000)
    if update_p:
        PathwayModel.objects.bulk_update(
            update_p,
            [
                "predicted_intersection",
                "predicted_union",
                "weak_experimental_evidence",
                "strong_experimental_evidence",
                "any_experimental_evidence",
            ],
            batch_size=1000,
        )
