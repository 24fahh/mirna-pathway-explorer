import json
from pathlib import Path

import h5py
import numpy as np


INPUT_DIR = Path("/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/old_significant_mirnas/hsa/")
OUTPUT_H5 = "significant_mirnas_hsa.h5"


def as_bytes(value):
    if value is None:
        return ""
    return str(value)


records = []
references = []

json_files = sorted(INPUT_DIR.glob("*.json"))

for json_path in json_files:
    file_name = json_path.stem

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        continue

    reference_value = ""

    for record_id, record in enumerate(data):
        if record_id == 0:
            reference_value = record.get("reference", "")

        index = f"{file_name}_{record_id}"

        records.append((
            index,
            record_id,
            record.get("hits", 0),
            record.get("p-value", np.nan),
            as_bytes(record.get("mirna")),
            as_bytes(record.get("database")),
            record.get("expected-hits", np.nan),
            as_bytes(record.get("targets")),
            as_bytes(record.get("evidence")),
        ))

    references.append((
        file_name,
        as_bytes(reference_value),
    ))


string_type = h5py.string_dtype(encoding="utf-8")

records_dtype = np.dtype([
    ("index", string_type),
    ("record_id", "i4"),
    ("hits", "i4"),
    ("p_value", "f8"),
    ("mirna", string_type),
    ("database", string_type),
    ("expected_hits", "f8"),
    ("targets", string_type),
    ("evidence", string_type),
])

references_dtype = np.dtype([
    ("file_name", string_type),
    ("reference", string_type),
])

records_array = np.array(records, dtype=records_dtype)
references_array = np.array(references, dtype=references_dtype)

with h5py.File(OUTPUT_H5, "w") as h5:
    h5.create_dataset(
        "records",
        data=records_array,
        compression="gzip",
        compression_opts=9,
    )

    h5.create_dataset(
        "references",
        data=references_array,
        compression="gzip",
        compression_opts=9,
    )

print(f"Saved {OUTPUT_H5}")
print(f"Records: {len(records_array)}")
print(f"References: {len(references_array)}")