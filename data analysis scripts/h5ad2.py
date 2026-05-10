from pathlib import Path
import json

import pandas as pd
import anndata as ad


FOLDER_PAIRS = {
    "/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/old_significant_mirnas":
    "/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/significant_mirnas",

    "/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/old_significant_pathways":
    "/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/significant_pathways",

    "/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/old_targets":
    "/Volumes/XXIV/codes/mirpathdb2/data/miRPathDB/final_results/targets",
}


def json_to_h5ad(json_file: Path, output_file: Path):
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Works for JSON files like: [{...}, {...}]
    if isinstance(data, list):
        df = pd.DataFrame(data)

    # Works for JSON files like: {"items": [{...}, {...}]}
    elif isinstance(data, dict):
        list_values = [v for v in data.values() if isinstance(v, list)]

        if list_values and all(isinstance(x, dict) for x in list_values[0]):
            df = pd.DataFrame(list_values[0])
        else:
            df = pd.DataFrame([data])

    else:
        raise ValueError(f"Unsupported JSON structure: {json_file}")

    obs = df.copy()

    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()

    if numeric_cols:
        X = df[numeric_cols].to_numpy()
        var = pd.DataFrame(index=numeric_cols)
    else:
        # Empty matrix if no numeric columns exist
        X = pd.DataFrame(index=df.index).to_numpy()
        var = pd.DataFrame(index=[])

    adata = ad.AnnData(
        X=X,
        obs=obs,
        var=var
    )

    # Keep metadata
    adata.uns["source_file"] = json_file.name
    adata.uns["original_columns"] = df.columns.tolist()

    # Use useful row names if available
    for col in ["mirna", "name", "id"]:
        if col in df.columns:
            adata.obs_names = df[col].astype(str).values
            break

    output_file.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(output_file)


def convert_folder(input_folder: str, output_folder: str):
    input_folder = Path(input_folder)
    output_folder = Path(output_folder)

    for json_file in input_folder.rglob("*.json"):
        relative_path = json_file.relative_to(input_folder)

        output_file = output_folder / relative_path.with_suffix(".h5ad")

        print(f"Converting: {json_file}")
        print(f"Saving to:   {output_file}")

        json_to_h5ad(json_file, output_file)


def main():
    for input_folder, output_folder in FOLDER_PAIRS.items():
        convert_folder(input_folder, output_folder)

    print("Done.")


if __name__ == "__main__":
    main()