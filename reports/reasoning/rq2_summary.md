# RQ2 — Kết quả tầng phân tích cảnh báo bằng LLM

**Câu hỏi nghiên cứu:** Với cùng các cảnh báo do mô hình IDS được chọn tạo ra, hai cấu hình LLM cho kết quả như thế nào về tỷ lệ phản hồi được chấp nhận và độ trễ xử lý?

## Phạm vi và dữ liệu đối chiếu

Hai full run sử dụng cùng **46.194 flow test IoTID20**, cùng mô hình Random Forest và cùng ngưỡng tạo cảnh báo `tau_alert = 0.70`. Mỗi run có đúng **42.357 cảnh báo** (91,69% số flow) được gửi đến LLM. Đã kiểm tra 46.194 `row_id` duy nhất của mỗi run và xác nhận nhãn thật, dự đoán RF, điểm bất thường và quyết định tạo cảnh báo khớp giữa hai run. Các nguồn gốc là [DeepSeek qua DeepInfra](batch_full_deepinfra/results.csv) và [MiniMax qua gateway riêng](batch_full_minimax/results.csv); tệp tổng hợp để lập bảng là [`rq2_overall.csv`](rq2_overall.csv) và [`rq2_by_class.csv`](rq2_by_class.csv).

`accepted` là phản hồi có **confidence do LLM tự trả về ≥ `gamma_min = 0.60`**. Ngưỡng này được kiểm tra *sau* lời gọi API, không phải tiêu chí xác định nhãn đúng, chất lượng lập luận hay mức cải thiện accuracy/F1 của pipeline.

## Kết quả tổng hợp

| Chỉ số | DeepSeek-V4.1-Flash-1017 (DeepInfra) | MiniMax-M3.1-Flash (gateway) |
|---|---:|---:|
| Flow test | 46.194 | 46.194 |
| RF dự đoán đúng | 45.525 (98,55%) | 45.525 (98,55%) |
| Alert gọi LLM | 42.357 (91,69% số flow) | 42.357 (91,69% số flow) |
| Bản ghi không ghi exception | 42.357 | 42.357 |
| Phản hồi được chấp nhận | 36.720 (86,69% số alert) | 42.284 (99,83% số alert) |
| Phản hồi dưới ngưỡng | 5.637 | 73 |
| Độ trễ trung bình trên alert | 2,13 s | 7,53 s |
| Độ trễ trung vị trên alert | 1,94 s | 4,86 s |
| Phân vị 90 của độ trễ | 2,50 s | 12,19 s |
| Đạt mốc 1,5 s | 2.422 (5,72% số alert) | 1 (0,002% số alert) |

**Cách đo độ trễ:** `latency_s` là thời gian toàn pipeline trên flow đã gọi LLM, ghi trong CSV sau khi làm tròn đến 0,01 s. Số alert đạt 1,5 s lấy từ cột `constraint_t_ok`, được tính trên thời gian *trước khi làm tròn*. Nếu đếm lại bằng `latency_s <= 1.5`, DeepSeek sẽ ra sai 2.552 thay vì 2.422 vì có 130 bản ghi được làm tròn thành 1,50 s nhưng thực tế vượt ngưỡng.

## Khác biệt theo lớp thật

| Lớp thật | Flow | Alert | DeepSeek được chấp nhận | MiniMax được chấp nhận | Độ trễ TB DeepSeek / MiniMax |
|---|---:|---:|---:|---:|---:|
| Normal | 3.860 | 40 | 40/40 (100%) | 40/40 (100%) | 2,21 / 8,16 s |
| DoS | 5.939 | 5.939 | 1.034/5.939 (17,41%) | 5.887/5.939 (99,12%) | 1,96 / 6,83 s |
| Mirai | 28.135 | 28.129 | 27.489/28.129 (97,72%) | 28.113/28.129 (99,94%) | 2,25 / 7,86 s |
| Scan | 5.674 | 5.670 | 5.658/5.670 (99,79%) | 5.666/5.670 (99,93%) | 1,87 / 6,29 s |
| MITM ARP Spoofing | 2.586 | 2.579 | 2.499/2.579 (96,90%) | 2.578/2.579 (99,96%) | 1,81 / 8,20 s |

DeepSeek có độ trễ thấp hơn trong hai *cấu hình dịch vụ đã chạy*, nhưng tỷ lệ chấp nhận thấp hơn rõ nhất ở DoS. Trong 5.637 phản hồi DeepSeek bị loại, **5.635 có confidence đúng 0,55**; riêng DoS chiếm **4.905** phản hồi bị loại. Vì vậy chênh lệch tỷ lệ chấp nhận phản ánh mạnh cách LLM trả confidence kết hợp với ngưỡng 0,60; **không chứng minh MiniMax phân loại DoS chính xác hơn**. Hai endpoint, đường truyền và điều kiện tải khác nhau nên chênh lệch độ trễ không thể quy riêng cho bản thân mô hình.

Trong 42.284 phản hồi MiniMax được chấp nhận, **553 phản hồi có severity `Normal`** (548 DoS, 5 Mirai theo nhãn thật), dù đầu vào đều là alert. Điều này cho thấy quy tắc `accepted` chỉ lọc theo confidence, chưa kiểm tra sự nhất quán giữa nhãn, severity và cảnh báo. Cột `error` trống nghĩa là script không ghi exception; parser vẫn có thể chuyển phản hồi JSON lỗi định dạng thành confidence 0, còn nội dung raw của LLM không được lưu trong artifact này.

## Kết luận có thể dùng cho RQ2

Với cùng 42.357 cảnh báo, MiniMax có tỷ lệ phản hồi vượt ngưỡng confidence cao hơn (99,83% so với 86,69%), trong khi DeepSeek có độ trễ trung vị thấp hơn (1,94 s so với 4,86 s). Cả hai cấu hình đều vượt mục tiêu 1,5 s ở phần lớn alert; số liệu này được đo trên batch ngoại tuyến, chưa chứng minh hiệu năng thời gian thực của gateway IoT. Trên toàn bộ test, RF sai 669 flow; 640 lỗi nằm trong các alert được gửi LLM. Có 625 phản hồi DeepSeek và 640 phản hồi MiniMax trên nhóm lỗi RF được chấp nhận, nhưng **chưa biết LLM có sửa đúng lỗi RF hay không**.

Để viết mục kết quả RQ2 trong báo cáo, nên dùng: **(1)** bảng tổng hợp ở trên, **(2)** một biểu đồ phân bố độ trễ hoặc tỷ lệ đạt 1,5 s, **(3)** bảng theo lớp để giải thích DoS. Giữ nhận xét về chất lượng reasoning ở mức giới hạn quan sát được; muốn đánh giá nhãn sửa đúng hoặc mức hữu ích của khuyến nghị cần rubric và gán nhãn thủ công trên mẫu phản hồi. Artifact hiện tại không lưu raw response và không có token/billing nên cũng chưa đo được chi phí API thực trả.
