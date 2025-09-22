import json
import pandas as pd
from jinja2 import Template
from utils.io import load_params, ensure_dir

REPORT_TMPL = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <title>{{ project_name }} — Report</title>
  <style>
    body { font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif; padding: 24px; }
    h1, h2 { margin: 0.2em 0; }
    table { border-collapse: collapse; width: 100%; margin-top: 12px; }
    th, td { border: 1px solid #ddd; padding: 8px; font-size: 14px; }
    th { background: #f5f5f5; text-align: left; }
    .muted { color: #666; }
  </style>
</head>
<body>
  <h1>{{ project_name }}</h1>
  <p class="muted">Owner: {{ owner }}</p>

  <h2>Summary</h2>
  <p>Total (pre-tax): {{ currency }}{{ "{:,.0f}".format(total_pre_tax) }}</p>
  <p>GST/Tax ({{ (tax_pct*100)|round(0) }}%): {{ currency }}{{ "{:,.0f}".format(tax_amt) }}</p>
  <p>Grand Total (post-tax): <b>{{ currency }}{{ "{:,.0f}".format(total_post_tax) }}</b></p>
  {% if calibration_applied %}
  <p>Calibrated (x{{ calibration_factor }}): <b>{{ currency }}{{ "{:,.0f}".format(total_calibrated) }}</b></p>
  {% endif %}

  <h2>Breakdown</h2>
  <table>
    <thead>
      <tr>
        <th>Item</th>
        <th>Quantity</th>
        <th>Unit</th>
        <th>Material</th>
        <th>Labor</th>
        <th>Total</th>
      </tr>
    </thead>
    <tbody>
      {% for r in rows %}
      <tr>
        <td>{{ r.item }}</td>
        <td>{{ "{:,.2f}".format(r.qty) }}</td>
        <td>{{ r.unit }}</td>
        <td>{{ currency }}{{ "{:,.0f}".format(r.material_cost) }}</td>
        <td>{{ currency }}{{ "{:,.0f}".format(r.labor_cost) }}</td>
        <td><b>{{ currency }}{{ "{:,.0f}".format(r.total) }}</b></td>
      </tr>
      {% endfor %}
      {% if rows|length == 0 %}
      <tr><td colspan="6" class="muted">No line items yet. Ensure quantities & cost map are generated.</td></tr>
      {% endif %}
    </tbody>
  </table>

  <p class="muted">City: {{ city }} • Currency: {{ currency }}</p>
</body>
</html>
"""

def main():
    P = load_params()
    currency = P["report"]["currency"]
    city = P["cost"]["chosen_city"]
    tax_pct = P["cost"]["tax_pct"]
    cal_method = P["calibration"]["method"]
    cal_factor = float(P["calibration"]["factor"])

    ensure_dir("data/reports")\n    qty = pd.read_parquet("data/features/quantities.parquet")
    cost = pd.read_parquet("data/features/cost_map.parquet")
    cost_map = dict(zip(cost["key"], cost["unit_rate"]))

    # ---------- per-room line items ----------
    per_room_rows = []
    def add_line(image_id, item, qty_val, unit, mat, lab):
        per_room_rows.append({
            "image_id": image_id,
            "item": item,
            "qty": float(qty_val),
            "unit": unit,
            "material_cost": float(mat),
            "labor_cost": float(lab),
            "total": float(mat + lab),
        })

    for _, q in qty.iterrows():
        img = q.get("image_id")
        # Painting
        litres = float(q.get("paint_litres_est", 0.0))
        paintable = float(q.get("paintable_area_sqft", 0.0))
        if litres > 0:
            mat = litres * float(cost_map.get("painting_material_per_litre", 0.0))
            lab = paintable * float(cost_map.get("painting_labor_per_sqft", 0.0))
            add_line(img, "Painting", litres, "litres", mat, lab)
        # Flooring
        flr = float(q.get("flooring_area_sqft", 0.0))
        if flr > 0:
            mat = flr * float(cost_map.get("tiling_material_per_sqft", 0.0))
            lab = flr * float(cost_map.get("tiling_labor_per_sqft", 0.0))
            add_line(img, "Flooring (tiling)", flr, "sqft", mat, lab)
        # Ceiling
        ceil = float(q.get("ceiling_area_sqft", 0.0))
        if ceil > 0:
            mat = ceil * float(cost_map.get("ceiling_material_per_sqft", 0.0))
            lab = ceil * float(cost_map.get("ceiling_labor_per_sqft", 0.0))
            add_line(img, "Ceiling Finish", ceil, "sqft", mat, lab)
        # Electrical
        epts = float(q.get("electrical_points", 0.0))
        if epts > 0:
            mat = epts * float(cost_map.get("electrical_point_material", 0.0))
            lab = epts * float(cost_map.get("electrical_point_labor", 0.0))
            add_line(img, "Electrical Points", epts, "points", mat, lab)
        # Plumbing
        ppts = float(q.get("plumbing_points", 0.0))
        if ppts > 0:
            mat = ppts * float(cost_map.get("plumbing_point_material", 0.0))
            lab = ppts * float(cost_map.get("plumbing_point_labor", 0.0))
            add_line(img, "Plumbing Points", ppts, "points", mat, lab)
        # Furniture (future)
        fcnt = float(q.get("furniture_count", 0.0))
        if fcnt > 0:
            mat = fcnt * float(cost_map.get("furniture_unit_avg", 0.0))
            lab = 0.0
            add_line(img, "Furniture (avg unit)", fcnt, "units", mat, lab)

    df_room_lines = pd.DataFrame(per_room_rows)
    if not df_room_lines.empty:
        df_room_totals = (df_room_lines
                          .groupby("image_id", as_index=False)[["material_cost","labor_cost","total"]]
                          .sum())
        df_room_totals["pre_tax_total"] = df_room_totals["total"]
        df_room_totals["tax_amt"] = df_room_totals["pre_tax_total"] * float(tax_pct)
        df_room_totals["post_tax_total"] = df_room_totals["pre_tax_total"] + df_room_totals["tax_amt"]

        calibration_applied = (cal_method == "scale" and cal_factor and cal_factor != 1.0)
        if calibration_applied:
            df_room_totals["calibrated_total"] = df_room_totals["post_tax_total"] * cal_factor

        df_room_lines.to_csv("data/reports/breakdown_per_room.csv", index=False)
        df_room_totals.to_csv("data/reports/breakdown_per_room_totals.csv", index=False)
    else:
        # empty placeholders if nothing
        pd.DataFrame(columns=["image_id","item","qty","unit","material_cost","labor_cost","total"])\
          .to_csv("data/reports/breakdown_per_room.csv", index=False)
        pd.DataFrame(columns=["image_id","material_cost","labor_cost","total",
                              "pre_tax_total","tax_amt","post_tax_total","calibrated_total"])\
          .to_csv("data/reports/breakdown_per_room_totals.csv", index=False)

    # ---------- global summary (existing) ----------
    rows = []
    if not df_room_lines.empty:
        # aggregate from per-room lines to keep one source of truth
        df = df_room_lines.copy()
        for item in df["item"].unique():
            sub = df[df["item"] == item]
            rows.append(dict(
                item=item,
                qty=sub["qty"].sum(),
                unit=sub["unit"].iloc[0],
                material_cost=sub["material_cost"].sum(),
                labor_cost=sub["labor_cost"].sum(),
                total=sub["total"].sum()
            ))
        df_summary = pd.DataFrame(rows)
    else:
        df_summary = pd.DataFrame(columns=["item","qty","unit","material_cost","labor_cost","total"])

    total_pre_tax = float(df_summary["total"].sum()) if not df_summary.empty else 0.0
    tax_amt = total_pre_tax * float(tax_pct)
    total_post_tax = total_pre_tax + tax_amt

    total_calibrated = total_post_tax
    calibration_applied = False
    if cal_method == "scale" and cal_factor and cal_factor != 1.0:
        total_calibrated = total_post_tax * cal_factor
        calibration_applied = True

    df_summary.to_csv("data/reports/breakdown.csv", index=False)

    metrics = {
        "total_pre_tax": total_pre_tax,
        "tax_pct": tax_pct,
        "tax_amt": tax_amt,
        "total_post_tax": total_post_tax,
        "calibration_factor": cal_factor if calibration_applied else 1.0,
        "total_calibrated": total_calibrated,
        "city": city
    }
    with open("data/reports/metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    html = Template(REPORT_TMPL).render(
        project_name=P["report"]["project_name"],
        owner=P["report"]["owner"],
        currency=currency,
        city=city,
        tax_pct=tax_pct,
        total_pre_tax=total_pre_tax,
        tax_amt=tax_amt,
        total_post_tax=total_post_tax,
        calibration_applied=calibration_applied,
        calibration_factor=cal_factor,
        total_calibrated=total_calibrated,
        rows=rows
    )
    with open("data/reports/report.html", "w", encoding="utf-8") as f:
        f.write(html)

    print("Wrote report, summary CSV, per-room CSVs, and metrics.")

if __name__ == "__main__":
    main()


