# ESP32 → gateway → RF → alert

Firmware này đã được nạp lên ESP32-D0WD-V3 tại COM3 ngày 2026-11-26. ESP32
chủ động tạo TCP traffic thật qua Wi-Fi. USB chỉ cấp nguồn, nạp firmware,
gửi lệnh và đọc nhật ký; không dùng serial telemetry làm feature mạng.

PC kết nối AP `IoT-IDS-ESP32` (mật khẩu demo `iotdemo32`). ESP32 là
`192.168.4.1`; PC nhận địa chỉ `192.168.4.x`. PC chạy HTTP collector tại cổng
18080 và 18101–18104, bắt gói hai chiều, trích 79 feature cùng 8 feature ngữ cảnh,
gọi RF qua `reasoning.detector.MLBasedIDS`, rồi ghi alert khi
`1-P(Normal) >= 0.70`. Wrapper hiện chọn **RF lab riêng (Normal/PortScan)**,
dùng RF lab v2 với 10 feature về TCP/ngữ cảnh 10 giây. Baseline IoTID20 79 feature vẫn được giữ nguyên
và có thể chọn bằng `-Model Baseline`.
Đây là gateway xử lý IDS kiêm endpoint nhận dữ liệu, chưa phải router chuyển
tiếp traffic tới Internet hay thiết bị thứ ba.

## Chạy lại

Máy hiện tại đã có firmware mới, Python 3.13, numpy, scikit-learn, joblib,
pyserial và Wireshark/Npcap. Đóng Serial Monitor trước khi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo/run_gateway.ps1
```

Lệnh tự kết nối profile Wi-Fi đã lưu, tìm IP/interface, chạy 12 lượt cho mỗi
kịch bản trong 8 kịch bản và tạo thư mục có timestamp trong `reports/esp32/`. Alert được in
và ghi JSONL ngay trong lúc capture. Chương trình chờ hết cửa sổ capture
khoảng 4 phút để đóng PCAP sạch. ESP32 ngừng tạo traffic sau số lượt đã định.

Muốn build và nạp lại trước khi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demo/run_gateway.ps1 -Flash -Port COM3 -Count 12
```

Chạy Python trực tiếp nếu đã nối Wi-Fi:

```powershell
python scripts/demo/gateway_ids.py --interface 3 --gateway-ip 192.168.4.2 --serial-port COM3 --count 12
```

Lệnh Python trên vẫn mặc định baseline để tương thích lượt cũ. Chọn RF lab:

```powershell
python scripts/demo/gateway_ids.py --interface 3 --model models/experiments/esp32_lab_rf_v2/RandomForest.joblib --scenarios normal multiservice healthcheck unavailable openscan slow_scan burst scan
```

So sánh baseline bằng wrapper: `scripts/demo/run_gateway.ps1 -Model Baseline`.
Chọn bản lab cũ bằng `-Model LabV1`. Hai model lab nhỏ được lưu trong repo;
baseline IoTID20 vẫn là artifact riêng cần có trên máy khi chọn Baseline.

Số interface có thể thay đổi; xem `tshark -D` hoặc dùng wrapper PowerShell.
Trên máy khác cần cho phép Python nhận TCP 18080 và 18101–18104 từ ESP32 trên card Wi-Fi lab;
không cần tắt firewall toàn máy. Lượt đã kiểm chứng không thay đổi firewall.

## Kịch bản và bằng chứng

- `normal`: POST telemetry khoảng mỗi giây, mỗi request một TCP connection.
- `burst`: cùng telemetry với khoảng nghỉ 50 ms, tối đa 100 request. Đây là
  tải thử có giới hạn, không phải bằng chứng đã gây DoS.
- `scan`: thử tối đa 20 cổng 18081–18100 trên **chính PC nhận dữ liệu**, tối đa
  100 lượt. Firmware chỉ nhận đích `192.168.4.2`–`192.168.4.254`.
- `unavailable`: thử lại **một cổng** không hoạt động, là đối chứng bình thường
  khó, giúp tránh việc mọi kết nối thất bại đều bị gọi là scan.
- `multiservice`: HTTP hợp lệ qua bốn cổng 18101–18104, gán Normal.
- `healthcheck`: kết nối rồi đóng một cổng đang mở, gán Normal.
- `openscan`: kết nối rồi đóng nhiều cổng đang mở, gán PortScan.
- `slow_scan`: thăm dò các cổng 18081–18100 với khoảng nghỉ trên 3 giây,
  gán PortScan; cửa sổ ngữ cảnh v2 là 10 giây.

Firmware v3 không đưa tên scenario vào HTTP payload. Có thể thay nhịp phát
bằng `--normal-gap-ms`, `--burst-gap-ms`, `--probe-gap-ms`, `--slow-gap-ms` (20–10000 ms), và
đổi thứ tự cổng bằng `--scan-offset` (0–19). Các tham số này chỉ điều khiển
kịch bản; chúng không được đưa vào classifier.

Mỗi run lưu `traffic.pcapng`, `packets.tsv`, `features.csv`,
`predictions.jsonl`, `alerts.jsonl`, `requests.json`, `serial.json`,
`scenarios.json`, `capture.log` và `summary.json`. Dòng dự đoán có danh sách
frame, endpoint, scenario, probability từng lớp, threshold, thời gian inference
và hash vector float32. Scenario chỉ là metadata, không đi vào RF.

Kiểm tra độc lập sau khi chạy (thay đường dẫn run):

```powershell
python scripts/demo/verify_gateway_run.py reports/esp32/v2_test_01
python scripts/demo/verify_gateway_run.py reports/esp32/v2_test_02
python -m pytest tests/test_gateway_features.py tests/test_lab_context.py tests/test_lab_context_v2.py tests/test_lab_rf.py tests/test_reasoning.py -q -p no:cacheprovider
```

Có thể dùng `gateway_ids.py --pcap <file>` để trích lại một PCAP đã có. Chế độ
này được ghi rõ `pcap_reextraction`, không nhận là một lượt ESP32 live.

## Giới hạn cần trình bày đúng

Đường ESP32 → RF → alert đã hoạt động thật. **Khả năng phân biệt normal/attack
của baseline IoTID20 trên lab chưa đạt**: baseline báo DoS cả với HTTP bình thường. Không
đổi nhãn, sửa thời gian đo hay ép probability để làm demo trông đúng.

Extractor `lab-tcp-v1` tính đủ 79 feature theo hợp đồng công khai tại
[flow_features.md](../../scripts/demo/flow_features.md), nhưng chưa chứng minh
tương đương extractor gốc IoTID20. Đủ tên/cột không đảm bảo model tương thích.
Không dùng lại candidate CICFlowMeter Python 0.5.0 đã bị audit từ chối.

RF/threshold baseline giữ nguyên. RF lab v2 là artifact riêng, train trên hai
capture mới; validation và test tách theo capture, không chia ngẫu nhiên từng
flow. Nó chỉ phân biệt **Normal/PortScan**, không kế thừa tuyên bố accuracy 5
lớp IoTID20. Burst có giới hạn và retry một dịch vụ được gán Normal. Các lần
probe đầu chưa đủ bằng chứng có thể không phát alert và vẫn được tính là miss.

Train lại vào một thư mục **mới** (không ghi đè artifact đang đánh giá):

```powershell
python scripts/demo/lab_rf_v2.py train --train reports/esp32/v2_train_02 reports/esp32/v2_train_03 --validation reports/esp32/v2_validation_01 --out models/experiments/esp32_lab_rf_v2_reproduced
```

Gateway kiểm tra hash extractor của RF lab trước inference. Không gọi LLM,
không chặn IP, không giả lập Mirai/ARP spoofing. V2 thêm HTTP đa dịch vụ,
health-check một cổng, quét cổng mở và quét chậm. Mỗi pha cách nhau 11 giây;
chưa đánh giá traffic đồng thời hoặc thiết bị khác. Xem
[kết quả cuối trên ESP32 thật](../../ESP32_RESULTS.md) và
[hợp đồng v2](../../scripts/demo/flow_features_v2.md).
