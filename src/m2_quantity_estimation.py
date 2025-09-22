import math
import pandas as pd
from collections import defaultdict
from utils.io import load_params, read_jsonl

def main():
    P = load_params()
    id_col = P["tabular"]["id_column"]
    area_col = P["tabular"]["area_column"]
    coverage = P["quantity"]["coverage"]
    fallback_area = float(P["quantity"]["fallback_area_sqft"])
    H = P["quantity"].get("heuristics", {})
    H_e = H.get("electrical", {"baseline_points": 4, "points_per_100_sqft": 3.0})
    H_p = H.get("plumbing", {"baseline_points": 2, "points_per_100_sqft": 1.5})
    use_floor_area = H.get("flooring", {}).get("use_area", True)
    use_ceiling_area_if = H.get("ceiling", {}).get("use_area_if_has_ceiling", True)

    # Read cleaned tabular
    tab = pd.read_parquet(P["tabular"]["clean_path"])
    for c in [id_col, area_col]:
        if c not in tab.columns:
            raise ValueError(f"Expected column '{c}' in tabular data.")
    # optional boolean flags (m1 filled missing as False)
    has_elec = "Has_Electrical" if "Has_Electrical" in tab.columns else None
    has_plum = "Has_Plumbing" if "Has_Plumbing" in tab.columns else None
    has_ceil = "Has_Ceiling" if "Has_Ceiling" in tab.columns else None

    tab = tab[[id_col, area_col] + ([has_elec] if has_elec else []) + ([has_plum] if has_plum else []) + ([has_ceil] if has_ceil else [])]
    tab[area_col] = tab[area_col].fillna(fallback_area)

    # Optional detections (if present)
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
                agg[img][f"{cat}_sqft"] += 9.0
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

        # Painting (naive wall + ceiling cover)
        wall_sqft = 2.6 * (area ** 0.5) * 4.0
        paintable = max(area * 2.5, wall_sqft)
        litres = paintable / float(coverage["paint_sqft_per_litre"])

        # Flooring area (usually equals room area)
        flooring_area_sqft = area if use_floor_area else 0.0

        # Ceiling area (if flagged)
        ceiling_area_sqft = area if (use_ceiling_area_if and (has_ceil and bool(r[has_ceil]))) else 0.0

        # Electrical points (heuristic when Has_Electrical == True)
        elec_pts = 0.0
        if has_elec and bool(r[has_elec]):
            elec_pts = float(H_e["baseline_points"]) + (area * float(H_e["points_per_100_sqft"]) / 100.0)

        # Plumbing points (heuristic when Has_Plumbing == True)
        plum_pts = 0.0
        if has_plum and bool(r[has_plum]):
            plum_pts = float(H_p["baseline_points"]) + (area * float(H_p["points_per_100_sqft"]) / 100.0)

        metrics_out = {
            "image_id": img_id,
            "room_area_sqft": area,
            "paintable_area_sqft": paintable,
            "paint_litres_est": litres,
            "flooring_area_sqft": flooring_area_sqft,
            "ceiling_area_sqft": ceiling_area_sqft,
            "electrical_points": elec_pts + agg[img_id].get("electrical_points", 0.0),
            "plumbing_points": plum_pts,
            "furniture_count": agg[img_id].get("furniture_count", 0.0),
        }
        for k, v in agg[img_id].items():
            metrics_out.setdefault(k, v)

        rows.append(metrics_out)

    df = pd.DataFrame(rows)
    out_path = "data/features/quantities.parquet"
    df.to_parquet(out_path, index=False)
    print(f"Wrote quantities to {out_path} with {len(df)} rows")

if __name__ == "__main__":
    main()
