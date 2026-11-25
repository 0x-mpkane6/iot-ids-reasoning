# Firmware demo ESP32

`esp32_demo.ino` là mã nguồn đã build và nạp thành công ngày 2026-11-21.
Kiểm tra lại vị trí lưu ngày 2026-11-25; không nạp lại thiết bị trong lần này.

## Cấu hình đã dùng

- Chip xác nhận: ESP32-D0WD-V3 revision 3.1.
- Board trong Arduino IDE: **DOIT ESP32 DEVKIT V1**.
- ESP32 Arduino core: **3.3.5**.
- Cổng nạp ở lần kiểm tra trước: **COM3**, CP210x USB–UART. Cổng có thể thay đổi khi cắm lại.
- Serial Monitor: **115200 baud**.
- Chỉ dùng thư viện WiFi và WebServer đi kèm ESP32 core.

## Nạp bằng Arduino IDE

1. Mở `esp32_demo.ino` trong thư mục này.
2. Chọn board DOIT ESP32 DEVKIT V1 và cổng COM của ESP32.
3. Đóng Serial Monitor hoặc chương trình khác đang giữ cổng COM.
4. Nhấn Verify rồi Upload. Mở Serial Monitor ở 115200 baud để kiểm tra dòng READY và JSON telemetry.

## Build và nạp bằng CLI trên PC hiện tại

Chạy PowerShell từ `E:\Downloads\iot\iot-ids-reasoning`:

```powershell
$arduinoCli = 'C:\Users\ADMIN\AppData\Local\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe'
& $arduinoCli compile --fqbn esp32:esp32:esp32doit-devkit-v1 firmware\esp32_demo
& $arduinoCli upload --port COM3 --fqbn esp32:esp32:esp32doit-devkit-v1 firmware\esp32_demo
```

## Sử dụng

- Kết nối Wi-Fi **IoT-IDS-ESP32**, mật khẩu **iotdemo32**.
- Mở **http://192.168.4.1/** để xem trang trạng thái.
- **http://192.168.4.1/telemetry** trả JSON gồm uptime_ms, free_heap, http_requests và clients.
- Trang web cập nhật mỗi 2 giây. Mạng AP này phục vụ demo cục bộ, không cung cấp Internet.

Firmware tạo dịch vụ IoT và traffic HTTP thật. ML/LLM chạy riêng trên PC; firmware không chứa mô hình IDS, cảm biến ngoài hoặc cơ chế chặn tấn công.

Kết quả đã xác minh ngày 2026-11-21: upload có hash verified, HTTP 200 và telemetry thật. Build khi đó dùng 931355 byte flash và 45640 byte RAM tĩnh.
