import json
import pandas as pd
from jinja2 import Template
from utils.io import load_params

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
  <p>Total (pre-tax): {{ currency }}{{ total_pre_tax:,.0f }}</p>
  <p>GST/Tax ({{ tax_pct*100 }}%): {{ currency }}{{ tax_amt:,.0f }}</p>
  <p>Grand Total (post-tax): <b>{{ currency }}{{ total_post_tax:,.0f }}</b></p>
  {% if calibration_applied %}
  <p>Calibrated (x{{ calibration_factor }}): <b>{{ currency }}{{ total_calibrated:,.0f }}</b></p>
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

    qty = pd.read_parquet("data/features/quantities.parquet")
    cost = pd.read_parquet("data/features/cost_map.parquet")
    cost_map = dict(zip(cost["key"], cost["unit_rate"]))

    rows = []

    # Painting
    if "paint_litres_est" in qty.columns:
        litres = qty["paint_litres_est"].sum()
        mat = litres * cost_map.get("painting_material_per_litre", 0.0)
        lab = qty["paintable_area_sqft"].sum() * cost_map.get("painting_labor_per_sqft", 0.0)
        rows.append(dict(item="Painting", qty=litres, unit="litres", material_cost=mat, labor_cost=lab, total=mat+lab))

    # Electrical points
    if "electrical_points" in qty.columns:
        points = qty["electrical_points"].sum()
        mat = points * cost_map.get("electrical_point_material", 0.0)
        lab = points * cost_map.get("electrical_point_labor", 0.0)
        rows.append(dict(item="Electrical Points", qty=points, unit="points", material_cost=mat, labor_cost=lab, total=mat+lab))

    # Furniture (avg unit)
    if "furniture_count" in qty.columns:
        cnt = qty["furniture_count"].sum()
        mat = cnt * cost_map.get("furniture_unit_avg", 0.0)
        lab = 0.0
        rows.append(dict(item="Furniture (avg unit)", qty=cnt, unit="units", material_cost=mat, labor_cost=lab, total=mat+lab))

    # You can add more rows here (tiling, ceiling, plumbing etc.) once quantities are modeled.

    df = pd.DataFrame(rows)

    total_pre_tax = float(df["total"].sum()) if not df.empty else 0.0
    tax_amt = total_pre_tax * float(tax_pct)
    total_post_tax = total_pre_tax + tax_amt

    total_calibrated = total_post_tax
    calibration_applied = False
    if cal_method == "scale" and cal_factor and cal_factor != 1.0:
        total_calibrated = total_post_tax * cal_factor
        calibration_applied = True

    # Save breakdown CSV
    df.to_csv("data/reports/breakdown.csv", index=False)

    # Save metrics JSON (for DVC tracking)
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

    # Render HTML report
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

    print("Wrote report to data/reports/report.html and metrics to data/reports/metrics.json")

if __name__ == "__main__":
    main()
