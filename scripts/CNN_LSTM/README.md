# CNN_LSTM

Cấu hình, định nghĩa đầu vào và cách đọc kết quả: [hướng dẫn chung](../README.md).

```bash
.venv/bin/python scripts/CNN_LSTM/train.py
.venv/bin/python scripts/CNN_LSTM/evaluate.py --split validation
.venv/bin/python scripts/CNN_LSTM/evaluate.py --split test
```

Model lưu trong `models/CNN_LSTM/`, metadata trong `training.json`.
Kết quả đánh giá lưu trong `evaluation/CNN_LSTM/validation/` và `test/`.

Baseline chính đã khóa bằng `configs/baselines.lock.json`. Muốn thử nghiệm, dùng
`--output-dir` riêng ở train/evaluate và `--model` trỏ tới artifact mới.
Chỉ dùng `--overwrite-frozen` khi chủ động thay baseline, rồi kiểm tra và cập nhật manifest.
