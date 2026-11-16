# Kiểm tra code (unit tests)

Thư mục này kiểm tra tính đúng của code inference, độc lập với dataset test
dùng đánh giá accuracy/F1. `test_ids_inference.py` tạo dữ liệu nhỏ tạm thời để
kiểm tra cả StandardScaler trực tiếp và signed-log + StandardScaler,
cả readout hidden cuối và flatten mọi vị trí; scaler được lưu/nạp đúng, model cho cùng xác suất sau nạp, đúng thứ tự
feature/lớp, kết quả ổn định khi chia batch và từ chối đầu vào sai.

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Không train lại các model chính và không thay đổi kết quả trong `evaluation/`.

`test_frozen_baselines.py` kiểm tra chặn ghi đè baseline đã khóa, cho phép output
thí nghiệm riêng/override chủ động và phát hiện artifact bị thay đổi checksum.
