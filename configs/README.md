# Cấu hình thí nghiệm và nguồn gốc lựa chọn

**Trạng thái hiện tại: baseline do đồ án triển khai, dùng cùng sáu họ model mà
ThinkFast đánh giá. Chưa tái lập chính xác kiến trúc/hyperparameter hay kết quả
của paper, và chưa hoàn thành toàn bộ hệ thống IDS + LLM tại edge.**

Cấu hình hiện tại được điều chỉnh bằng validation và audit của đồ án, không
phải cấu hình được tác giả công bố. RF sử dụng candidate tốt nhất trong audit
trước; CNN giữ nguyên kiến trúc; LSTM/CNN-LSTM đổi lớp đọc đầu ra từ hidden cuối
sang flatten mọi vị trí feature. Preprocessing và ngân sách train được ghi bên dưới.
Cấu hình/model/kết quả cũ của bốn model nằm tại
`models/<Model>/previous_v1/`. DT/KNN không được huấn luyện lại.

Manifest `baselines.lock.json` khóa cả sáu baseline sau audit. Thử nghiệm mới
cần dùng `--output-dir` khác; `--overwrite-frozen` cho phép thay bản đã chốt
nhưng phải cập nhật manifest sau khi kiểm tra.

## Nguồn paper và giới hạn đối chiếu

- [Bản xuất bản trên IEEE, DOI 10.1109/JIOT.2026.3656738](https://ieeexplore.ieee.org/document/11359684/).
- [arXiv v1, ngày 23/11/2025](https://arxiv.org/html/2511.18230v1): nguồn online
  dùng để kiểm tra danh sách model, Table I và thiết kế phương pháp.

**Không trộn thông tin giữa các phiên bản.** Mục V-B của arXiv v1 ghi CICIDS2017;
bản PDF IEEE được đọc ở giai đoạn đầu cuộc trao đổi ghi IoTID20. PDF đó hiện
không có trong repo nên không được kiểm tra lại trong lần viết tài liệu này.
Khi nộp báo cáo cần chốt bản PDF/DOI dùng làm chuẩn, lưu số trang/bảng tương ứng.
Không suy ra rằng toàn bộ phiên bản có cùng dataset hoặc cấu hình.

Table I trong **arXiv v1** cho các thông số sau; cột repo lấy từ
`models/<Model>/training.json` của lần train 79 feature, 5 lớp đã lưu:

| Mạng | Số lớp mạng ghi trong Table I | Số tham số Table I | Số tham số repo |
|---|---:|---:|---:|
| CNN | 8 | 3.497 | 81.893 |
| LSTM | 10 | 56.386 | 85.573 |
| CNN-LSTM | 11 | 12.795 | 50.213 |

Bảng đó gắn với CICIDS2017 và 15 category, nên không phải cấu hình trực tiếp cho
IoTID20 5 lớp. Dù số đầu vào/đầu ra có thể làm thay đổi số tham số, repo cũng
không dựng lại đầy đủ sơ đồ layer của bảng. Không gọi các kiến trúc hiện tại là
kiến trúc gốc chỉ vì tên model giống nhau. `num_layers=1` trong JSON LSTM là số
lớp hồi tiếp, không phải tổng số mọi layer/activation trong mạng.

## Mỗi file được dùng ở đâu?

| File | Script sử dụng | Nguồn lựa chọn |
|---|---|---|
| `iotid20.json` | `scripts/prepare_iotid20.py`, các script train | Quy trình dữ liệu của đồ án, split do người thực hiện chọn |
| `rf.json` | `scripts/RandomForest/train.py` | Candidate thắng trên validation trong audit |
| `dt.json` | `scripts/DecisionTree/train.py` | Baseline DT được chọn khi viết repo |
| `knn.json` | `scripts/KNN/train.py` | Baseline KNN được chọn khi viết repo |
| `cnn.json` | `scripts/CNN/train.py` | Kiến trúc và ngân sách train do repo định nghĩa |
| `lstm.json` | `scripts/LSTM/train.py` | Kiến trúc và biểu diễn đầu vào do repo định nghĩa |
| `cnn_lstm.json` | `scripts/CNN_LSTM/train.py` | Kiến trúc và biểu diễn đầu vào do repo định nghĩa |
| `baselines.lock.json` | Guard trong train/evaluate và batch | Manifest khóa sáu model đã chốt, không truyền làm hyperparameter |

Giá trị mặc định không ghi trong JSON đến từ phiên bản sklearn/PyTorch được
khóa trong `requirements.txt` và code `scripts/ids_models/`. Chẳng hạn RF dùng
bootstrap và Gini; KNN dùng Minkowski p=2 (Euclidean). JSON không chứa toàn bộ
quy trình thí nghiệm: cần đọc code preprocessing, model và evaluate cùng tài liệu.

## `iotid20.json`: dữ liệu, target và split

- `features`: toàn bộ 79 feature lưu lượng theo thứ tự cột gốc sau loại định danh
  và nhãn; không dùng ranking UMF. Giữ port, protocol, duration/IAT/idle và cả
  các cột hằng; danh sách cột hằng có trong báo cáo prepare/statistics.
- `excluded_columns`: Flow_ID, Src_IP, Dst_IP, Timestamp bị loại khỏi đầu vào để
  hạn chế học định danh/lịch thu thập; Label, Cat, Sub_Cat là ground truth.
- `target="Cat"`, `classes`: Normal, DoS, Mirai, Scan, MITM ARP Spoofing.
- `split`: mục tiêu train/validation/test 80/10/10, `seed=42`. Đây là lựa chọn của
  đồ án; không khẳng định là split tác giả sử dụng.
- `duplicate_policy`: bỏ bản ghi trùng toàn bộ các giá trị CSV gốc, giữ lần đầu.
  Sau bước này còn 461.943 mẫu từ 625.783 dòng nguồn.
- `invalid_numeric_policy`: thay giá trị thiếu/không phải số/vô hạn/vượt float32
  bằng 0. Đây là quy tắc cố định, không học tham số từ test.
- `numeric_dtype="float32"`: chuyển trước khi gom nhóm để khớp đầu vào model.
- `split_strategy`: giữ toàn bộ nhóm có cùng 79 feature float32 trong một tập;
  phân bổ nhóm lớn trước để gần cân bằng tỷ lệ từng lớp. Không chia theo session.
- `conflicting_labels_policy`: giữ các flow có cùng feature nhưng khác nhãn và
  xếp cùng nhóm; không tự mặc định ground truth bị sai.
- `raw_path`, `output_dir`, `split_dir`: đường dẫn dữ liệu và báo cáo sinh ra.

Scaling nằm trong code train: DT/RF không scale, KNN/LSTM/CNN-LSTM dùng StandardScaler; CNN dùng signed_log1p rồi
StandardScaler fit trên **toàn bộ train**. Đây cũng là điểm cần ghi rõ khi đối
chiếu với phần mô tả chuẩn hóa theo baseline benign của paper.

## `rf.json`: Random Forest

| Tham số | Hiện tại | Mục đích lựa chọn |
|---|---|---|
| `n_estimators` | 100 | Một ensemble vừa phải để có baseline và giới hạn chi phí |
| `max_depth` | `null` | Không giới hạn độ sâu; được chọn bằng validation |
| `min_samples_leaf` | 2 | Hạn chế lá chỉ chứa một mẫu |
| `max_features` | `null` | Xét mọi feature ở mỗi nút; bootstrap vẫn tạo tính ngẫu nhiên |
| `class_weight` | `null` | Không cân trọng số; giảm false positive của lớp MITM trên validation |
| `random_state` | 42 | Cố định nguồn ngẫu nhiên để tái chạy |
| `n_jobs` | 4 | Giới hạn số tác vụ song song trên CPU |

RF mới giữ 100 cây, leaf 2, seed 42; chọn depth không giới hạn,
max_features=null và class_weight=null dựa trên validation. `max_features=null`
gần với bagging cây hơn cấu hình random-subspace thông thường. Đây là lựa chọn
của đồ án, không phải hyperparameter đã xác minh từ ThinkFast.

## `dt.json`: Decision Tree

| Tham số | Hiện tại | Mục đích lựa chọn |
|---|---|---|
| `criterion` | `gini` | Tiêu chí độ thuần của nút, baseline chuẩn của thư viện |
| `max_depth` | 20 | Giới hạn độ phức tạp của cây |
| `min_samples_leaf` | 2 | Hạn chế lá quá nhỏ |
| `class_weight` | `balanced` | Cân trọng số lớp theo train |
| `random_state` | 42 | Tái lập các quyết định có yếu tố ngẫu nhiên |

DT giữ cấu hình đã chốt trước lần điều chỉnh RF. Hiện depth và class_weight
khác RF mới; không khẳng định hai model có cùng độ phức tạp hoặc ngân sách tuning.

## `knn.json`: K-Nearest Neighbors

| Tham số | Hiện tại | Mục đích lựa chọn |
|---|---|---|
| `n_neighbors` | 5 | Baseline dùng số hàng xóm nhỏ, chưa tìm k tối ưu |
| `weights` | `distance` | Hàng xóm gần có ảnh hưởng lớn hơn |
| `algorithm` | `brute` | Tìm hàng xóm trực tiếp, phù hợp để bắt đầu với nhiều feature |
| `n_jobs` | 4 | Giới hạn song song CPU |

Pipeline lưu cả StandardScaler và KNN. KNN fit nhanh vì chủ yếu ghi nhớ mẫu;
chi phí lớn nằm ở truy vấn hàng xóm khi predict. Không so sánh tính nhẹ chỉ bằng
thời gian fit.

## Kiến trúc CNN, LSTM và CNN-LSTM

`architecture` chọn network trong `scripts/ids_models/neural.py`. Với 79 feature
và 5 lớp, tensor được xử lý như sau (N là số flow trong batch):

| Model | Dòng xử lý thực tế |
|---|---|
| CNN | `[N,1,79]` → Conv1D 16 → ReLU → Conv1D 32 → ReLU → MaxPool1D(2) → Dropout → Flatten 1.248 → Linear 64 → ReLU → Dropout → Linear 5 |
| LSTM | `[N,79,1]` → LSTM hidden 32, 1 lớp → Flatten 2.528 → Linear 32 → ReLU → Dropout → Linear 5 |
| CNN-LSTM | `[N,1,79]` → Conv 16/32 và ReLU → MaxPool1D(2) → Dropout → `[N,39,32]` → LSTM hidden 32, 1 lớp → Flatten 1.248 → Linear 32 → ReLU → Dropout → Linear 5 |

`channels=[16,32]`, `kernel_size=3` là lựa chọn số bộ lọc/cửa sổ tích chập nhỏ.
Padding được đặt trong code để giữ chiều dài trước pooling. `hidden_size=32`
và `dense_units=32/64` đặt dung lượng mạng; `dropout=0.2` là regularization được
chọn trước lần train. Các giá trị này không phải thông số đã xác minh từ paper.
Mạng trả logits lúc học; inference dùng softmax.

**`input_representation="feature_axis_per_flow"` là hạn chế phương pháp quan
trọng:** 79 vị trí là 79 cột, không phải 79 thời điểm. Đổi thứ tự cột sẽ đổi
biểu diễn; LSTM/CNN-LSTM hiện tại không có chuỗi lịch sử của thiết bị/session.
Vì vậy không thể dùng các kết quả này để chứng minh khả năng học phụ thuộc thời
gian giữa flow như động cơ temporal của paper. Muốn đánh giá điều đó cần thiết
kế sequence theo session/timestamp và kiểm soát split trước khi tạo cửa sổ.

### Các tham số train chung của ba mạng

| Tham số | Hiện tại | Ý nghĩa và lý do chọn |
|---|---|---|
| `epochs` | CNN 40; LSTM/CNN-LSTM 20 | Giới hạn tối đa; lưu checkpoint có validation macro-F1 tốt nhất |
| `batch_size` | 1024 | Tăng số bước cập nhật so với bản cũ |
| `learning_rate` | 0.001 | Điểm bắt đầu cho Adam, không phải lr lấy từ paper |
| `weight_decay` | 0.0001 | Regularization trong optimizer Adam |
| `patience` | CNN 8; LSTM/CNN-LSTM 6 | Số epoch không cải thiện đủ trước khi dừng |
| `min_delta` | 0.0001 | Mức tăng tối thiểu để nhận checkpoint mới |
| `class_weight` | `null` | Cross-entropy không cân trọng số |
| `random_state` | 42 | Seed Python/NumPy/PyTorch |
| `num_threads` | 2 | Số thread PyTorch CPU mỗi mạng |

Adam và gradient clipping norm 5 được đặt trong code train, không nằm trong
JSON. Script dùng deterministic algorithms và chọn checkpoint theo validation
macro-F1. Test chỉ đọc sau train để evaluate. CNN dùng `preprocessing` =
`signed_log1p_standard`: áp dụng `sign(x)*log1p(abs(x))` cho toàn bộ feature,
rồi StandardScaler. LSTM/CNN-LSTM dùng `preprocessing=null` (StandardScaler
trực tiếp), `sequence_pooling=flatten`: dùng mọi hidden state theo vị trí feature
để phân loại. Scaler và lựa chọn transform/readout được lưu trong checkpoint.
Checkpoint cũ thiếu các trường này vẫn dùng StandardScaler và hidden cuối. ReduceLROnPlateau giảm LR
một nửa sau 3 epoch validation macro-F1 không cải thiện. Lịch train cụ thể nằm
trong `history.csv`. Các mạng được chạy song song nên thời gian train không
phải benchmark tốc độ độc lập. Giữ cùng
seed/phần mềm hỗ trợ tái chạy thí nghiệm của repo, không chứng minh tái lập paper.

## Đủ gọi là tái lập ThinkFast chưa?

Hiện có thể mô tả là **triển khai baseline tầng IDS với sáu họ model theo hướng
ThinkFast trên IoTID20**, với preprocessing và cấu hình được công bố rõ trong
repo. Đã có model, checksum dữ liệu, kết quả validation/test và dữ liệu vẽ hình.

Chưa có cơ sở gọi là tái lập chính xác kết quả paper vì:

1. Chưa chốt/đối chiếu toàn bộ cấu hình trên cùng một phiên bản paper hoặc code
   tác giả; không có bằng chứng xác nhận các hyperparameter đã chọn.
2. Sơ đồ neural networks, số tham số và biểu diễn LSTM hiện khác hoặc chưa được
   xác minh so với paper. Việc cùng tên model không giải quyết khác biệt này.
3. Feature list, target, xử lý duplicate, scaling và split của repo là quyết định
   triển khai riêng; protocol khác không cho phép so accuracy trực tiếp như tái lập.
4. Các script này mới đánh giá IDS offline; chưa tái hiện thí nghiệm IDS + LLM,
   telemetry, prompt/context, lưu lượng tấn công realtime và chi phí trên edge.

Để tái triển khai có điều chỉnh trong phạm vi đồ án, nên lập bảng đối chiếu
"paper / repo / lý do thay đổi", cố định protocol, rồi hoàn thiện pipeline LLM
và các thí nghiệm latency/resource/reasoning. Nếu cần tái lập định lượng các
bảng ML của paper, cần thêm sơ đồ layer, shape đầu vào, label mapping, split và
training recipe từ nguồn tác giả; không tự đoán các giá trị rồi gắn nhãn theo paper.

Cách diễn đạt phù hợp cho phần phương pháp hiện tại:

> Đồ án triển khai sáu baseline IDS thuộc các họ mô hình được ThinkFast khảo sát
> trên IoTID20. Do chi tiết huấn luyện chưa được xác minh đầy đủ từ nguồn tác giả,
> các siêu tham số và biểu diễn đầu vào được lựa chọn và công bố riêng. Kết quả
> là của quy trình thí nghiệm này, không khẳng định tái lập chính xác số liệu gốc.

## Xem cấu hình thực tế của một model đã lưu

JSON config là cấu hình cho **lần train tiếp theo**. Sửa JSON không cập nhật
model đã train. Xem `models/<Model>/training.json` để biết cấu hình của artifact
đang có, và `evaluation/<Model>/<split>/metrics.json` để biết model/checksum nào
đã tạo kết quả. Dùng `history.csv` để kiểm tra tiến trình train của neural models.

## Khóa cấu hình để mở rộng sang CICIDS2017

`model_configs.lock.json` lưu snapshot JSON của sáu model, SHA-256 của config,
mã triển khai train/preprocessing và phiên bản thư viện. Đây là khóa **recipe**,
độc lập với `baselines.lock.json` khóa **artifact và kết quả IoTID20**. Các script
train kiểm tra recipe khi dùng đường dẫn config gốc; sửa file gốc hoặc mã train
đã khóa sẽ bị báo lỗi. `--overwrite-frozen` chỉ cho phép ghi đè artifact, không
bỏ kiểm tra recipe. Muốn thí nghiệm cấu hình khác, tạo config và output riêng.
Đây là cơ chế phát hiện thay đổi vô tình, không phải khóa quyền ghi filesystem.

Khi triển khai CICIDS2017:

1. Giữ các file `rf.json`, `dt.json`, `knn.json`, `cnn.json`, `lstm.json`,
   `cnn_lstm.json`; tạo data config riêng. Chưa tạo data config CICIDS2017 trong
   bước này vì cần audit CSV, feature và nhãn thực tế trước.
2. Chuẩn bị split 80/10/10 theo cùng nguyên tắc kiểm soát leakage. Ghi rõ nếu cần
   chia theo capture/ngày/session để phù hợp dữ liệu, không chỉ so mỗi tỷ lệ.
3. Train lại từ đầu trên train CICIDS2017. StandardScaler và trọng số balanced
   của DT được tính lại từ train mới; giữ thuật toán preprocessing và recipe.
   Validation chọn checkpoint; test chỉ dùng đánh giá.
4. Dùng `--data-config <data-config-moi>` và `--output-dir models/cicids2017/<Model>`;
   khi evaluate, truyền `--model <artifact-moi>` và
   `--output-dir evaluation/cicids2017/<Model>`. Không ghi đè baseline IoTID20.

Giữ cấu hình giúp đối chiếu cùng recipe trên hai bộ dữ liệu. Nếu số feature,
định nghĩa/đơn vị feature hoặc tập nhãn khác nhau thì đây là **hai benchmark
trên hai dataset**, chưa phải thí nghiệm chỉ thay đúng một biến dataset.
Script tự suy ra số đầu vào/đầu ra từ data config; với readout flatten, thay số
feature còn làm thay số tham số dense. Cần ghi lại shape và parameter count.

Nếu muốn đối chiếu có kiểm soát hơn, định nghĩa tập feature chung có cùng ý
nghĩa/đơn vị/thứ tự và cùng bài toán nhãn (ví dụ Normal/Attack), rồi train lại
**cả hai dataset** theo schema đó. Giữ kết quả multiclass gốc thành một bảng
riêng. Train riêng từng dataset khác với lấy model IoTID20 để test CICIDS2017;
thí nghiệm chuyển miền đó cần schema và nhãn tương thích.

Nguyên tắc fit preprocessing trên train và tránh dùng test để chọn model:
[tài liệu scikit-learn](https://scikit-learn.org/stable/common_pitfalls.html).
