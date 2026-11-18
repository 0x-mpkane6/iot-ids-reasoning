# Kết quả reasoning layer trên toàn bộ test split

Hai lần chạy dùng cùng **46.194 flow IoTID20** và RandomForest làm IDS tầng 1. LLM chỉ được gọi khi anomaly score đạt ngưỡng `tau_alert = 0.70`. Số liệu dưới đây tổng hợp từ [`batch_full_deepinfra/results.json`](batch_full_deepinfra/results.json) và [`batch_full_minimax/results.json`](batch_full_minimax/results.json); CSV chi tiết nằm trong cùng thư mục tương ứng.

| Chỉ số | DeepSeek-V4.1-Flash-1017 (DeepInfra) | MiniMax-M3.1-Flash (API endpoint riêng) |
|---|---:|---:|
| Flow test | 46.194 | 46.194 |
| RF dự đoán đúng | 45.525 (98,55%) | 45.525 (98,55%) |
| Alert gọi LLM | 42.357 (91,69% số flow) | 42.357 (91,69% số flow) |
| Bản ghi không ghi exception | 42.357 | 42.357 |
| Phản hồi được chấp nhận | 36.720 (86,69% số alert) | 42.284 (99,83% số alert) |
| Độ trễ trung bình trên alert | 2,13 giây | 7,53 giây |
| Độ trễ trung vị trên alert | 1,94 giây | 4,86 giây |
| Alert đạt giới hạn 1,5 giây | 2.422 (5,72%) | 1 (0,002%) |

## Theo lớp

| Lớp thật | Số flow | RF đúng | Alert | DeepInfra chấp nhận | MiniMax chấp nhận |
|---|---:|---:|---:|---:|---:|
| Normal | 3.860 | 3.802 | 40 | 40 | 40 |
| DoS | 5.939 | 5.934 | 5.939 | 1.034 | 5.887 |
| Mirai | 28.135 | 27.984 | 28.129 | 27.489 | 28.113 |
| Scan | 5.674 | 5.393 | 5.670 | 5.658 | 5.666 |
| MITM ARP Spoofing | 2.586 | 2.412 | 2.579 | 2.499 | 2.578 |

`accepted` nghĩa là confidence do LLM trả về đạt `gamma_min = 0.60`; chỉ số này **không phải độ chính xác nhãn LLM**. Độ trễ là thời gian toàn pipeline trên flow đã kích hoạt LLM. Cả hai lần chạy đều vượt mục tiêu 1,5 giây ở phần lớn alert, nên chưa chứng minh được khả năng đáp ứng giới hạn thời gian của ThinkFast trên gateway thực tế. Hai lần chạy dùng endpoint khác nhau; không nên quy toàn bộ chênh lệch độ trễ cho riêng model.

Kiểm tra đối chiếu không cần chạy lại: 46.194 bản ghi của mỗi full run khớp `row_id`, nhãn thật, nhãn RF và anomaly score trong `evaluation/RandomForest/test/predictions.csv`; checksum model RF và test CSV khớp metadata train/evaluate. Cột `error` trống nghĩa là script không ghi exception; JSON lỗi định dạng vẫn có thể được parser chuyển thành phản hồi confidence 0, vì raw response không được lưu trong các file kết quả này.

## Phân tích chi tiết

- **Đầu vào và cổng gọi LLM:** Mirai chiếm 28.135/46.194 flow (60,91%); Normal chỉ có 3.860 flow (8,36%). Với `tau_alert = 0.70`, RF gửi 42.357 flow tới LLM: 42.317 flow tấn công và 40 flow Normal. Có 17 flow tấn công không vượt ngưỡng; trong đó 9 flow bị RF dự đoán là Normal. LLM không có cơ hội sửa những flow không được gửi đến nó. Tỷ lệ gọi LLM 91,69% phản ánh test split nhiều tấn công, không phải tải API kỳ vọng trên mạng IoT thực.
- **Điểm confidence tạo ra chênh lệch lớn:** DeepInfra loại 5.637 phản hồi, trong đó 5.635 có confidence đúng `0.55`; 4.905 trường hợp thuộc DoS. Vì vậy DoS chỉ được chấp nhận 1.034/5.939 (17,41%). Ví dụ một phản hồi DoS có nhãn `DoS` và severity `Warning` vẫn bị loại vì confidence 0,55. MiniMax chấp nhận DoS 5.887/5.939 (99,12%). Đây là khác biệt ở tín hiệu confidence và quy tắc ngưỡng, chưa phải bằng chứng MiniMax phân loại DoS chính xác hơn.
- **Nhãn và severity cần đánh giá riêng:** Trong 42.284 phản hồi MiniMax được chấp nhận, 553 mang severity `Normal`, dù chúng xuất phát từ alert. Có cả nhãn như “No active DoS detected”. Pipeline hiện chấp nhận theo confidence, không kiểm tra nhãn/severity có mâu thuẫn với cảnh báo hay không. Cần gán nhãn thủ công một mẫu phản hồi theo cùng rubric trước khi kết luận về chất lượng reasoning hoặc độ chính xác sau LLM.
- **Độ trễ:** Trung vị DeepInfra là 1,94 giây; MiniMax là 4,86 giây. Mốc 90% lần lượt là 2,50 và 12,19 giây. Chỉ 2.422/42.357 alert của DeepInfra và 1/42.357 alert của MiniMax đạt 1,5 giây. Hai endpoint, đường truyền và điều kiện tải khác nhau, nên đây là so sánh cấu hình triển khai đã chạy, không phải phép đo tốc độ thuần của từng model. Tất cả số liệu này đến từ chạy trên dữ liệu test, chưa phải phép đo trên phần cứng IoT thật.
- **Giới hạn suy luận:** RF sai 669 flow; 640 lỗi của RF vẫn kích hoạt LLM. Có 625 phản hồi DeepInfra và 640 phản hồi MiniMax trên nhóm này vượt ngưỡng confidence, nhưng `accepted` không cho biết chúng đã sửa đúng lỗi RF. Báo cáo không nên suy ra mức cải thiện F1 hoặc accuracy từ số `accepted`.

