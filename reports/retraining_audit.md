# Audit sau huấn luyện lại RF, CNN, LSTM, CNN-LSTM

Audit dữ liệu và artifact: **đạt**. Cả sáu model đã khóa checksum. DT/KNN giữ nguyên; bốn model còn lại được train lại trên đúng cùng 79 feature và split trước.

| Model | Test accuracy cũ | Test accuracy hiện tại | Test macro-F1 |
|---|---:|---:|---:|
| RandomForest | 88.58% | 98.55% | 97.57% |
| DecisionTree | giữ nguyên | 97.35% | 95.53% |
| KNN | giữ nguyên | 93.35% | 89.39% |
| CNN | 84.59% | 91.59% | 85.81% |
| LSTM | 73.31% | 90.75% | 82.89% |
| CNN_LSTM | 81.19% | 91.03% | 82.89% |

## Kết luận chất lượng

Chốt các model làm baseline hiện tại của đồ án, không khẳng định đã tối ưu. Neural models còn yếu ở MITM ARP Spoofing: F1 test khoảng 0,41–0,55; chênh lệch macro-F1 train/validation khoảng 8–11 điểm phần trăm. RF có F1 MITM khoảng 0,93 và chênh lệch macro-F1 khoảng 2,36 điểm. Không dùng accuracy tổng để kết luận mọi lớp đều tốt.

## Các kiểm tra đã thực hiện

- Checksum dữ liệu/split giữ nguyên; không trùng row_id hoặc nhóm 79 feature float32 gốc giữa các split. Kiểm tra nhóm này thực hiện trước preprocessing của từng model, không chứng minh độc lập thiết bị/session.
- Config khớp metadata; checksum model khớp training.json và evaluation; class order/feature order được kiểm tra.
- Tính lại accuracy, macro-F1 và confusion matrix từ predictions.csv; đối chiếu nhãn/mẫu/split và suy luận lại 128 mẫu mỗi split sau nạp model.
- Tính metrics train cho RF, DT và ba mạng neural; KNN không truy vấn lại toàn bộ train.
- Bốn model mới đều tăng macro-F1 validation; checkpoint neural nạp lại đạt đúng điểm đã chọn.
- Archive bốn model cũ khớp checksum gốc; kết quả trước/sau dùng cùng checksum dữ liệu. DT/KNN và mục manifest tương ứng được giữ nguyên.
- Bốn unit tests chạy qua, gồm các trường hợp checkpoint/scaler/readout cũ và mới.

## Vị trí kết quả

- Model chính: `models/<Model>/`; bản cũ: `models/<Model>/previous_v1/`.
- Các lượt thăm dò: `models/LSTM/experiments/`, `models/CNN_LSTM/experiments/`. Lượt bị dừng không có checkpoint và không được đánh giá test.
- Evaluation mới: `evaluation/<Model>/{validation,test}/`; bảng tổng hợp: `evaluation/baselines_summary.csv`.
- Báo cáo đầy đủ: `retraining_audit.json`; bảng trước/sau: `retraining_comparison.csv`.
- Manifest: `configs/baselines.lock.json`; figures gồm 6 PNG riêng và 1 PNG tổng hợp, không có PDF.

## Giới hạn

Các cấu hình là lựa chọn triển khai riêng, chưa tái lập chính xác ThinkFast. Trục LSTM vẫn là vị trí feature trong một flow. Chỉ một seed/split, ngân sách tuning giữa các model khác nhau; thời gian train bị ảnh hưởng do chạy song song. Test đã được xem trong các vòng phát triển trước, không gọi là holdout nguyên vẹn. Nhiều tham số neural đổi cùng lúc nên không quy mức tăng cho riêng một thay đổi. Chưa đo hệ thống IDS + LLM realtime/edge.
