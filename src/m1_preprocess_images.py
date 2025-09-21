import os
import pandas as pd
from utils.io import load_params, ensure_dir

def main():
    P = load_params()
    images_root = "data/raw/images"
    rows = []
    for root, _, files in os.walk(images_root):
        for fn in files:
            if fn.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".webp")):
                path = os.path.join(root, fn)
                image_id = os.path.splitext(fn)[0]
                rows.append({"image_id": image_id, "path": path})
    df = pd.DataFrame(rows).sort_values("image_id")
    ensure_dir("data/interim")
    out_path = "data/interim/images_manifest.csv"
    df.to_csv(out_path, index=False)
    print(f"Found {len(df)} images; wrote manifest to {out_path}")

if __name__ == "__main__":
    main()
