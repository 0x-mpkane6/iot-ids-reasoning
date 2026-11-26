# Offline audit: ngưỡng gọi LLM trên RF

Tái tạo: `python scripts/reasoning/audit_routing.py`. Không gọi API, không train lại RF.
Nguồn: `evaluation/RandomForest/{validation,test}/predictions.csv` và hai
`reports/reasoning/batch_full_*/results.csv`. Join bằng `row_id`; script kiểm tra
đủ bản ghi, nhãn RF, anomaly score và trạng thái alert khớp nhau.

## 1. Cổng hiện tại: anomaly score ≥ 0,70

- Validation: 46,195 flow; 719 lỗi RF tổng cộng; 42,344 alert.
- Test: 46,194 flow; 669 lỗi RF tổng cộng; 42,357 alert (91.69%).
- Trên test có 640 lỗi RF trong alert, 40 flow Normal bị alert và 17 flow tấn công không được gửi LLM.
- Có 37,367/42,357 alert test (88.22%) với max xác suất RF bằng đúng 1,0; ngưỡng đơn thuần không thể chia nhỏ nhóm này.

| tau_alert | Alert validation | Lỗi RF trong alert (val) | Alert test | Normal bị alert (test) | Tấn công không alert (test) |
|---:|---:|---:|---:|---:|---:|
| 0.50 | 42,369 | 707 | 42,386 | 60 | 8 |
| 0.70 | 42,344 | 691 | 42,357 | 40 | 17 |
| 0.80 | 42,289 | 672 | 42,318 | 34 | 50 |
| 0.90 | 42,158 | 610 | 42,177 | 27 | 184 |
| 0.95 | 41,940 | 561 | 41,958 | 17 | 393 |
| 0.99 | 41,178 | 411 | 41,137 | 6 | 1,203 |
| 1.00 | 40,461 | 278 | 40,394 | 4 | 1,944 |

`tau_alert` quyết định một flow có thành alert không. Giảm nó dưới 0,70 cần
gọi LLM mới cho các flow được thêm vào; hai full run không có phản hồi cho chúng.
Vì vậy phần mở rộng bên dưới giữ tau = 0,70.

## 2. Cổng mới: chỉ gọi LLM khi max P_RF(lớp) < θ

Heatmap trên validation: `python scripts/reasoning/plot_routing_heatmap.py`
sinh [`rq4-validation-threshold-heatmap.png`](../../../figures/rq4-validation-threshold-heatmap.png) và bảng ô
[`heatmap_validation_grid.csv`](heatmap_validation_grid.csv). Heatmap bên trái
là % lời gọi so với 42.344 alert cũ; bên phải là % của **toàn bộ 719 lỗi RF**
trên validation được chuyển tới LLM (không phải lỗi được LLM sửa).
**Mốc gốc không nằm trong heatmap:** chỉ tau=0,70, không có cổng θ: 42.344
lời gọi (100%) và 691/719 lỗi RF (96,11%) được gửi. Ngay cả θ=1,00
trong heatmap vẫn loại các flow RF có max probability đúng 1,00 vì
điều kiện là `max_probability < θ`.

θ được chọn **chỉ trên validation**: lấy ngưỡng lớn nhất vẫn không vượt
10% số alert cũ (tối đa 4,234 lời gọi). Ngưỡng cho **kịch bản ngân sách 10%** là **θ = 0.99**; đây là ngân sách minh họa, không có ngưỡng tối ưu nếu chưa xác định
mức chi phí và lỗi bị bỏ qua có thể chấp nhận.

| θ | Gọi val | % alert val | Lỗi RF được gửi val | Gọi test | % alert test | Lỗi RF được gửi test |
|---:|---:|---:|---:|---:|---:|
| 0.70 | 1,021 | 2.41% | 417/691 | 1,023 | 2.42% | 382/640 |
| 0.80 | 1,595 | 3.77% | 546/691 | 1,576 | 3.72% | 494/640 |
| 0.90 | 2,339 | 5.52% | 625/691 | 2,329 | 5.50% | 565/640 |
| 0.95 | 2,965 | 7.00% | 654/691 | 2,964 | 7.00% | 595/640 |
| 0.98 | 3,649 | 8.62% | 669/691 | 3,734 | 8.82% | 613/640 |
| 0.99 | 4,117 | 9.72% | 671/691 | 4,202 | 9.92% | 616/640 |

| Ngân sách trên validation | θ chọn từ validation | Gọi val | Giữ lỗi RF val | Gọi test | Giữ lỗi RF test |
|---:|---:|---:|---:|---:|---:|
| 5% | 0.873167 | 2,117 | 611/691 | 2,076 | 545/640 |
| 10% | 0.99 | 4,117 | 671/691 | 4,202 | 616/640 |
| 20% | 1 | 4,889 | 679/691 | 4,990 | 626/640 |

**θ đã chọn:** validation 4,117 lời gọi (9.72%), giữ 671/691 lỗi RF (97.11%); test 4,202 lời gọi (9.92%), giữ 616/640 lỗi (96.25%).
Nếu chọn ngẫu nhiên 4,202 alert từ 42,357 alert cũ, kỳ vọng chứa khoảng 63.5 lỗi RF. [Đối chứng ngẫu nhiên cùng ngân sách](routing_controls.md) đã chạy 2.000 lượt và liệt kê cả các lỗi RF bị bỏ qua.

| Lớp thật trên test | Alert cũ | Alert mới | % giữ lại | Lỗi RF trong alert cũ | Lỗi RF được gửi |
|---|---:|---:|---:|---:|---:|
| Normal | 40 | 37 | 92.50% | 40 | 37 |
| DoS | 5,939 | 13 | 0.22% | 5 | 5 |
| Mirai | 28,129 | 2,366 | 8.41% | 147 | 142 |
| Scan | 5,670 | 934 | 16.47% | 279 | 264 |
| MITM ARP Spoofing | 2,579 | 852 | 33.04% | 169 | 168 |

## 3. Đầu ra LLM đã lưu trên nhóm alert mới

| Endpoint | Accepted / gọi | Severity Normal dù thật là tấn công | Trung vị độ trễ | P90 độ trễ | ≤1,5 giây |
|---|---:|---:|---:|---:|---:|
| DeepInfra | 4,140/4,202 (98.52%) | 0 | 1.90s | 2.52s | 277/4,202 |
| MiniMax | 4,202/4,202 (100.00%) | 1 | 5.01s | 12.67s | 0/4,202 |

### Nhãn LLM trên các lỗi RF được gửi (khớp **nguyên văn** tên lớp)

| Endpoint | Lỗi RF gửi | LLM ghi đúng tên lớp thật | LLM lặp tên lớp RF | Nhãn khác / câu văn |
|---|---:|---:|---:|---:|
| DeepInfra | 616 | 0 | 241 | 375 |
| MiniMax | 616 | 0 | 257 | 359 |

Trên **toàn bộ 640 lỗi RF được alert cũ gửi**, số nhãn LLM khớp nguyên
văn tên lớp thật cũng là: DeepInfra 0/640, MiniMax 0/640. Đây không loại trừ các nhãn diễn đạt bằng câu văn có nghĩa tương đương.

`accepted` ở bảng trên bị ảnh hưởng bởi chọn mẫu: θ mới giữ lại phần lớn
flow RF thiếu tự tin; tỷ lệ accepted thay đổi không chứng minh LLM tốt hơn.

### Độ nhạy của gamma_min trên **toàn bộ alert cũ**

| gamma_min | DeepInfra accepted | DeepInfra DoS accepted | MiniMax accepted | MiniMax DoS accepted |
|---:|---:|---:|---:|---:|
| 0.50 | 42,355 | 5,939/5,939 | 42,335 | 5,926/5,939 |
| 0.55 | 42,355 | 5,939/5,939 | 42,333 | 5,924/5,939 |
| 0.60 | 36,720 | 1,034/5,939 | 42,284 | 5,887/5,939 |
| 0.70 | 36,689 | 1,033/5,939 | 41,844 | 5,601/5,939 |
| 0.80 | 18,644 | 868/5,939 | 37,864 | 4,312/5,939 |
| 0.90 | 8,636 | 806/5,939 | 24,734 | 2,332/5,939 |

## Diễn giải và giới hạn

- Đây là **replay phản thực**: các phản hồi LLM đã được tạo bởi full run cũ,
  nên không phát sinh API mới. Số lời gọi giảm là kết quả của quy tắc routing;
  chi phí tiền thực tế cần token usage/đơn giá từng endpoint, hiện không có.
- 'Lỗi RF được gửi' là cơ hội để LLM xem lại, **không phải lỗi được sửa**.
  `accepted` chỉ dựa trên confidence LLM ≥0,60, không phải độ chính xác.
  Bảng khớp nguyên văn chỉ là phép kiểm tra nhãn có cấu trúc; nhãn dạng
  câu văn và chất lượng giải thích cần được chấm thủ công theo rubric.
- Những alert bị bỏ qua sẽ không còn giải thích LLM; nếu vẫn cần hành động,
  phải dùng nhãn RF và context/mitigation cục bộ, và báo cáo rõ nguồn giải thích.
- Prompt hiện tại đưa vào LLM nhãn/context do RF dự đoán và telemetry
  CPU, memory, latency, energy, anomaly; không đưa 79 feature của flow
  hoặc xác suất top-2. Vì vậy không có cơ sở khẳng định LLM tự sửa nhãn RF.
- Ngưỡng 0,95 đã được xem trên test trong giai đoạn thăm dò trước audit này;
  dù θ trong báo cáo được chọn bằng validation, test **không còn là held-out
  hoàn toàn cho giả thuyết routing**. Đánh giá này là hồi cứu/thăm dò.
- Test split nhiều tấn công; % gọi API ở đây không phải tải kỳ vọng trên
  một mạng IoT thực. Thay đổi routing không làm lời gọi LLM còn lại nhanh hơn.
- RF probability chưa được calibration; θ là ngưỡng xếp hạng độ tự tin
  trong split này, không phải mức xác suất đúng đã được kiểm chứng.
- Không chọn gamma_min bằng cách tối đa hóa accepted: confidence do LLM tự
  báo và artifact chỉ lưu trường đã parse, không lưu raw reasoning đầy đủ.
