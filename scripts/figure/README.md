# Vẽ sáu confusion matrix trên tập test

```powershell
python -m pip install seaborn==0.13.2
python scripts/figure/confusion_matrices.py
```

Script đọc `evaluation/<Model>/test/confusion_matrix.csv` và đối chiếu nhãn, số mẫu từng lớp, accuracy và checksum test CSV với `metrics.json`. Không train hoặc đánh giá lại mô hình.

Kết quả là **một hình PNG 300 dpi**, [`../../figures/all_models_confusion_matrix_test.png`](../../figures/all_models_confusion_matrix_test.png), gồm sáu ma trận 2×3. Mỗi ô ghi số flow, màu thể hiện tỷ lệ theo nhãn thật. Có thể đổi `--output-dir` hoặc `--dpi`.
