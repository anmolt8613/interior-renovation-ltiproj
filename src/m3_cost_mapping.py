import pandas as pd
from utils.io import load_params

def main():
    P = load_params()
    city_idx_path = P["cost"]["city_indices_path"]
    city = P["cost"]["chosen_city"]
    base = P["cost"]["base_rates"]

    df_idx = pd.read_csv(city_idx_path)
    row = df_idx[df_idx["City"].str.lower() == city.lower()].head(1)
    if row.empty:
        raise ValueError(f"City '{city}' not found in {city_idx_path}")
    row = row.iloc[0].to_dict()

    city_mult = float(row["City_Multiplier"])
    mpi = float(row["Material_Price_Index"])
    labor_min = float(row["Labor_Day_Rate_Min"])
    labor_max = float(row["Labor_Day_Rate_Max"])
    labor_avg = (labor_min + labor_max) / 2.0

    cost_map = {
        "painting_material_per_litre": base["painting_material_per_litre"] * mpi,
        "painting_labor_per_sqft": base["painting_labor_per_sqft"] * city_mult,

        "tiling_material_per_sqft": base["tiling_material_per_sqft"] * mpi,
        "tiling_labor_per_sqft": base["tiling_labor_per_sqft"] * city_mult,

        "ceiling_material_per_sqft": base["ceiling_material_per_sqft"] * mpi,
        "ceiling_labor_per_sqft": base["ceiling_labor_per_sqft"] * city_mult,

        "electrical_point_material": base["electrical_point_material"] * mpi,
        "electrical_point_labor": base["electrical_point_labor"] * city_mult,

        "plumbing_point_material": base["plumbing_point_material"] * mpi,
        "plumbing_point_labor": base["plumbing_point_labor"] * city_mult,

        "furniture_unit_avg": base["furniture_unit_avg"] * mpi * city_mult,
        "labor_day_rate_avg": labor_avg
    }

    rows = [{"key": k, "unit_rate": v, "City": city} for k, v in cost_map.items()]
    df = pd.DataFrame(rows)
    out_path = "data/features/cost_map.parquet"
    df.to_parquet(out_path, index=False)
    print(f"Saved cost map for {city} to {out_path}")

if __name__ == "__main__":
    main()
