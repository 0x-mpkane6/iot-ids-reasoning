# TÁI HIỆN VÀ MỞ RỘNG PHƯƠNG PHÁP PHÁT HIỆN TẤN CÔNG MẠNG TRONG MÔI TRƯỜNG IOT BẰNG HỌC MÁY VÀ MÔ HÌNH NGÔN NGỮ LỚN

Đề tài tái hiện và mở rộng kiến trúc IDS--LLM của ThinkFast, gồm một tầng học máy phát hiện bất thường trên lưu lượng mạng và một tầng LLM bổ sung nhận định, mức độ nghiêm trọng và khuyến nghị cho cảnh báo. Repository được tổ chức theo ba phần chính: đánh giá sáu mô hình IDS trên IoTID20; khảo sát ngưỡng và chính sách chuyển tiếp cảnh báo nhằm giảm số lời gọi LLM; triển khai testbed ESP32--PC với mô hình Random Forest riêng, lưu bằng chứng cảnh báo và minh họa phân tích hậu kiểm bằng Gemini.

***Môn học:** NT204 - Hệ thống tìm kiếm, phát hiện và ngăn ngừa xâm nhập*

## Cấu trúc repository

| Thư mục/tệp | Nội dung |
|---|---|
| `configs/` | Cấu hình dữ liệu, mô hình, reasoning và các khóa cấu hình baseline |
| `dataset/` | Dữ liệu IoTID20 đã xử lý, chỉ số các tập train/validation/test và hướng dẫn tải dữ liệu thô |
| `scripts/` | Script chuẩn bị dữ liệu, huấn luyện, đánh giá, reasoning, audit, vẽ hình và chạy gateway |
| `models/` | Thông tin huấn luyện và các mô hình được lưu; trọng số baseline không được commit |
| `evaluation/` | Kết quả validation/test, dự đoán, báo cáo theo lớp và ma trận nhầm lẫn |
| `reasoning/` | Pipeline IDS--LLM, prompt, client API, telemetry và mitigation |
| `threshold-audit/` | Chọn ngưỡng trên validation, kiểm chứng baseline và đánh giá routing |
| `reports/` | Kết quả reasoning, routing audit và các lượt chạy testbed ESP32 |
| `firmware/` | Firmware ESP32 cho gateway và chương trình demo |
| `figures/` | Các hình được tạo cho báo cáo |
| `tests/` | Kiểm thử cấu hình, suy luận, reasoning và mô hình testbed |

## Tái lập kết quả

### 1. Cài đặt môi trường

```powershell
python -m pip install -r requirements.txt
```

### 2. Baseline và phân tích routing

```powershell
python scripts/train_baselines.py
python scripts/figure/confusion_matrices.py
python threshold-audit/verify_baseline.py
python scripts/reasoning/plot_routing_heatmap.py
python threshold-audit/select_threshold.py
```

`train_baselines.py` tái sử dụng mô hình đã đóng băng nếu có. Với bản clone mới, cần tải dữ liệu thô theo [hướng dẫn](dataset/raw/DOWNLOAD_IOTID20.md) và kiểm tra đường dẫn trong `configs/iotid20.json` để huấn luyện lại. Các script routing sử dụng dự đoán RF và phản hồi LLM đã lưu, không gọi lại API.

### 3. Demo trực tiếp trên testbed ESP32--PC

Cài thêm dependency cho gateway và Gemini:

```powershell
python -m pip install -r scripts/demo/requirements-gateway.txt -r requirements-reasoning.txt
```

Đặt Gemini API key trong `API_key.md` hoặc biến môi trường `GEMINI_API_KEY`, kết nối ESP32 rồi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\CHAY_DEMO_LLM.ps1 -Count 8
```

Cổng mặc định là `COM3`; có thể đổi bằng tham số `-Port`. Khi Wi-Fi của PC kết nối với ESP32, cần duy trì Internet qua Ethernet hoặc USB tethering để gọi Gemini. Chi tiết các lệnh và cách đọc kết quả nằm trong [LENH_QUAY_VIDEO_DEMO.md](LENH_QUAY_VIDEO_DEMO.md).

## Video demo

[Xem video demo testbed ESP32--PC trên Google Drive](https://drive.google.com/drive/folders/1UCCTxAtwCXm89Gee3IvQpz4kyuq2amQB)

Thư mục gồm hai video:

- **Demo đầy đủ:** toàn bộ tám kịch bản thử nghiệm trên testbed.
- **Demo nhanh:** hai kịch bản tiêu biểu.

## Tài liệu kết quả

- [Kết quả testbed ESP32](ESP32_RESULTS.md)
- [Kết quả phân tích routing](threshold-audit/results.md)
- [Tổng hợp các báo cáo thực nghiệm](reports/README.md)
- [Hướng dẫn các script](scripts/README.md)
