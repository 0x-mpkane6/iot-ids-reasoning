# Dữ liệu để vẽ figure và bảng báo cáo

Chưa tạo kết quả mới. Chạy `scripts/RandomForest/evaluate.py --split test` từ
môi trường của dự án để sinh các file trong thư mục `test/`; dùng
`--split validation` để sinh trong `validation/`. Không fit model trong bước này.

| File được sinh | Ý nghĩa và cách dùng |
|---|---|
| `metrics.json` | Báo cáo đầy đủ, cấu hình train, thứ tự lớp, checksum model/dữ liệu, metric và giới hạn đánh giá |
| `summary.csv` | Một dòng metric tổng hợp để lập bảng hoặc so sánh các model |
| `per_class_metrics.csv` | Precision, recall, F1 và support của 5 lớp để vẽ bar chart hoặc bảng |
| `confusion_matrix.csv` | Ma trận đếm: dòng nhãn thật, cột nhãn dự đoán; đọc bằng `pd.read_csv(..., index_col=0)` |
| `confusion_matrix_normalized.csv` | Ma trận chuẩn hóa theo dòng, tổng mỗi dòng bằng 1 |
| `binary_confusion_matrix.csv` | Normal/Attack theo ngưỡng attack_score, mặc định 0.5 |
| `predictions.csv` | row_id, nhãn thật/dự đoán, attack_score, quyết định binary và xác suất từng lớp để phân tích lỗi |
| `roc_curves.csv` | FPR, TPR, threshold cho binary và từng lớp one-vs-rest; có threshold vô hạn ở điểm đầu |
| `precision_recall_curves.csv` | Precision, recall, threshold; điểm cuối không có threshold |
| `feature_importance.csv` | Importance theo độ giảm impurity của RF, dùng cho biểu đồ tham khảo |

Các file là dữ liệu số, chưa vẽ PNG/PDF và chưa cần matplotlib. Khi viết báo cáo,
có thể dùng matplotlib để đọc CSV và vẽ mà không phải train/evaluate lại.
`curve_metrics` trong JSON lưu ROC-AUC và average precision. Average precision
khác tích phân hình thang dưới đường PR. Importance không phải giải thích nhân quả.

Quyết định binary theo ngưỡng có thể khác việc coi mọi nhãn argmax khác Normal
là attack; báo cáo phân biệt hai tỷ lệ false positive này. Thời gian batch chia
cho số mẫu không phải latency một flow. Split theo nhóm feature không chứng
minh tổng quát hóa sang phiên capture độc lập hay mạng thật.
