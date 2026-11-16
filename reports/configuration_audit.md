> Audit lịch sử trước lần train lại. Kết quả hiện tại xem [retraining_audit.md](retraining_audit.md).

# Audit cấu hình RF/CNN/LSTM/CNN-LSTM

Phạm vi: kiểm tra model đã lưu và thử RF trên **train/validation hiện tại**. Không dùng test để chọn cấu hình mới, không đổi production config, model, figure hay kết quả test. DT/KNN được giữ nguyên và khóa bằng manifest.

## DT/KNN đã chốt

`configs/baselines.lock.json` lưu config, checksum artifact, báo cáo đánh giá và dữ liệu. Train/evaluate vào output chính bị chặn nếu không chỉ định `--overwrite-frozen`; batch xác minh rồi reuse. Dùng output khác cho thí nghiệm. Chưa tạo Git commit.

## Kết quả kiểm chứng RF

Tất cả dùng cùng 369.554 mẫu train, 46.195 validation, 79 feature, 100 cây, seed 42; chỉ thay những tham số ghi bên dưới. Các candidate chỉ được fit trong bộ nhớ và ghi metrics; chưa xuất trọng số hoặc chạy test.

| Cấu hình | Train accuracy | Val accuracy | Val macro-F1 |
|---|---:|---:|---:|
| Hiện tại: balanced, depth 20, leaf 2, sqrt | 95.40% | 88.58% | 85.87% |
| weight_only | 98.07% | 93.43% | 88.85% |
| unlimited_depth_unweighted | 99.36% | 93.43% | 89.28% |
| unlimited_depth_leaf1_unweighted | 99.94% | 93.14% | 88.76% |
| half_features_unweighted | 99.85% | 97.79% | 96.27% |
| all_features_unweighted | 99.87% | 98.44% | 97.40% |

Chỉ bỏ balanced đã cải thiện; chỉ tăng depth ít hiệu quả hơn thay lượng feature xét tại nút. `max_features=None` xét toàn bộ feature, nên ensemble còn randomness từ bootstrap; đây gần bagged trees hơn RF có random feature subsets. Candidate này tăng chất lượng validation nhưng fit chậm hơn, và chưa đo kích thước/latency inference của artifact tương ứng.

Cấu hình đạt macro-F1 validation cao nhất được lưu riêng ở `configs/experiments/rf_validation_candidate.json`. Đây là lựa chọn theo validation của đồ án, không phải hyperparameter lấy từ ThinkFast. `configs/rf.json` và RF production được giữ nguyên.

## Neural models: kết quả từ artifact đã lưu

| Model | Train accuracy | Train macro-F1 | Val accuracy | Val macro-F1 |
|---|---:|---:|---:|---:|
| CNN | 92.51% | 90.03% | 84.76% | 82.88% |
| LSTM | 83.04% | 77.93% | 73.54% | 67.58% |
| CNN_LSTM | 90.52% | 88.06% | 81.44% | 79.18% |

- Cả ba chạm 20 epoch; chưa đủ bằng chứng hội tụ. Batch 2048 tương ứng 181 update/epoch, tổng 3.620 update. Đổi batch size thay số update, không chỉ tốc độ.
- CNN có khoảng cách train/validation và validation gần plateau cuối run. Tăng epoch đơn thuần không được bảo đảm cải thiện; cần kiểm tra class weight, scaling, schedule/regularization bằng validation.
- LSTM train cũng thấp hơn CNN; có thể do dung lượng/optimization/biểu diễn đầu vào. Không thể kết luận duy nhất một nguyên nhân chỉ từ accuracy.
- LSTM/CNN-LSTM chạy dọc vị trí cột, không có sequence flow theo thời gian. Đó là lựa chọn tabular của repo; chưa thể xem là temporal model tái lập paper.
- Cả RF/CNN/CNN-LSTM có precision MITM validation thấp trong khi recall cao, phù hợp với việc mô hình ưu tiên lớp này. Với RF, ablation đã cho bằng chứng trực tiếp ảnh hưởng class weight; với neural models chưa thử lại nên đây vẫn là giả thuyết.
- Train có heavy tails: Flow_Byts/s median khoảng 7,38 triệu, p99 khoảng 40,23 triệu, max khoảng 4,07 tỷ. StandardScaler nhạy outlier; log/robust transforms là candidate cần thử trên train, chưa phải kết luận preprocessing sai.
- Gradient diagnostic trên 320 mẫu train cân bằng không cho thấy first10 gradients bị triệt tiêu so với last10. Không dùng giả thuyết “mất gradient đầu chuỗi” như một nguyên nhân đã xác nhận. Diagnostic không phải causal feature importance.

## Đối chiếu nguồn và giới hạn

ThinkFast arXiv v1 liệt kê sáu họ model, nhưng Table I có số lớp/tham số khác repo. Không tìm được training recipe hoặc link repo tác giả đủ để xác nhận các config. Không suy ra các tham số thiếu từ một paper khác. Bản v1 dùng CICIDS2017, không cùng protocol với IoTID20 của repo.

Halbouni et al. (2022), một nguồn CNN-LSTM có liên quan trong literature, mô tả kết hợp CNN/LSTM và thêm batch normalization/dropout. Điều này gợi hướng đọc kiến trúc, không chứng minh ThinkFast dùng cùng recipe. Không lấy con số epochs/batch từ kết quả tìm kiếm làm thông số tác giả ThinkFast.

Các trang chính thức RF/StandardScaler/PyTorch xác nhận ý nghĩa tham số, scaling và tensor shape; không xác nhận cấu hình tối ưu cho dataset này.

Nguồn đã kiểm tra:
- [ThinkFast arXiv v1, Tables I/II and sections II/IV/V](https://arxiv.org/html/2511.18230v1)
- [scikit-learn RandomForestClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html)
- [scikit-learn StandardScaler](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.StandardScaler.html)
- [PyTorch LSTM input/output semantics](https://docs.pytorch.org/docs/stable/generated/torch.nn.LSTM.html)
- [scikit-learn model selection and leakage](https://scikit-learn.org/stable/common_pitfalls.html)
- [Halbouni et al. CNN-LSTM (2022), author paper abstract; not ThinkFast training recipe](https://ieeexplore.ieee.org/document/9889698/)

## Hướng xử lý tiếp theo

1. Giữ DT/KNN cố định. Giữ nguyên test set; các test score đã xem trước chỉ là báo cáo hiện tại, không được dùng để tune tiếp hoặc gọi là pristine holdout.
2. RF: xác nhận trade-off candidate max_features=0.5 và None theo validation, chi phí/model size trước khi thay production. Muốn xuất lại candidate đã chọn, chạy lệnh riêng dưới đây.
3. Neural: trước tiên ablation balanced/null và train-fitted scaling, giữ kiến trúc để cô lập nguyên nhân. Sau đó thử batch 256/512, lịch giảm lr và patience hợp lý; lưu đầy đủ history và chỉ chọn bằng validation.
4. Với LSTM/CNN-LSTM, chốt mục tiêu tabular feature-sequence hay temporal flow-sequence trước khi thay kiến trúc. Temporal cần session/timestamp/windowing đúng; không ghép dòng CSV ngẫu nhiên.
5. Chỉ sau khi chốt cấu hình mới evaluate test. Không hứa đạt accuracy của paper vì dataset/protocol khác.

```bash
.venv/bin/python scripts/RandomForest/train.py \
  --model-config configs/experiments/rf_validation_candidate.json \
  --output-dir models/experiments/RandomForest
.venv/bin/python scripts/RandomForest/evaluate.py \
  --model models/experiments/RandomForest/RandomForest.joblib \
  --output-dir evaluation/experiments/RandomForest --split validation
```

JSON đầy đủ: `reports/configuration_audit.json`. Chưa retrain neural models hoặc thay kết quả chính trong lần audit này.
