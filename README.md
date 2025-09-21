# Interior Design Cost Estimator — DVC Pipeline (4 Modules)

This repository implements your **new idea** with a clean, reproducible **DVC** pipeline aligned to your 4 modules:

- **M1: Tabular & Image Preprocessing/Modeling**
- **M2: Quantity Estimation (from dimensions & detections)**
- **M3: Cost Mapping (city, labor, material indices)**
- **M4: Fusion, Calibration & Reporting**

You will **train models on Colab** and **use the downloaded weights locally**. This repo includes:
- Code to run inference from a **pre-trained YOLO** model for room item detections.
- Tabular preprocessing and join with image IDs/room sizes.
- Quantity estimation from detections + room area.
- Cost mapping based on city indices/material & labor.
- Final fusion, calibration, and a beautiful HTML report + CSV breakdown.

## Quickstart

```bash
# 1) Clone new repo and install
pip install -r requirements.txt

# 2) Init git + dvc (in a fresh repo)
git init
dvc init

# 3) Put your data & weights
# Images:
#   data/raw/images/<your_jpgs_and_pngs>
# Tabular:
#   data/raw/tabular.csv
# City indices:
#   data/raw/city_cost_indices.csv
# YOLO weights (from Colab):
#   data/models/image/weights/best.pt
#
# You can also update paths via params.yaml

# 4) Run the whole pipeline
dvc repro

# 5) See outputs
open data/reports/report.html
```

> Tip: Configure a DVC remote (S3, GDrive, etc.) if you want to version data/weights.
> ```bash
> dvc remote add -d storage <your-remote-url>
> dvc push
> ```

### Expected Inputs

- `data/raw/images/` — All room images. The file name (without extension) is used as `image_id`.
- `data/raw/tabular.csv` — Must include at least: `image_id`, `City`, `Area_Sqft`, and any other attributes you have.
- `data/raw/city_cost_indices.csv` — City-wise `City`, `City_Multiplier`, `Labor_Day_Rate_Min`, `Labor_Day_Rate_Max`, `Material_Price_Index`.
- `data/models/image/weights/best.pt` — Your downloaded YOLO weights from Colab.

### Module→Stage Map

- **M1**
  - `m1_tabular_preprocess` → cleans `tabular.csv` → `data/interim/tabular_clean.parquet`
  - `m1_image_manifest` → scans images → `data/interim/images_manifest.csv`
  - `m1_image_infer` → runs YOLO on images → `data/features/image_detections.jsonl`
- **M2**
  - `m2_quantity_estimation` → uses detections + tabular area → `data/features/quantities.parquet`
- **M3**
  - `m3_cost_mapping` → builds city-wise unit rates → `data/features/cost_map.parquet`
- **M4**
  - `m4_fusion_report` → final itemized costs + calibration → `data/reports/breakdown.csv`, `data/reports/report.html`, `data/reports/metrics.json`

### Colab Training (outline)
Train your detector/classifier on Colab as you prefer. Export weights to `best.pt` and put them at `data/models/image/weights/best.pt`. Adjust `params.yaml:image.weights_path` if needed.

### Params
All knobs live in `params.yaml`:
- Detection thresholds, class→category map (`configs/labels.yaml`).
- Quantity estimation defaults (e.g., paint coverage, typical item dimensions).
- Cost base rates + chosen city + tax, etc.
- Calibration factor and report options.

---

**Enjoy!** This is structured for fast iteration + clean panel demos.
