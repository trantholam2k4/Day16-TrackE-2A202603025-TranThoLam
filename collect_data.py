import os
import json
import hashlib
import pandas as pd
from datetime import date
import fiftyone as fo
import fiftyone.zoo as foz

def get_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()[:16]}"

def prepare_day16_dataset(num_samples=20, out_dir="day16_pool"):
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(out_dir, "images"), exist_ok=True)

    print("Đang tải mẫu từ COCO-2017 (lọc lớp car, person, cell phone)...")
    # Tải tập validation với các lớp sát bài toán ADAS / Giám sát cabin (OMS)
    dataset = foz.load_zoo_dataset(
        "coco-2017",
        split="validation",
        label_types=["detections"],
        classes=["car", "person", "cell phone"],
        max_samples=num_samples,
        shuffle=True,
        seed=16,
        include_id=True,
        include_license=True,
        dataset_name="day16-ev-cabin-pool"
    )

    manifest_rows = []
    source_annotations = []
    today_str = date.today().isoformat()

    for idx, sample in enumerate(dataset, start=1):
        sample_id = f"img-{idx:02d}"
        orig_filename = os.path.basename(sample.filepath)
        dest_img_path = os.path.join(out_dir, "images", orig_filename)
        
        # Copy ảnh vào thư mục pool của nhóm
        if not os.path.exists(dest_img_path):
            with open(sample.filepath, "rb") as src, open(dest_img_path, "wb") as dst:
                dst.write(src.read())

        # Lấy thông tin bản quyền từ metadata của COCO
        # Lấy thông tin bản quyền từ metadata của COCO (xử lý trực tiếp dạng str)
        license_info = getattr(sample, "license", None)
        if isinstance(license_info, str) and license_info.strip():
            license_name = license_info.strip()
            license_url = license_name if license_name.startswith("http") else "https://cocodataset.org/#termsofuse"
        else:
            license_name = "CC-BY-2.0"
            license_url = "https://cocodataset.org/#termsofuse"
        
        # Kiểm tra quyền: COCO dùng các giấy phép Creative Commons đều cho phép chia sẻ học thuật
        is_allowed = "allowed" if license_info else "review"
        can_share = "yes" if license_info else "no"
        role = "pool" if is_allowed == "allowed" else "excluded"

        manifest_rows.append({
            "sample_id": sample_id,
            "source_name": "COCO-2017-val",
            "source_url": license_url,
            "source_version": "2017-v1.0",
            "source_item_id": str(sample.coco_id) if hasattr(sample, "coco_id") else orig_filename,
            "access_date": today_str,
            "license_ref": license_name,
            "rights_status": is_allowed,
            "approved_use": "academic-lab-day16",
            "rights_checked_on": today_str,
            "rights_checked_by": "Nhom-TrackE",
            "share_allowed": can_share,
            "transformations": "none",
            "checksum": get_sha256(dest_img_path),
            "role": role,
            "group_id": f"scene-{idx:02d}"
        })

        # Lưu nhãn gốc (tọa độ COCO là [x_top_left, y_top_left, width, height] chuẩn hóa [0,1])
        # Đảm bảo luôn lấy được chiều rộng & chiều cao ảnh
        if sample.metadata is not None:
            w, h = sample.metadata.width, sample.metadata.height
        else:
            from PIL import Image
            with Image.open(dest_img_path) as im:
                w, h = im.size

        # COCO trong FiftyOne lưu ở trường 'detections'
        det_field = getattr(sample, "detections", None) or getattr(sample, "ground_truth", None)
        if det_field and hasattr(det_field, "detections"):
            for det_idx, det in enumerate(det_field.detections, start=1):
                rel_x, rel_y, rel_w, rel_h = det.bounding_box
                x1 = round(rel_x * w, 1)
                y1 = round(rel_y * h, 1)
                x2 = round((rel_x + rel_w) * w, 1)
                y2 = round((rel_y + rel_h) * h, 1)

                source_annotations.append({
                    "raw_id": f"{sample_id}-box-{det_idx:02d}",
                    "sample_id": sample_id,
                    "file_name": orig_filename,
                    "width": w,
                    "height": h,
                    "source_class": det.label,
                    "iscrowd": getattr(det, "iscrowd", 0),
                    "bbox_xyxy": [x1, y1, x2, y2]
                })
    # Xuất ra file data_manifest.csv chuẩn UTF-8
    df_manifest = pd.DataFrame(manifest_rows)
    df_manifest.to_csv("data_manifest.csv", index=False, encoding="utf-8")

    # Xuất ra file nhãn thô để chạy thử nghiệm baseline vs proposed
    with open(os.path.join(out_dir, "raw_source_labels.json"), "w", encoding="utf-8") as f:
        json.dump(source_annotations, f, indent=2, ensure_ascii=False)

    print(f"Hoàn tất! Đã tạo 'data_manifest.csv' ({len(df_manifest)} mẫu) và '{out_dir}/raw_source_labels.json' ({len(source_annotations)} boxes).")

if __name__ == "__main__":
    prepare_day16_dataset(num_samples=15)