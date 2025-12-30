import ijson
import logging
from django.db import transaction
from .models import (
    SourceDatabase, 
    mirna as MirnaModel, 
    pathway as PathwayModel,
    mirna_target,
    mirna_significant_interaction
)

logger = logging.getLogger(__name__)

def get_db_cache(cache, db_name):
    """Local cache helper to avoid SQL hits for SourceDatabase IDs."""
    if not db_name:
        db_name = "Unknown"
    if db_name not in cache:
        obj, _ = SourceDatabase.objects.get_or_create(name=db_name)
        cache[db_name] = obj
    return cache[db_name]

# -------------------------------------------------------------------
# 1. Main miRNA Table Loader (Section 2.2)
# -------------------------------------------------------------------
def load_mirna_main(f):
    """Accepts a file stream 'f' from a ZIP or disk."""
    db_cache = {}
    chunk = []
    total = 0

    # ijson.items streams the JSON 'item' by 'item'
    items = ijson.items(f, 'item')
    for item in items:
        db_obj = get_db_cache(db_cache, item.get('database'))
        
        obj = MirnaModel(
            mirna=item.get('mirna'),
            name=item.get('name'),
            database=db_obj,
            prediction_intersection=item.get('prediction_intersection', 0),
            prediction_union=item.get('prediction_union', 0),
            validated_miRTarBase_all=item.get('validated_miRTarBase_all', 0),
            validated_miRTarBase_strong=item.get('validated_miRTarBase_strong', 0)
        )
        chunk.append(obj)

        if len(chunk) >= 1000:
            MirnaModel.objects.bulk_create(chunk, ignore_conflicts=True)
            total += len(chunk)
            chunk = []

    if chunk:
        MirnaModel.objects.bulk_create(chunk, ignore_conflicts=True)
        total += len(chunk)
    return total

# -------------------------------------------------------------------
# 2. Main Pathway Table Loader (Section 4.1)
# -------------------------------------------------------------------
def load_pathway_main(f):
    db_cache = {}
    chunk = []
    total = 0

    items = ijson.items(f, 'item')
    for item in items:
        db_obj = get_db_cache(db_cache, item.get('database'))
        
        obj = PathwayModel(
            name=item.get('name'),
            database=db_obj,
            prediction_intersection=item.get('prediction_intersection', 0),
            prediction_union=item.get('prediction_union', 0),
            validated_miRTarBase_all=item.get('validated_miRTarBase_all', 0),
            validated_miRTarBase_strong=item.get('validated_miRTarBase_strong', 0)
        )
        chunk.append(obj)

        if len(chunk) >= 1000:
            PathwayModel.objects.bulk_create(chunk, ignore_conflicts=True)
            total += len(chunk)
            chunk = []

    if chunk:
        PathwayModel.objects.bulk_create(chunk, ignore_conflicts=True)
        total += len(chunk)
    return total

# -------------------------------------------------------------------
# 3. miRNA Targets Loader (Section 3.1)
# -------------------------------------------------------------------
def load_mirna_targets(f, mirna_name):
    """Loads a specific target JSON for a single miRNA name."""
    chunk = []
    items = ijson.items(f, 'item')
    for item in items:
        # Determine evidence string during import for high-speed views
        ev_parts = []
        if item.get('miRTarBase_strong'): ev_parts.append("Strong Experimental")
        elif item.get('miRTarBase_all'): ev_parts.append("Weak Experimental")
        if item.get('intersection'): ev_parts.append("Predicted (Int)")
        elif item.get('union'): ev_parts.append("Predicted (Union)")
        
        evidence_str = " / ".join(ev_parts) if ev_parts else "Predicted"

        obj = mirna_target(
            mirna_str=mirna_name,
            target=item.get('target'),
            evidence=evidence_str
        )
        chunk.append(obj)
        
        if len(chunk) >= 1000:
            mirna_target.objects.bulk_create(chunk)
            chunk = []
    
    if chunk:
        mirna_target.objects.bulk_create(chunk)

# -------------------------------------------------------------------
# 4. Significant Interactions Loader (Sections 3.3 & 5.1)
# -------------------------------------------------------------------
def load_significant_interactions_chunked(f):
    """Combined loader for miRNA and Pathway detailed views."""
    chunk = []
    total = 0
    items = ijson.items(f, 'item')
    for item in items:
        # Extract pathway name from possible nested 'reference' field
        p_name = item.get('name')
        if not p_name and 'reference' in item:
            import json
            ref = item['reference']
            ref_data = json.loads(ref) if isinstance(ref, str) else ref
            p_name = ref_data.get('name', 'Unknown')

        obj = mirna_significant_interaction(
            mirna_str=item.get('mirna'),
            pathway_str=p_name,
            database_str=item.get('database', 'Unknown'),
            evidence=item.get('evidence', 'Significant'),
            hits=item.get('hits', 0),
            expected_hits=item.get('expected-hits', 0.0),
            p_value=item.get('p-value', 1.0),
            targets=item.get('targets', '')
        )
        chunk.append(obj)

        if len(chunk) >= 1000:
            mirna_significant_interaction.objects.bulk_create(chunk, ignore_conflicts=True)
            total += len(chunk)
            chunk = []

    if chunk:
        mirna_significant_interaction.objects.bulk_create(chunk, ignore_conflicts=True)
        total += len(chunk)
    return total