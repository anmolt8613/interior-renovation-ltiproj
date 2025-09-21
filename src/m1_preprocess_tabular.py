import pandas as pd
from utils.io import load_params, ensure_dir, coerce_bool_series

def main():
    P = load_params()
    raw_path = P["tabular"]["raw_path"]
    out_path = P["tabular"]["clean_path"]
    id_col = P["tabular"]["id_column"]
    area_col = P["tabular"]["area_column"]
    bool_cols = P["tabular"]["boolean_like"]
    drop_na_thresh = P["tabular"]["drop_na_thresh"]

    df = pd.read_csv(raw_path)
    # Standardize id and area
    if id_col not in df.columns:
        raise ValueError(f"Missing id column '{id_col}' in {raw_path}")
    if area_col not in df.columns:
        df[area_col] = P["quantity"]["fallback_area_sqft"]

    # Clean boolean-like columns if present
    for c in bool_cols:
        if c in df.columns:
            df[c] = coerce_bool_series(df[c])
        else:
            df[c] = False

    # Drop columns with > thresh NA ratio
    na_ratio = df.isna().mean()
    to_drop = na_ratio[na_ratio > drop_na_thresh].index.tolist()
    df = df.drop(columns=to_drop)

    # Basic NA filling
    df[area_col] = df[area_col].fillna(P["quantity"]["fallback_area_sqft"])

    ensure_dir("data/interim")
    df.to_parquet(out_path, index=False)
    print(f"Saved cleaned tabular to {out_path}; dropped columns: {to_drop}")

if __name__ == "__main__":
    main()
