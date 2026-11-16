# Figure cho báo cáo

Tạo lại bằng `python scripts/figure/confusion_matrices.py`.
Nguồn là kết quả **test** của sáu model. Thư mục giữ đúng 7 ảnh PNG 300 dpi:

- `RandomForest_confusion_matrix_test_counts.png`
- `DecisionTree_confusion_matrix_test_counts.png`
- `KNN_confusion_matrix_test_counts.png`
- `CNN_confusion_matrix_test_counts.png`
- `LSTM_confusion_matrix_test_counts.png`
- `CNN_LSTM_confusion_matrix_test_counts.png`
- `all_models_confusion_matrix_test_counts.png`: tổng hợp cả sáu model.

Mỗi ô hiển thị số mẫu; trục dọc là nhãn thật, trục ngang là dự đoán. Mọi hình
sử dụng cùng thang màu. Script không tạo PDF hoặc bản normalized.
