# Kết quả cuối trên ESP32 thật — 27/11/2026

Đã chạy hoàn chỉnh **ESP32 → TCP qua Wi-Fi → gateway trích flow → RandomForest → alert JSONL** trên phần cứng thật. Hai lượt test mới sau khi cố định RF lab v2 thu **792 gói, 144 flow**, nhận đủ **54/54 HTTP telemetry**, không có alert giả trong **90 flow bình thường/đối chứng**, và phát alert ở **48/54 flow quét cổng**. Phát hiện đủ **6/6 đợt quét**, đều từ probe thứ hai.

Đây là kết quả của **RF lab v2 hai lớp Normal/PortScan**, không phải accuracy năm lớp của baseline IoTID20 và không phải mô phỏng bằng CSV/Docker. Model không chạy trên vi điều khiển; ESP32 tạo traffic, PC chạy IDS. Thời gian trong JSON dùng UTC ngày 26/11; thời gian địa phương Việt Nam của lượt khôi phục/test là rạng sáng 27/11/2026.

## 1. Phần cứng và luồng hoạt động thực tế

- ESP32-D0WD-V3, kết nối USB/serial COM3, firmware `esp32-gateway-v3`.
- ESP32 tạo AP `IoT-IDS-ESP32`, IP `192.168.4.1`; PC nối Wi-Fi và nhận `192.168.4.2` trong các lượt test này.
- USB dùng cấp nguồn, lệnh điều khiển và log. **Gói TCP/HTTP đi qua Wi-Fi**, không lấy log serial làm feature.
- PC nhận HTTP ở cổng 18080 và 18101–18104, dùng tshark/Npcap bắt gói hai chiều.
- Gateway đo 79 feature flow và 8 feature ngữ cảnh, lưu đủ **87 feature** để audit; RF v2 dùng **10 feature** về TCP và ngữ cảnh nhân quả 10 giây.
- Model đi qua `reasoning.detector.MLBasedIDS`; alert khi `1 - P(Normal) >= 0.70`, lưu cùng probability, frame nguồn và hash vector.
- PC là endpoint thu dữ liệu kiêm tiến trình IDS, chưa làm router chuyển tiếp traffic của thiết bị thứ ba.

## 2. Những phần đã làm và cải thiện

1. Hoàn thiện firmware chủ động phát traffic thật và gateway capture/inference, thay cho demo chỉ chứng minh bắt được gói.
2. Đối chiếu baseline IoTID20: nó báo sai DoS trên HTTP bình thường. Giữ nguyên artifact/threshold baseline, ghi nhận sai lệch phân phối và chưa xác minh tương đương extractor IoTID20.
3. Tạo RF lab v1 riêng với cùng extractor lúc train/live: trên bài test cũ đạt 0/102 báo giả, 32/34 flow quét có alert. Khi thêm bài khó, v1 báo nhầm HTTP nhiều cổng và bỏ sót scan chậm.
4. Bổ sung HTTP đa dịch vụ, health-check TCP, quét cổng mở và quét chậm. Không đưa tên kịch bản, giá trị cổng, timestamp tuyệt đối, thời lượng flow hay nội dung/độ dài payload vào RF v2.
5. Sửa đóng flow khi gói còn trong hàng đợi: dùng đồng hồ nhận monotonic, chờ queue rỗng; FIN hai phía/RST chờ 250 ms, còn lại timeout im lặng 2 giây. Loại `v2_train_01` bị chia đôi stream khỏi tập train/validation/test.
6. Khôi phục phiên hết token từ hai capture train đã có, thu validation mới, train/freeze v2 rồi thu hai test mới. Không train lại hoặc chỉnh threshold sau test.
7. Kiểm chứng độc lập PCAP, vector và probability; cập nhật wrapper mặc định dùng v2. Lưu cả hai model lab nhỏ trong Git, giữ nguyên byte các artifact có SHA-256 để clone không làm sai checksum do đổi xuống dòng.

## 3. Kết quả test cuối cùng

Nguồn: [evaluation.json](reports/esp32/lab_evaluation_v2/evaluation.json), [đối chiếu từng flow](reports/esp32/lab_evaluation_v2/predictions.jsonl). V2 chạy live; v1 được chấm offline trên **cùng capture và cùng feature** để so sánh. Không so trực tiếp tỷ lệ với bài test cũ có độ khó khác.

| Kịch bản | Nhãn theo thiết kế lab | Số flow | Alert v1 | Alert v2 |
|---|---|---:|---:|---:|
| HTTP telemetry bình thường | Normal | 18 | 0 | 0 |
| Burst HTTP có giới hạn | Normal | 18 | 0 | 0 |
| Retry một dịch vụ không truy cập được | Normal | 18 | 0 | 0 |
| HTTP hợp lệ qua bốn cổng dịch vụ | Normal | 18 | 6 | 0 |
| TCP health-check một cổng mở | Normal | 18 | 0 | 0 |
| Quét nhanh các cổng không phản hồi | PortScan | 18 | 16 | 16 |
| Quét nhiều cổng đang mở | PortScan | 18 | 6 | 16 |
| Quét chậm, nghỉ 3,6 hoặc 4,2 giây giữa lần thử | PortScan | 18 | 0 | 16 |

Tại threshold 0,70, RF v2 có **precision alert 100%, recall 88,89%, F1 94,12%**. Ma trận theo hàng Normal/PortScan, cột không-alert/alert: `[[90, 0], [6, 48]]`. V1 trên cùng dữ liệu có 6/90 báo giả, 22/54 flow quét có alert, recall 40,74%.

**Sáu flow bỏ sót là probe đầu tiên của sáu đợt quét; vẫn được tính trong metric**, không bỏ warm-up. Một kết nối đơn lẻ chưa đủ phân biệt rõ scan với retry/health-check hợp lệ.

Nhãn argmax và alert khác nhau: ma trận nhãn thô v2 là `[[88, 2], [2, 52]]`. Hai lần retry đầu bị gọi PortScan nhưng score khoảng 0,657 dưới 0,70 nên **không phát alert**. Vì vậy không tuyên bố mọi nhãn dự đoán đều đúng hoặc đạt accuracy 100%.

| Lượt test | Gói | Flow | HTTP nhận/định gửi | Alert giả | Alert scan | Kiểm chứng |
|---|---:|---:|---:|---:|---:|---|
| [v2_test_01](reports/esp32/v2_test_01/summary.json) | 352 | 64 | 24/24 | 0/40 | 21/24 | PASS |
| [v2_test_02](reports/esp32/v2_test_02/summary.json) | 440 | 80 | 30/30 | 0/50 | 27/30 | PASS |
| Tổng | 792 | 144 | 54/54 | 0/90 | 48/54 | Cả hai PASS |

Mỗi TCP stream trong hai capture tương ứng một flow; mọi frame được tính đúng một lần. Capture log báo số gói, không cung cấp số drop nên không khẳng định không mất gói ở driver. HTTP delivery và số liệu PCAP ở trên là những gì đã kiểm tra được.

## 4. Độ trễ đo thật

Đo từ gói đầu tiên của đợt quét đến alert đầu tiên được ghi ở gateway, gồm thời gian chờ probe tiếp theo, đóng flow và inference:

| Loại quét | Test 1 | Test 2 | Probe phát hiện đầu |
|---|---:|---:|---:|
| Cổng đang mở | 0,940 s | 0,989 s | 2 |
| Quét nhanh | 2,592 s | 2,612 s | 2 |
| Quét chậm | 6,076 s | 6,731 s | 2 |

Thời gian RF inference trung bình riêng: **25,56 ms/flow** ở test 1, **25,68 ms/flow** ở test 2. Đây không phải toàn bộ độ trễ phát hiện, cũng không phải latency batch offline IoTID20.

## 5. Cách chia dữ liệu và cố định thí nghiệm

- Train: `v2_train_02` (36 flow) + `v2_train_03` (48 flow), tổng 84. Hai capture độc lập; không chia ngẫu nhiên từng flow.
- Validation: `v2_validation_01`, 56 flow; 0/35 benign alert, 18/21 scan alert khi chấm v2. Capture validation được thu bằng gateway ghi score v1 và đủ feature v2; metric validation v2 nằm trong `training.json`.
- RF: 200 cây, max depth 5, min leaf 2, seed 42; threshold 0,70.
- Freeze: `2026-11-26T19:55:03.386564+00:00`, trước cả hai capture test.
- Test: 64 + 80 = 144 flow mới; đổi số lần gửi, nhịp và thứ tự kịch bản, offset cổng. [Kế hoạch](reports/esp32/v2_experiment_plan.json) ghi các tham số.
- Các pha cách nhau 11 giây để xóa ngữ cảnh 10 giây; đây là điều kiện kiểm soát thí nghiệm, không phải chứng minh hoạt động tốt với traffic hỗn hợp đồng thời.

Model: [ESP32 Lab RF v2](models/experiments/esp32_lab_rf_v2/README.md), [metadata train](models/experiments/esp32_lab_rf_v2/training.json).

SHA-256 RF v2: `e21b526fe13b40d8510705146a28d30c0b6da843d4e73bd2ebe18aa934121d64`.

SHA-256 baseline IoTID20 giữ nguyên: `e7f31493831db123e8ae9e4c1f09b6ebc687c1bad5e81d7d5e01e47e7144d269`.

## 6. Kiểm chứng và artifact

[Test 1 verification](reports/esp32/v2_test_01/verification.json) và [test 2 verification](reports/esp32/v2_test_02/verification.json) đều PASS: hash PCAP/model; tất cả frame đúng một lần; tổng gói/payload/header hai chiều; ngữ cảnh nhân quả 3 và 10 giây tính lại từ PCAP; hash vector float32; probability/nhãn RF chạy lại; threshold và nguồn gốc từng alert. Hai capture train và validation cũng được kiểm chứng PASS.

Các thư mục capture chứa `traffic.pcapng`, `packets.tsv`, `features.csv`, `predictions.jsonl`, `alerts.jsonl`, `serial.json`, `requests.json`, `scenarios.json`, `capture.log`, `summary.json`, `verification.json`.

Kiểm tra code liên quan gateway/context/evaluation/reasoning: **33 passed, 1 skipped**. Skip là bài reasoning cần pandas. Lần thử toàn bộ pytest dừng ở collection của ba module baseline/neural do môi trường thiếu pandas; không tuyên bố toàn bộ suite repo đã pass. Cú pháp wrapper PowerShell đã kiểm tra PASS.

## 7. Chạy lại demo

Máy cần Python và [dependencies](scripts/demo/requirements-gateway.txt), Wireshark/Npcap, firmware v3 trên ESP32, profile Wi-Fi `IoT-IDS-ESP32` (mật khẩu lab `iotdemo32`). Đóng Serial Monitor để COM3 rảnh. Python cần được phép nhận TCP 18080 và 18101–18104 từ ESP32 trong mạng lab.

```powershell
python -m pip install -r scripts/demo/requirements-gateway.txt
powershell -ExecutionPolicy Bypass -File scripts/demo/run_gateway.ps1 -Count 8
```

Wrapper tự tìm IP/interface Wi-Fi, mặc định chọn RF v2 và tám kịch bản; tạo thư mục capture mới. Dùng `-Flash` nếu cần build/nạp firmware, `-Port` nếu cổng serial khác. `-Model LabV1` chọn model lab cũ; `-Model Baseline` cần có artifact IoTID20 riêng trên máy.

```powershell
python scripts/demo/verify_gateway_run.py reports/esp32/v2_test_01
python scripts/demo/verify_gateway_run.py reports/esp32/v2_test_02
python -m pytest tests/test_gateway_features.py tests/test_lab_context.py tests/test_lab_context_v2.py tests/test_lab_rf.py tests/test_reasoning.py -q -p no:cacheprovider
```

Xem [hướng dẫn firmware/gateway](firmware/esp32_gateway/README.md), [hợp đồng flow v1](scripts/demo/flow_features.md) và [ngữ cảnh/lifecycle v2](scripts/demo/flow_features_v2.md). Chế độ `--pcap` chỉ trích lại capture cũ, không được coi là lượt live mới.

## 8. Kết luận và giới hạn

**Traffic ESP32 thật đã đi xuyên suốt pipeline và chất lượng alert đã cải thiện rõ trong tám kịch bản lab này.** HTTP đa cổng không còn bị báo nhầm; quét chậm và quét cổng mở được phát hiện ổn định ở hai lượt test mới.

Phạm vi vẫn chỉ một ESP32 và một PC, ít session, nhãn dựa vào kịch bản do ta điều khiển. Chưa đánh giá thiết bị khác, traffic đồng thời, quét chậm hơn phạm vi đã thử hoặc các đợt health-check hợp lệ trên nhiều cổng có hành vi giống scan. Burst không chứng minh gây DoS. Chưa chứng minh phát hiện Mirai, MITM hay malware thực tế; chưa gọi LLM thật hoặc chặn/firewall tự động trong các lượt live này. Extractor lab chưa được xác nhận tương đương extractor gốc IoTID20.
