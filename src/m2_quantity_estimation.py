import math
import pandas as pd
from collections import defaultdict
from utils.io import load_params, read_jsonl

def main():
    P = load_params()
    id_col = P["tabular"]["id_column"]
    area_col = P["tabular"]["area_column"]
    dims = P["quantity"]["default_dims_ft"]
    coverage = P["quantity"]["coverage"]
    fallback_area = float(P["quantity"]["fallback_area_sqft"])

    # Tabular is the source of truth for which rows we output
    tab = pd.read_parquet(P["tabular"]["clean_path"])[[id_col, area_col]].drop_duplicates()
    tab[area_col] = tab[area_col].fillna(fallback_area)

    # Optional detections
    agg = defaultdict(lambda: defaultdict(float))
    det_path = "data/features/image_detections.jsonl"
    try:
        for det in read_jsonl(det_path):
            img = det.get("image_id")
            cat = det.get("category", "other")
            unit = det.get("unit", "count")
            cls  = det.get("class", "")

            if unit == "count":
                agg[img][f"{cat}_count"] += 1.0
            elif unit == "sqft":
                d = dims.get(cls, {"width": 3.0, "height": 3.0})
                agg[img][f"{cat}_sqft"] += float(d["width"]) * float(d["height"])
            elif unit == "rft":
                agg[img][f"{cat}_rft"] += 3.0
            else:
                agg[img][f"{cat}_count"] += 1.0

            if cat == "electrical_point":
                agg[img]["electrical_points"] += 1.0
            if cat in ("furniture",) or cls in {"sofa","chair","table","bed","wardrobe"}:
                agg[img]["furniture_count"] += 1.0
    except FileNotFoundError:
        pass

    rows = []
    for _, r in tab.iterrows():
        img_id = r[id_col]
        area = float(r[area_col]) if pd.notna(r[area_col]) else fallback_area

        # naive paintable estimate
        wall_sqft = 2.6 * (area ** 0.5) * 4.0
        paintable = max(area * 2.5, wall_sqft)
        litres = paintable / float(coverage["paint_sqft_per_litre"])

        metrics_out = {
            "image_id": img_id,
            "room_area_sqft": area,
            "paintable_area_sqft": paintable,
            "paint_litres_est": litres,
            "electrical_points": agg[img_id].get("electrical_points", 0.0),
            "furniture_count": agg[img_id].get("furniture_count", 0.0),
        }
        for k, v in agg[img_id].items():
            metrics_out[k] = v

        rows.append(metrics_out)

    df = pd.DataFrame(rows)
    out_path = "data/features/quantities.parquet"
    df.to_parquet(out_path, index=False)
    print(f"Wrote quantities to {out_path} with {len(df)} rows")

if __name__ == "__main__":
    main()
