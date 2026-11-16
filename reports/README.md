# Báo cáo kiểm tra baseline

- `configuration_audit.json` / `.md`: audit trước lần train lại; mô tả các vấn đề của cấu hình cũ và ablation RF trên validation. Đây là bản lịch sử.
- `retraining_audit.md`: kết luận audit và giới hạn chất lượng dễ đọc.
- `retraining_audit.json`: audit sau train lại, gồm phân bố dữ liệu, checksum, metric train/validation/test, per-class report, kiểm tra archive và giới hạn thí nghiệm.
- `retraining_comparison.csv`: so sánh accuracy/macro-F1 trước và sau, cho từng model và split.

Chạy lại audit từ gốc repo:

```bash
.venv/bin/python scripts/audit_baselines.py
```

Audit kiểm tra sáu model theo `configs/baselines.lock.json`, không tự train hay thay cấu hình. Audit suy luận lại một phần validation/test để đối chiếu bảng dự đoán, đồng thời tính train metrics cho các model ngoại trừ KNN (tránh truy vấn lại toàn bộ train rất tốn chi phí). Các số trước/sau dùng cùng split và samples. Không dùng kết quả này để khẳng định tái lập chính xác ThinkFast.
