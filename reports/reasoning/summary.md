# Kết quả reasoning layer trên toàn bộ test split

Hai lần chạy dùng cùng **46.194 flow IoTID20** và RandomForest làm IDS tầng 1. LLM chỉ được gọi khi anomaly score đạt ngưỡng `tau_alert = 0.70`. Số liệu dưới đây tổng hợp từ [`batch_full_deepinfra/results.json`](batch_full_deepinfra/results.json) và [`batch_full_minimax/results.json`](batch_full_minimax/results.json); CSV chi tiết nằm trong cùng thư mục tương ứng.

| Chỉ số | DeepSeek-V4.1-Flash-1017 (DeepInfra) | MiniMax-M3.1-Flash (gateway) |
|---|---:|---:|
| Flow test | 46.194 | 46.194 |
| RF dự đoán đúng | 45.525 (98,55%) | 45.525 (98,55%) |
| Alert gọi LLM | 42.357 (91,69% số flow) | 42.357 (91,69% số flow) |
| Lời gọi LLM không lỗi | 42.357 | 42.357 |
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

Kết quả so sánh trên vài flow trước đây nằm ở [`demo/`](../../demo/). Mẫu cân bằng 1.000 flow nằm ở [`batch_deepinfra/`](batch_deepinfra/).
