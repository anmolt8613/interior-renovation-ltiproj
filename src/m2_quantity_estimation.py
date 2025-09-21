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
    fallback_area = P["quantity"]["fallback_area_sqft"]

    # Read tabular for area per image
    tab = pd.read_parquet(P["tabular"]["clean_path"])[[id_col, area_col]].drop_duplicates()
    area_map = dict(zip(tab[id_col], tab[area_col]))

    # Aggregate detections per image_id/category/unit
    agg = defaultdict(lambda: defaultdict(float))  # image_id -> metric -> value
    det_path = "data/features/image_detections.jsonl"
    for det in read_jsonl(det_path):
        img = det["image_id"]
        cat = det["category"]
        unit = det["unit"]
        # Count items
        if unit == "count":
            agg[img][f"{cat}_count"] += 1.0
        elif unit == "sqft":
            # If you have models that yield box area in pixels and you know pixel->sqft, convert here.
            # For now, we'll approximate sqft using typical dims if available for this class name.
            cls = det["class"]
            d = dims.get(cls, {"width": 3.0, "height": 3.0})
            agg[img][f"{cat}_sqft"] += float(d["width"]) * float(d["height"])
        elif unit == "rft":
            agg[img][f"{cat}_rft"] += 3.0  # placeholder/fallback
        else:
            agg[img][f"{cat}_count"] += 1.0

        # Electrical points (class-based convenience)
        if cat == "electrical_point":
            agg[img]["electrical_points"] += 1.0

    # Paintable area approximations: 2.6x area for wall_surface (4 walls + buffer), naive
    rows = []
    for img, metrics in agg.items():
        area = float(area_map.get(img, fallback_area))
        wall_sqft = 2.6 * math.sqrt(area) * 4.0  # naive; replace with better geometry if available
        paintable = max(area * 2.5, wall_sqft)   # pick the larger naive estimate
        litres = paintable / coverage["paint_sqft_per_litre"]
        metrics_out = {
            "image_id": img,
            "room_area_sqft": area,
            "paintable_area_sqft": paintable,
            "paint_litres_est": litres,
            "electrical_points": metrics.get("electrical_points", 0.0),
            "furniture_count": metrics.get("furniture_count", 0.0)  # if you map multiple classes to furniture_count
        }
        # merge all metrics
        for k, v in metrics.items():
            metrics_out[k] = v
        rows.append(metrics_out)

    df = pd.DataFrame(rows).fillna(0.0)
    out_path = "data/features/quantities.parquet"
    df.to_parquet(out_path, index=False)
    print(f"Wrote quantities to {out_path} with {len(df)} rows")

if __name__ == "__main__":
    main()
