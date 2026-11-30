# Đề E — Chuyển nhãn từ nguồn ngoài

**Nhóm 36** chuyển nhãn từ COCO-2017 sang hai lớp `person` và `vehicle`. Bài làm so sánh cách chỉ đổi tên lớp với cách bổ sung kiểm tra khung bao (box) và xử lý vùng bỏ qua.

## Vấn đề và nghiên cứu

Nhãn từ các bộ dữ liệu có thể khác nhau về ý nghĩa lớp và cách xử lý đối tượng nhỏ, đám đông. Vì vậy, chỉ đổi tên lớp chưa đủ để đưa dữ liệu vào bộ nhãn đích. Nhóm thử bổ sung các quy tắc kiểm tra để giảm những nhãn không phù hợp.

Tài liệu COCO được dùng để xác định cấu trúc box và thuộc tính `iscrowd` [1]. KITTI cung cấp ví dụ về xử lý vùng bỏ qua và giới hạn kích thước khi đánh giá [3]. Tài liệu CVAT giúp đối chiếu cách trao đổi nhãn COCO và thuộc tính đám đông [4]. Dữ liệu thực nghiệm trong bài chỉ lấy từ COCO.

### Quy tắc nhãn đích v1

- Giữ `person`; gộp `car`, `truck`, `bus` thành `vehicle`.
- Với `iscrowd=1`, giữ tọa độ, đặt `review` và `ignore=true`. Quy tắc này được xét trước khi lọc lớp.
- Chặn các lớp còn lại hoặc không có quy tắc ánh xạ.
- Kiểm tra tọa độ hữu hạn, box có diện tích dương; cắt phần vượt biên ảnh. Chặn box không hợp lệ hoặc có cạnh dưới **10 px** sau khi cắt.

Ngưỡng 10 px do nhóm lựa chọn. Box được chấp nhận phải thỏa `0 ≤ x1 < x2 ≤ width`, `0 ≤ y1 < y2 ≤ height`. Đầu ra dùng tọa độ pixel theo thứ tự `x1, y1, x2, y2`; nhãn bị chặn vẫn giữ tọa độ khi có để tiện kiểm tra.

Quy tắc chi tiết nằm trong [mapping.csv](evidence/mapping.csv) và [convert_labels.py](convert_labels.py).

## Dữ liệu và quyền sử dụng

Bộ dữ liệu đang dùng gồm **15 ảnh, 180 nhãn thuộc 19 lớp nguồn**. Trong đó có 74 nhãn `person`, 38 `car` và 4 `truck`; chưa có `bus`. Nhóm chọn dữ liệu này vì có cả người, xe và các đối tượng ngoài phạm vi để kiểm tra việc chuyển nhãn.

[collect_data.py](collect_data.py) sử dụng FiftyOne để lấy ảnh từ COCO-2017 validation, lọc theo `car`, `person`, `cell phone`, với seed 16. Box được đổi từ biểu diễn chuẩn hóa của FiftyOne sang pixel và làm tròn một chữ số thập phân. Dữ liệu đầu vào đã lưu tại [raw_source_labels.json](day16_pool/raw_source_labels.json).

Hai phương pháp chạy trên cùng 180 nhãn, toàn bộ ảnh có `role=pool`. Bài chưa chia tập kiểm tra độc lập và không huấn luyện mô hình. Các mã `scene-XX` hiện được đặt theo ảnh, chưa xác minh quan hệ giữa các cảnh.

Nhãn COCO có giấy phép CC BY 4.0; quyền ảnh phụ thuộc chủ sở hữu và giấy phép từng ảnh [2]. Nhóm đã hoàn tất rà soát quyền sử dụng ảnh. Thông tin nguồn và giấy phép được lưu trong [data_manifest.csv](data_manifest.csv).

Đã khôi phục đủ 15 ảnh gốc tại `day16_pool/images/` và đối chiếu khớp checksum trong manifest (16 ký tự đầu của SHA-256). Ảnh gốc được bỏ qua trong Git nên khi clone repo trên máy khác cần bổ sung lại.

## Cài đặt và chạy lại

Bước chuyển nhãn và vẽ ảnh đã được kiểm tra trong môi trường `day08`, dùng **Python 3.12.16** và **Pillow 13.0.0**. Từ thư mục repo, chạy:

```powershell
python convert_labels.py --no-overlay
```

Lệnh đọc nhãn gốc và mapping, ghi lại `evidence/annotations.csv`, sau đó in thống kê. Bước này chỉ dùng thư viện chuẩn Python.

Để tạo ảnh so sánh, bổ sung ảnh gốc rồi chạy:

```powershell
python -m pip install Pillow==13.0.0
python convert_labels.py
```

Đã chạy thành công `python convert_labels.py` trong môi trường `day08`: xử lý **15 ảnh, 180 nhãn**, xuất **366 dòng CSV** và tạo đủ **15 ảnh minh chứng**. Kết quả khớp bảng báo cáo: baseline 1/6, proposed 6/6 ca biên.

## Đối chứng và kết quả

**Baseline** chỉ đổi tên lớp theo mapping, giữ box gốc và giữ tên nguồn nếu không có lớp đích. **Proposed** áp dụng thêm các quy tắc lọc lớp, kiểm tra box và xử lý vùng bỏ qua đã nêu trên.

Mỗi nhãn có một dòng baseline và một dòng proposed trong [annotations.csv](evidence/annotations.csv). Sáu ca biên có thêm dòng expected, dùng làm kết quả kỳ vọng. Tổng cộng có 180 + 180 + 6 = **366 dòng**.

| Trạng thái | Baseline | Proposed |
| --- | --- | --- |
| Đã chuyển (`converted`) | 180/180 (100%) | 112/180 (62,22%) |
| Bị chặn (`blocked`) | 0/180 (0%) | 66/180 (36,67%) |
| Cần xem xét (`review`) | 0/180 (0%) | 2/180 (1,11%) |

Proposed giữ lại **72 nhãn person và 40 nhãn vehicle**, chặn 63 nhãn ngoài phạm vi và 3 nhãn có box quá nhỏ. Hai vùng đám đông được giữ để xem xét.

Bảng dưới chỉ xét các nhãn đã chuyển, `ignore=false`. Các loại lỗi có thể trùng nhau.

| Lỗi đầu ra | Baseline | Proposed |
| --- | --- | --- |
| Box vượt biên hoặc không có diện tích dương | 0/180 (0%) | 0/112 (0%) |
| Lớp ngoài person, vehicle | 64/180 (35,56%) | 0/112 (0%) |
| Có cạnh dưới 10 px | 23/180 (12,78%) | 0/112 (0%) |

### Kiểm tra ca biên

Một ca được tính là khớp khi trạng thái, lớp đích, cờ ignore và bốn tọa độ bằng kết quả kỳ vọng; dung sai **0 px**.

| Annotation | Trường hợp | Baseline | Proposed |
| --- | --- | --- | --- |
| `img-01-box-03` | Box chạm mép ảnh | Khớp | Khớp |
| `img-01-box-14` | Box người nhỏ | Sai | Khớp |
| `img-07-box-20` | Box xe nhỏ | Sai | Khớp |
| `img-01-box-19` | Vùng đám đông người | Sai | Khớp |
| `img-05-box-37` | Vùng crowd ngoài lớp đích | Sai | Khớp |
| `img-01-box-02` | Lớp ngoài phạm vi | Sai | Khớp |
| **Khớp / tổng ca** | | **1/6 (16,67%)** | **6/6 (100%)** |

Các kỳ vọng nằm trong `EXPECTED` của script. Kết quả 6/6 chỉ phản ánh sáu ca đã khai báo, chưa thể xem là độ chính xác trên dữ liệu mới. Thời điểm chốt kỳ vọng và việc kiểm tra độc lập cần được nhóm xác nhận.

### Ảnh minh chứng và cách trình bày

Ảnh ghép đặt baseline bên trái (đỏ), proposed bên phải (xanh lá); vùng cần xem xét có màu cam. Box bị proposed chặn sẽ không được vẽ bên phải.

| Đường dẫn ảnh | Nội dung cần giải thích |
| --- | --- |
| [evidence/overlay_samples/img-01.jpg](evidence/overlay_samples/img-01.jpg) | Box người `img-01-box-14` chỉ rộng 8,4 px, cao 6,2 px. Baseline giữ box, proposed chặn vì dưới ngưỡng 10 px. Vùng crowd `img-01-box-19` được proposed giữ với ignore=true. |
| [evidence/overlay_samples/img-05.jpg](evidence/overlay_samples/img-05.jpg) | Nhãn `img-05-box-37` có lớp nguồn traffic light và iscrowd=1. Proposed giữ vùng này để xem xét vì quy tắc crowd được ưu tiên trước lọc lớp. |
| [evidence/overlay_samples/img-07.jpg](evidence/overlay_samples/img-07.jpg) | Box xe `img-07-box-20` rộng 9,8 px. Baseline đổi thành vehicle và giữ lại; proposed chặn vì không đạt kích thước tối thiểu. |

## Phân tích lỗi và bước tiếp theo

Ca `img-01-box-14` cho thấy hạn chế của việc chỉ đổi tên lớp: box vẫn nằm trong ảnh nhưng không đạt kích thước yêu cầu. Proposed phát hiện và chặn được ca này. Tương tự, việc giữ cờ ignore giúp phân biệt vùng đám đông với một đối tượng riêng lẻ.

Tuy vậy, ngưỡng 10 px có thể loại cả đối tượng nhỏ hữu ích; gộp các loại xe cũng làm mất thông tin chi tiết. Bộ mẫu chưa có box vượt biên cần sửa, tọa độ lỗi hoặc nhãn bus để kiểm tra đầy đủ các nhánh xử lý.

Bước tiếp theo là bổ sung các ca còn thiếu, chốt kỳ vọng trước khi chạy và đánh giá trên cảnh độc lập. Bài chưa đo ảnh hưởng của việc chuyển nhãn lên chất lượng mô hình.

## Demo và đóng góp

Repo: [Day16-TrackE-Nhom36](https://github.com/trantholam2k4/Day16-TrackE-Nhom36).

| Thành viên | Mã học viên | Phân công |
| --- | --- | --- |
| Trần Thọ Lâm | 2A202603025 | Thu thập dữ liệu, lập manifest và kiểm tra nguồn, quyền sử dụng. |
| Lê Trung Tá | 2A202603213 | Viết quy tắc chuyển nhãn, chạy đánh giá và tạo ảnh minh chứng. |
| Đặng Anh Tuyền | 2A202603039 | Hoàn thiện submission.json, viết báo cáo và tổng hợp kết quả. |

Đã kiểm tra đầy đủ bước chuyển nhãn và tạo ảnh minh chứng. Khi demo, chạy lại lệnh, đối chiếu kết quả 1/6 và 6/6, sau đó mở `img-01` để giải thích box người nhỏ bị chặn. Phần demo trước lớp chưa được ghi nhận.

Bài đang để `partial` trong `submission.json`, chờ bổ sung thông tin môi trường thu thập và xác nhận kỳ vọng. Mã nộp bài `group_id` là `03025`, lấy theo 5 số cuối mã học viên của Trần Thọ Lâm.

## Tài liệu tham khảo

1. COCO Consortium. [Data format](https://github.com/cocodataset/cocodataset.github.io/blob/master/dataset/format-data.htm).
2. COCO Consortium. [Terms of Use](https://github.com/cocodataset/cocodataset.github.io/blob/master/dataset/termsofuse.htm).
3. KITTI Vision Benchmark Suite. [Object Detection Evaluation](https://www.cvlibs.net/datasets/kitti/eval_object.php?obj_benchmark=2d).
4. CVAT. [COCO format](https://docs.cvat.ai/docs/dataset_management/formats/format-coco/).
5. Voxel51. [FiftyOne Detection](https://docs.voxel51.com/api/fiftyone.core.labels.html#fiftyone.core.labels.Detection).
