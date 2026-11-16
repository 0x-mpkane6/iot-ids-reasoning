# Confusion matrix cho sáu model trên tập test

```bash
.venv/bin/python scripts/figure/confusion_matrices.py
```

Đọc `evaluation/<Model>/test/confusion_matrix.csv` và đối chiếu với `metrics.json`
của RF, DT, KNN, CNN, LSTM và CNN-LSTM. Kiểm tra cùng nhãn, số mẫu thật từng lớp
và checksum test CSV trước khi vẽ. Không train/evaluate lại.

Script chỉ xuất **7 ảnh PNG 300 dpi** vào `figures/`: sáu hình riêng từng model
và một hình tổng hợp 2×3. Mỗi ô ghi số mẫu, dòng là nhãn thật, cột là dự đoán.
Thứ tự lớp lấy từ `configs/iotid20.json`. Tất cả hình dùng cùng thang màu để so
sánh số đếm. Không xuất PDF hoặc ảnh normalized.

Hình tổng hợp: `figures/all_models_confusion_matrix_test_counts.png`.
Có thể đổi `--output-dir` hoặc `--dpi`. Chạy lại ghi đè bảy ảnh cùng tên.
