# Cấu hình thí nghiệm

`rf_validation_candidate.json` là RF candidate đạt macro-F1 validation cao nhất
trong audit hiện tại (98,44% accuracy, 97,40% macro-F1). Dùng đủ 79 feature,
class_weight=null, max_depth=null, min_samples_leaf=2, max_features=null và
100 cây. Xem `reports/configuration_audit.md` để biết các ablation và giới hạn.

Đây là cấu hình lựa chọn theo validation của đồ án, đã được đưa vào
`configs/rf.json` trong lần huấn luyện lại. Bản RF cũ ở
`models/RandomForest/previous_v1/`; kết quả mới xem báo cáo retraining audit.
Không coi số validation này là tái lập kết quả ThinkFast.


## Các ứng viên neural trong lần train lại

- `*_flatten.json`: signed_log1p + StandardScaler, đọc toàn bộ vị trí LSTM; lượt thăm dò dừng trước khi lưu checkpoint, chỉ dùng validation.
- `*_flatten_standard.json`: StandardScaler trực tiếp, đọc toàn bộ vị trí LSTM, tối đa 20 epoch; ứng viên cuối dùng cho LSTM/CNN-LSTM.
- Các lượt đọc hidden cuối được giữ trong `models/<Model>/experiments/candidate_last/`; lượt log-transform đọc mọi vị trí nằm trong `experiments/candidate_flatten/`.

Các lượt bị dừng không có checkpoint để suy luận. Không báo chúng như kết quả test. Toàn bộ lựa chọn dựa trên validation, không dùng test để chọn cấu hình; test của dự án đã được xem ở các vòng phát triển trước nên không gọi là holdout nguyên vẹn.
