# Đánh giá sáu mô hình IDS trên IoTID20

Kết quả **đã có đầy đủ** cho Decision Tree (DT), Random Forest (RF), KNN, CNN, LSTM và CNN–LSTM ở cả `validation` và `test`. Mỗi mô hình được đánh giá trên cùng **46.194 flow test**, với năm lớp `Normal`, `DoS`, `Mirai`, `Scan`, `MITM ARP Spoofing`. Các chỉ số dưới đây được đọc từ `test/metrics.json` của từng mô hình; không cần chạy lại mô hình hay gọi API.

## Bảng tổng hợp trên tập test

| Mô hình | Accuracy (%) | Precision macro (%) | Recall macro (%) | F1 macro (%) | F1 weighted (%) | Thời gian batch quy đổi (ms/flow) |
|---|---:|---:|---:|---:|---:|---:|
| DT | 97,35 | 93,89 | 97,78 | 95,53 | 97,46 | 0,0005 |
| RF | 98,55 | 97,92 | 97,24 | 97,57 | 98,55 | 0,0033 |
| KNN | 93,35 | 89,93 | 89,18 | 89,39 | 93,35 | 0,4651 |
| CNN | 91,59 | 88,04 | 83,94 | 85,81 | 91,34 | 0,3760 |
| LSTM | 90,75 | 87,86 | 79,72 | 82,89 | 90,05 | 0,1499 |
| CNN–LSTM | 91,03 | 87,52 | 80,06 | 82,89 | 90,29 | 0,0628 |

Precision, recall và F1 `macro` là trung bình không trọng số của năm lớp. F1 `weighted` có tính đến số mẫu từng lớp; vì Mirai chiếm phần lớn tập test, chỉ số này có thể che bớt lỗi ở lớp nhỏ. Thời gian ở cột cuối là `predict_proba_batch_seconds / rows × 1000`, **không phải** độ trễ của một flow đo riêng lẻ hay thời gian suy luận trên gateway. Thời gian huấn luyện và kích thước model nằm trong `baselines_summary.csv`.

## File dùng để lập bảng và hình

| File trong `evaluation/<model>/<split>/` | Nội dung |
|---|---|
| `metrics.json` | Accuracy, macro/weighted F1, báo cáo precision/recall/F1 theo lớp, ROC-AUC, average precision, metadata và checksum |
| `summary.csv` | Chỉ số tổng hợp và thời gian batch quy đổi |
| `per_class_metrics.csv` | Precision, recall, F1 và support của từng lớp |
| `confusion_matrix.csv` | Số flow: dòng nhãn thật, cột nhãn dự đoán |
| `confusion_matrix_normalized.csv` | Confusion matrix chuẩn hóa theo dòng |
| `predictions.csv` | Dự đoán từng flow theo `row_id`, phục vụ kiểm tra lỗi và tầng reasoning |

Hình tổng hợp sáu confusion matrix nằm tại [`../figures/all_models_confusion_matrix_test.png`](../figures/all_models_confusion_matrix_test.png), tạo từ `test/confusion_matrix.csv` của từng mô hình bằng `python scripts/figure/confusion_matrices.py`.

**Giới hạn khi đối chiếu bài báo:** Bảng này phản ánh cấu hình, cách chia dữ liệu và phần cứng thực nghiệm của nhóm. Nó có thể dùng để so sánh sáu mô hình **trong cùng thí nghiệm**, nhưng không chứng minh tái tạo đúng các trị số hoặc độ trễ gateway của ThinkFast. Điểm số xác suất IDS chưa được hiệu chuẩn; accuracy và F1 của tầng IDS cũng không phải độ chính xác của tầng LLM.
