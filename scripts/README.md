# Train và evaluate các model IDS

Dùng cùng dữ liệu 79 feature, target `Cat` (5 lớp), danh sách train/validation/test
đã tạo bởi `prepare_iotid20.py`. Các model trong lần chạy này dùng tất cả mẫu
trong split, không lấy subset. Mỗi model có config riêng. Mặc định mọi model lưu ở `models/<Model>/`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

# Huấn luyện sáu model chưa khóa, evaluate validation rồi test, và tổng hợp CSV/JSON
.venv/bin/python scripts/train_baselines.py

# Hoặc chạy từng model
.venv/bin/python scripts/DecisionTree/train.py
.venv/bin/python scripts/DecisionTree/evaluate.py --split validation
.venv/bin/python scripts/DecisionTree/evaluate.py --split test
```

Đổi `DecisionTree` thành `RandomForest`, `KNN`, `CNN`, `LSTM` hoặc `CNN_LSTM` để chạy model khác.
Để chạy một phần của batch: `python scripts/train_baselines.py --models CNN LSTM`.
Batch chạy lần lượt để giới hạn CPU/RAM. Chạy lại ghi đè model và kết quả của model
được chọn. Các file summary của batch chỉ chứa các model trong lần chạy đó.

Cả sáu model hiện được khóa trong `configs/baselines.lock.json`. Batch kiểm tra
checksum rồi tái sử dụng model/metric đã chốt của sáu model này. Train/evaluate
trực tiếp vào thư mục chính sẽ bị chặn để tránh ghi đè nhầm. Thí nghiệm mới dùng
`--output-dir` khác; chỉ dùng `--overwrite-frozen` nếu chủ động thay baseline,
sau đó cần lập lại manifest. Manifest lưu checksum, không tự chứa trọng số;
cần các artifact và CSV cục bộ để kiểm tra. Các file model mới vẫn theo `.gitignore`.

| Thư mục script | Config | File model mặc định |
|---|---|---|
| `RandomForest/` | `configs/rf.json` | `models/RandomForest/RandomForest.joblib` |
| `DecisionTree/` | `configs/dt.json` | `models/DecisionTree/DecisionTree.joblib` |
| `KNN/` | `configs/knn.json` | `models/KNN/KNN.joblib` |
| `CNN/` | `configs/cnn.json` | `models/CNN/CNN.pt` |
| `LSTM/` | `configs/lstm.json` | `models/LSTM/LSTM.pt` |
| `CNN_LSTM/` | `configs/cnn_lstm.json` | `models/CNN_LSTM/CNN_LSTM.pt` |

Mỗi thư mục model có `training.json`: config, feature và thứ tự lớp, phiên bản
thư viện, checksum train CSV, thời gian huấn luyện, checksum/kích thước artifact.
Neural models có thêm `history.csv`, epoch được chọn và macro-F1 validation.
Các hàm dùng chung nằm trong `scripts/ids_models/`; train/evaluate riêng trong
từng thư mục là các entry point, tránh sao chép logic.

## Cấu hình và phạm vi tái hiện paper

Nguồn gốc từng hyperparameter, giải thích JSON và mức độ tái lập:
[configs/README.md](../configs/README.md). Các config hiện tại là lựa chọn baseline
của đồ án, chưa được xác minh là cấu hình tác giả.

ThinkFast dùng sáu họ model DT, KNN, RF, CNN, LSTM và CNN-LSTM.
[Paper trên arXiv](https://arxiv.org/html/2511.18230v1) mô tả vai trò của chúng,
nhưng nguồn truy cập không cung cấp đủ kiến trúc/tensor đầu vào để khẳng định
code này tái hiện chính xác từng lớp. Các config là baseline triển khai của đồ án.

- DT: Gini, max depth 20, leaf tối thiểu 2, class weight balanced, seed 42.
- KNN: k=5, trọng số theo khoảng cách, brute force; StandardScaler fit trên train.
- CNN: Conv1D 16/32 kênh, kernel 3, MaxPool, dense 64, dropout 0.2.
- LSTM: một lớp hidden 32, flatten mọi hidden state, dense 32; đầu vào `[flow, 79 feature positions, 1]`.
- CNN-LSTM: Conv1D 16/32 + MaxPool, LSTM hidden 32, flatten mọi hidden state, dense 32.

CNN chạy tích chập dọc thứ tự cột feature; LSTM/CNN-LSTM học trên chuỗi vị trí
feature trong từng flow. **Đây không phải chuỗi thời gian giữa các flow** và không
thể dùng kết quả để khẳng định học được hành vi tấn công kéo dài theo thời gian.
Không nối các dòng CSV thành chuỗi vì thứ tự đó không đảm bảo thời gian/session.
Nếu xây temporal model sau này, cần định nghĩa session, cửa sổ, timestamp và
cách chia độc lập trước khi tạo chuỗi.

CNN dùng signed_log1p rồi StandardScaler; LSTM/CNN-LSTM dùng StandardScaler
trực tiếp. Scaler fit trên train. Adam lr 0.001, batch 1024, clipping 5,
weight decay 0.0001, cross-entropy không cân trọng số. CNN tối đa 40 epoch,
patience 8; LSTM/CNN-LSTM tối đa 20 epoch, patience 6.
ReduceLROnPlateau giảm lr một nửa sau 3 epoch không tăng validation macro-F1.
Giữ checkpoint tăng ít nhất 0.0001. Seed 42, PyTorch CPU, 2 thread mỗi mạng.
Test chỉ được đọc lúc evaluate, không dùng để chọn checkpoint. Nếu validation
vẫn tăng ở epoch cuối, kết quả là baseline với ngân sách epoch này, chưa khẳng
định đã hội tụ hay tối ưu hyperparameter.

## Dữ liệu để vẽ hình và bảng

Kết quả nằm trong `evaluation/<Model>/validation/` hoặc `test/`, cùng format RF:

- `metrics.json`, `summary.csv`: metric tổng hợp, per-class report, config/checksum.
- `per_class_metrics.csv`: precision, recall, F1, support.
- `confusion_matrix.csv`, `confusion_matrix_normalized.csv`: dòng thật, cột dự đoán.
- `binary_confusion_matrix.csv`: Normal/Attack, ngưỡng score mặc định 0.5.
- `predictions.csv`: row_id, nhãn thật/dự đoán, score, xác suất từng lớp.
- `roc_curves.csv`, `precision_recall_curves.csv`: binary và từng lớp one-vs-rest.
- `training_history.csv`: learning curves cho neural models.
- `feature_importance.csv`: chỉ DT/RF có impurity importance; không tạo giả cho
  KNN hoặc mạng neural.

`evaluation/baselines_summary.csv` và `.json` tổng hợp các model được chọn để lập bảng.
Matplotlib có thể đọc các CSV này để vẽ sau. Thời gian batch chia số mẫu không
phải single-flow latency; split theo nhóm feature chưa là capture-session split.
Xác suất chưa calibration, chọn ngưỡng trên validation và không tune bằng test.

## Nạp model để ghép pipeline LLM

Chạy Python từ gốc repo để import package `scripts`:

```python
from scripts.ids_models.runtime import load_bundle

bundle = load_bundle("models/CNN/CNN.pt")  # hoặc KNN/KNN.joblib, v.v.
x = flows[bundle["features"]].astype("float32")
# flows phải được trích xuất đúng feature/đơn vị và xử lý NaN/inf như lúc prepare.
model = bundle["model"]
probabilities = model.predict_proba(x)
predicted_class = model.classes_[probabilities.argmax(axis=1)]
normal_index = list(model.classes_).index("Normal")
attack_score = 1 - probabilities[:, normal_index]
```

Sklearn bundles có model/pipeline và metadata trong joblib. File `.pt` chứa
state_dict, config, thứ tự lớp/feature và scaler fit từ train; loader dựng lại
mạng và áp dụng scaler khi predict. Không scale thêm đầu vào khi dùng loader.
Dùng cùng phiên bản thư viện đã lưu để tái lập kết quả inference.

## Kiểm tra và lưu phiên bản

Bản cũ của bốn model được train lại nằm trong `models/<Model>/previous_v1/`,
gồm trọng số, config, training history, kết quả cũ và mã nguồn. Model chính ở
thư mục cha. Không dùng artifact cũ với config mới để đánh giá.

`.venv/bin/python scripts/audit_baselines.py` xác minh lock, cấu hình, checksum,
row/group overlap, bảng dự đoán, confusion matrix, metric và inference nạp lại.
Báo cáo ở `reports/retraining_audit.json` và `reports/retraining_comparison.csv`.
Chỉ dùng `--seal` sau một đợt kiểm tra có chủ đích để khóa sáu baseline.
