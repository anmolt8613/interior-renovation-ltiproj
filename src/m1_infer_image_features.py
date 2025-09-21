import os
import json
import pandas as pd
from utils.io import load_params, ensure_dir, write_jsonl

def load_labels_map(path):
    import yaml
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def main():
    P = load_params()
    weights = P["image"]["weights_path"]
    conf = P["image"]["conf"]
    iou = P["image"]["iou"]
    max_det = P["image"]["max_det"]
    device = P["image"]["device"]
    save_vis = P["image"]["save_vis"]
    vis_dir = P["image"]["vis_dir"]
    labels_map_path = P["image"]["labels_map_path"]

    # Lazy import ultralytics
    try:
        from ultralytics import YOLO
    except Exception as e:
        raise RuntimeError("Ultralytics is required for inference. Install with `pip install ultralytics`.") from e

    if not os.path.exists(weights):
        raise FileNotFoundError(f"YOLO weights not found at {weights}")

    labels_map = load_labels_map(labels_map_path)

    df_manifest = pd.read_csv("data/interim/images_manifest.csv")
    model = YOLO(weights)

    if save_vis:
        ensure_dir(vis_dir)

    out = []
    for _, row in df_manifest.iterrows():
        img_path = row["path"]
        image_id = row["image_id"]
        results = model.predict(
            source=img_path,
            conf=conf,
            iou=iou,
            max_det=max_det,
            device=device,
            save=save_vis,
            project=vis_dir if save_vis else None,
            name=image_id if save_vis else None,
            verbose=False
        )
        # Handle first batch result
        r = results[0]
        boxes = r.boxes
        if boxes is None:
            continue

        for i in range(len(boxes)):
            cls_idx = int(boxes.cls[i].item())
            conf_i = float(boxes.conf[i].item())
            xyxy = boxes.xyxy[i].tolist()
            cls_name = r.names.get(cls_idx, str(cls_idx))
            mapped = labels_map.get(cls_name, {"category": "other", "unit": "count"})

            out.append({
                "image_id": image_id,
                "path": img_path,
                "class": cls_name,
                "category": mapped.get("category", "other"),
                "unit": mapped.get("unit", "count"),
                "conf": conf_i,
                "bbox_xyxy": [float(x) for x in xyxy]
            })

    ensure_dir("data/features")
    out_path = "data/features/image_detections.jsonl"
    write_jsonl(out_path, out)
    print(f"Wrote {len(out)} detections to {out_path}")

if __name__ == "__main__":
    main()
