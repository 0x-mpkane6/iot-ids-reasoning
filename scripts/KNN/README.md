# KNN

Cấu hình, định nghĩa đầu vào và cách đọc kết quả: [hướng dẫn chung](../README.md).

```bash
.venv/bin/python scripts/KNN/train.py
.venv/bin/python scripts/KNN/evaluate.py --split validation
.venv/bin/python scripts/KNN/evaluate.py --split test
```

Model lưu trong `models/KNN/`, metadata trong `training.json`.
Kết quả đánh giá lưu trong `evaluation/KNN/validation/` và `test/`.
