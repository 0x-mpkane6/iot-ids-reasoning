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

## Kết quả reasoning layer từ full run

[`reasoning/rq2_summary.md`](reasoning/rq2_summary.md) tổng hợp hai full run thành các bảng và nhận xét dùng cho RQ2 trong báo cáo; [`reasoning/rq2_overall.csv`](reasoning/rq2_overall.csv) và [`reasoning/rq2_by_class.csv`](reasoning/rq2_by_class.csv) chứa số liệu tương ứng để dựng bảng hoặc hình.

`reasoning/` được nhập từ `iot-ids-reasoning-layer.zip` (18/11/2026). Các file `results.json`, `results.csv` và `summary.md` trong các thư mục batch là kết quả đã chạy, không phải kết quả tạo lại khi giải nén. [`reasoning/summary.md`](reasoning/summary.md) so sánh hai full run. Ba file smoke test ở gốc báo cáo ZIP đã chuyển sang [`demo/`](../demo/).

| Thư mục | Phạm vi | Số flow | LLM |
|---|---|---:|---|
| `reasoning/batch_deepinfra/` | Mẫu cân bằng, 200 flow/lớp | 1.000 | DeepSeek-V4.1-Flash-1017 qua DeepInfra |
| `reasoning/batch_full_deepinfra/` | Toàn bộ test split | 46.194 | DeepSeek-V4.1-Flash-1017 qua DeepInfra |
| `reasoning/batch_full_minimax/` | Toàn bộ test split | 46.194 | MiniMax-M3.1-Flash qua gateway |
| `demo/` | So sánh 1 flow/lớp | 5 flow, 9 bản ghi | ds-flash và gemini-flash-high |
| `reasoning/gemini/` | Thử 5 flow/lớp | 25 flow | gemini-flash-high; 20 yêu cầu được ghi là lỗi HTTP 503 trong `llm_label` |

Full run dùng **RandomForest** làm IDS tầng 1; sáu baseline trong `evaluation/` là thí nghiệm khác. Cột `accepted` chỉ cho biết confidence vượt `gamma_min`, **không** đo nhãn LLM đúng hay sai. Cột `constraint_t_ok` đo ngưỡng 1,5 giây; phần lớn lời gọi LLM từ xa vượt ngưỡng này. Hai full run cùng dùng 46.194 `row_id` duy nhất và có số liệu tổng hợp khớp số dòng JSON/CSV. File ZIP không chứa `results.jsonl` checkpoint, nên `resume_eval.py` không thể tiếp tục trực tiếp từ checkpoint của những lần chạy này.

## Phân tích mở rộng chính sách gọi LLM

[`reasoning/routing_audit/summary.md`](reasoning/routing_audit/summary.md) tổng hợp sweep ngưỡng và kết quả replay; [`reasoning/routing_audit/routing_controls.md`](reasoning/routing_audit/routing_controls.md) trình bày đối chứng ngẫu nhiên cùng số lời gọi và 24 lỗi RF bị bỏ qua. Các phép kiểm tra này chỉ dùng artifact đã lưu và không gọi thêm API.
