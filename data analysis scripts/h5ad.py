import json
from pathlib import Path

import pandas as pd
import anndata as ad


def json_to_h5ad(json_path):
    json_path = Path(json_path)
    output_path = json_path.with_suffix(".h5ad")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Your JSON is a list of dictionaries
    df = pd.DataFrame(data)

    # Keep full original structure in obs
    obs = df.copy()

    # Use numeric columns as the AnnData matrix X
    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    X = df[numeric_cols].to_numpy()

    # Variables are the numeric columns
    var = pd.DataFrame(index=numeric_cols)

    # Create AnnData
    adata = ad.AnnData(
        X=X,
        obs=obs,
        var=var
    )

    # Keep original file name inside metadata
    adata.uns["source_file"] = json_path.name
    adata.uns["original_columns"] = df.columns.tolist()

    # Optional: use miRNA/name as row names if available
    if "mirna" in df.columns:
        adata.obs_names = df["mirna"].astype(str).values

    adata.write_h5ad(output_path)

    print(f"Saved: {output_path}")


# Example
json_to_h5ad("hsa.json")