import h5py


H5_FILE = "combined_go_bp.h5"
PATHWAY = "GO_BP_40"


def decode_value(x):
    if isinstance(x, bytes):
        return x.decode("utf-8")
    return x


with h5py.File(H5_FILE, "r") as h5:
    records = h5["records"]
    references = h5["references"]

    print("Records:\n")

    for row in records:
        row_index = decode_value(row["index"])

        if row_index.startswith(PATHWAY + "_"):
            print({
                "index": row_index,
                "record_id": int(row["record_id"]),
                "hits": int(row["hits"]),
                "p_value": float(row["p_value"]),
                "mirna": decode_value(row["mirna"]),
                "database": decode_value(row["database"]),
                "expected_hits": float(row["expected_hits"]),
                "targets": decode_value(row["targets"]),
                "evidence": decode_value(row["evidence"]),
            })

    print("\nReference:\n")

    found_reference = False

    for row in references:
        file_name = decode_value(row["file_name"])

        if file_name == PATHWAY:
            print(decode_value(row["reference"]))
            found_reference = True
            break

    if not found_reference:
        print("No reference found")