# Cải thiện chất lượng RF trên ESP32 thật — 2026-11-26

RF lab v1 đã chạy live trên ESP32 → Wi-Fi → gateway → extractor → model →
alert. Trên hai capture test mới sau khi cố định model, hệ thống giảm báo động
giả từ **102/102 xuống 0/102 flow bình thường/đối chứng**, đồng thời phát alert
ở **32/34 flow quét cổng**. Đây là model chuyên biệt **Normal/PortScan**, không
phải bản nâng accuracy năm lớp IoTID20.

## Kết quả trên dữ liệu chưa dùng để train/validation

Nguồn: [evaluation.json](evaluation.json),
[dự đoán đối chiếu từng flow](predictions.csv),
[test 1](../lab_test_01/summary.json), [test 2](../lab_test_02/summary.json).

| Kịch bản | Số flow | Alert baseline IoTID20 | Alert RF lab |
|---|---:|---:|---:|
| Telemetry bình thường | 34 | 34 | 0 |
| Burst có giới hạn, không chứng minh gây DoS | 34 | 34 | 0 |
| Retry cùng một dịch vụ không hoạt động | 34 | 34 | 0 |
| Thử kết nối nhiều cổng | 34 | 34 | 32 |

Tại threshold cố định 0,70, precision của **alert quét cổng** là **100%**,
recall **94,12%**, F1 **96,97%**. Ma trận theo hàng ground truth
Normal/PortScan, cột không-alert/alert: `[[102, 0], [2, 32]]`.
Baseline được đối chiếu theo alert/không-alert; không gọi nhãn DoS của baseline
là phân loại PortScan chính xác.

Mỗi đợt scan bỏ qua alert cho probe đầu tiên; vẫn tính cả hai flow này là
false negative, không loại warm-up để tăng metric. Đợt 1 phát alert từ probe
thứ hai sau **2,435 s** tính từ gói đầu của đợt; đợt 2 là **2,609 s**.
Độ trễ gồm timeout flow 2 giây; inference trung bình riêng lần lượt
**28,64 ms** và **31,31 ms**.

Metric trên là **quyết định phát alert**, không phải nhãn argmax. Hai lần retry
đầu của kịch bản `unavailable` vẫn có nhãn argmax PortScan với score khoảng
0,568, nhưng không vượt ngưỡng 0,70 nên không phát alert. Probability và nhãn
thô được giữ nguyên trong `predictions.jsonl`, không sửa thành Normal để làm
báo cáo đẹp hơn.

## Thay đổi giúp giảm báo động giả

- Giữ nguyên baseline đã khóa; lưu artifact mới tại
  [esp32_lab_rf_v1](../../../models/experiments/esp32_lab_rf_v1/README.md).
- Train bằng chính extractor dùng khi chạy ESP32, thay vì giả định các công
  thức tương thích với build IoTID20 chưa xác định. Gateway kiểm tra hash
  source extractor của model trước inference.
- Dùng 5 số đếm TCP và 3 feature cửa sổ kết nối 3 giây. Không đưa IP, số cổng
  cụ thể, duration, payload length, flow ID hay nhãn scenario vào classifier.
- Bổ sung mẫu bình thường khó: tải burst và retry một cổng lỗi. Một kết nối
  thất bại đơn lẻ không đủ để kết luận có scan.
- Firmware v2 bỏ tên scenario khỏi HTTP payload, hỗ trợ thay nhịp phát và
  thứ tự cổng. Scenario chỉ dùng để ghi nhận ground truth ngoài model.

## Cách tách dữ liệu và kiểm chứng

Kế hoạch: [lab_experiment_plan.json](../lab_experiment_plan.json).
Train trên **136 flow / 2 capture**; validation **48 flow / 1 capture**;
test **136 flow / 2 capture**, thu sau khi model đã được lưu cố định. Không
chia ngẫu nhiên các dòng cùng một capture. Thay đổi thứ tự scenario, tốc độ,
số lượt và port offset giữa các session. Hai session test có tổng **680 gói**
và **68/68 HTTP telemetry** được PC nhận.

[Verification test 1](../lab_test_01/verification.json) và
[verification test 2](../lab_test_02/verification.json) đều PASS: hash PCAP/model,
mỗi frame đúng một lần, packet/payload/header totals, ngữ cảnh tính độc lập từ
PCAP, hash vector, probability RF chạy lại, threshold và alert provenance.
Unit/integration tests: **30 passed, 1 skipped**. Không dùng MockLLM trong kết
quả này, không sửa firewall, không chỉnh threshold sau khi xem test.

Model lab SHA-256:
`4ded42e35111ea90e1b1401804b0a06784ac419bbafdba1bb266819befa52cd9`.
Baseline SHA-256 vẫn là
`e7f31493831db123e8ae9e4c1f09b6ebc687c1bad5e81d7d5e01e47e7144d269`.

## Chạy lại

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo/run_gateway.ps1
```

Wrapper mặc định chọn RF lab. Dùng `-Model Baseline` để đối chiếu baseline.
Hướng dẫn train/evaluate và firmware ở
[firmware/esp32_gateway/README.md](../../../firmware/esp32_gateway/README.md).

Giới hạn: các capture tách biệt nhưng vẫn cùng một ESP32/PC trong một buổi
thực nghiệm. Chưa kiểm thử benign đa dịch vụ, scan chậm, nhiều thiết bị hay
attack khác. 0 báo giả trên 102 flow không có nghĩa false-positive rate ngoài
thực tế bằng 0. Kết quả không chứng minh phát hiện DoS/Mirai/MITM hoặc chất
lượng IDS production.
