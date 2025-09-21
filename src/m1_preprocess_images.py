import os
import pandas as pd
from utils.io import load_params, ensure_dir

def main():
    P = load_params()
    images_root = "data/raw/images"
    limit = P.get("image", {}).get("limit", None)
    sample_mode = str(P.get("image", {}).get("sample", "head")).lower()
    seed = int(P.get("image", {}).get("random_seed", 42))

    rows = []
    for root, _, files in os.walk(images_root):
        for fn in files:
            if fn.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".webp")):
                path = os.path.join(root, fn)
                image_id = os.path.splitext(fn)[0]
                rows.append({"image_id": image_id, "path": path})

    df = pd.DataFrame(rows).sort_values("image_id").reset_index(drop=True)

    if limit and isinstance(limit, int) and limit > 0 and len(df) > limit:
        if sample_mode == "random":
            df = df.sample(n=limit, random_state=seed).sort_values("image_id").reset_index(drop=True)
        else:
            df = df.head(limit)

    ensure_dir("data/interim")
    out_path = "data/interim/images_manifest.csv"
    df.to_csv(out_path, index=False)
    print(f"Found {len(rows)} images; wrote manifest ({len(df)} rows) to {out_path}")

if __name__ == "__main__":
    main()
