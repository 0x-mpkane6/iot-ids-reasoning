# Random Forest cho tầng IDS

Giữ cấu hình hiện tại trong `configs/rf.json` làm baseline của đồ án. Train và
evaluate được tách riêng; không tự động evaluate sau train. Chạy từ gốc repo:

```bash
# Chỉ cần khi tạo môi trường mới
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

# Train chỉ đọc train.csv
.venv/bin/python scripts/RandomForest/train.py

# Đánh giá validation trước
.venv/bin/python scripts/RandomForest/evaluate.py --split validation

# Đánh giá test sau khi chốt cấu hình
.venv/bin/python scripts/RandomForest/evaluate.py --split test
```

Môi trường đã dùng trước đây: Python 3.14. Cấu hình feature/target vẫn là
`configs/iotid20.json`. Train lưu `models/RandomForest/RandomForest.joblib` và
`training.json` (cấu hình thực tế, feature, lớp, phiên bản thư viện, thời gian
train, checksum). Model cũ trong `artifacts/rf_baseline/` không bị sửa và không
được evaluate mới sử dụng mặc định. Baseline chính đã khóa: train/evaluate cần `--output-dir` khác để thử nghiệm,
hoặc `--overwrite-frozen` khi chủ động thay baseline. Bản trước lần train lại
được lưu tại `models/RandomForest/previous_v1/`.

Bundle joblib chứa `model`, `features`, `target`, `classes`, `metadata`.
Dùng cùng môi trường thư viện khi nạp model. Đầu vào inference phải theo danh sách
feature trong bundle (config hiện tại là full79), đúng định nghĩa và đơn vị lúc train, không có row_id
hay nhãn; xử lý giá trị thiếu/vô hạn bằng 0 như bước chuẩn bị dữ liệu.

```python
import joblib

bundle = joblib.load("models/RandomForest/RandomForest.joblib")
x = flows[bundle["features"]].astype("float32")  # flows: DataFrame sau làm sạch
model = bundle["model"]
probabilities = model.predict_proba(x)
predicted_class = model.classes_[probabilities.argmax(axis=1)]
normal_index = list(model.classes_).index("Normal")
attack_score = 1 - probabilities[:, normal_index]
```

Đưa nhãn dự đoán và attack_score sang tầng alert/LLM. Score chưa calibration;
không mặc định xem là xác suất đã được kiểm chứng. Việc chọn ngưỡng dùng
validation. Đây là baseline cho pipeline, chưa đo hiệu năng gateway realtime.

Kết quả evaluate nằm trong `evaluation/RandomForest/validation/` hoặc `test/`,
để hai lần chạy không ghi đè nhau. Xem `evaluation/RandomForest/README.md`.
