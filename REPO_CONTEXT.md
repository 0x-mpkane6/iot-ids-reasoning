# Ngữ cảnh nhanh — đồ án IoT IDS + LLM, chuẩn bị demo ESP32

> **Mới nhất 27/11/2026: đã hoàn tất phần ESP32 v2 từng bị hết token.**
> Đọc [ESP32_RESULTS.md](ESP32_RESULTS.md) ở gốc repo để lấy kết quả cuối,
> cách chạy lại và giới hạn. Wrapper mặc định RF lab v2, có `LabV1`/`Baseline`.
> Train 84 flow/2 session; validation mới 56 flow; cố định model trước hai test
> mới 144 flow/792 packet: 54/54 HTTP, 0/90 benign alert, 48/54 scan alert,
> phát hiện 6/6 đợt từ probe thứ hai. Bao gồm HTTP đa cổng, health-check,
> quét cổng mở và quét chậm. Cả hai verify PASS; 33 tests pass, 1 skip do pandas.
> Full pytest chưa chạy được vì collection thiếu pandas. Loại `v2_train_01`
> do chia đôi stream; lifecycle đã sửa bằng receipt clock + queue drain.
> RF v2 hash `e21b526fe13b40d8510705146a28d30c0b6da843d4e73bd2ebe18aa934121d64`.
> Giữ baseline; không retrain sau test. Hai model lab được lưu cùng Git;
> chưa có LLM thật/mitigation/đánh giá traffic đồng thời. Các mục dưới là lịch sử.

> **Cập nhật mới nhất — cải thiện RF lab 2026-11-26:** wrapper
> `scripts/demo/run_gateway.ps1` mặc định dùng model riêng
> `models/experiments/esp32_lab_rf_v1/RandomForest.joblib`, phân biệt
> Normal/PortScan; `-Model Baseline` quay về RF IoTID20 không thay đổi.
> Train 136 flow/2 session, validation 48 flow/1 session; sau khi cố định model,
> thu 2 test session mới với 136 flow: 0/102 benign alert, 32/34 scan alert,
> phát hiện cả 2 đợt từ probe thứ hai sau 2,435–2,609 s. Chỉ là lab một thiết
> bị; không suy ra chất lượng 5 lớp hay ngoài thực tế. Model dùng 8 feature
> TCP/context (không port cụ thể/duration/payload/scenario); vẫn lưu 82 feature
> để audit. `lab_context.py` lấy cửa sổ nhân quả 3 giây; firmware v2 thêm
> `unavailable` đối chứng retry một cổng, bỏ scenario khỏi HTTP payload.
> Burst và unavailable gán Normal. Model/context hashes đã ghi; không retrain
> sau test. Hai argmax PortScan sai ở retry đầu vẫn dưới threshold 0,70, không
> phát alert; báo cáo tách rõ nhãn thô và quyết định alert. Xem
> `reports/esp32/lab_evaluation_v1/README.md`, `evaluation.json`; verification
> của cả 2 test PASS; tests 30 passed, 1 skipped.

> **Cập nhật 2026-11-26, ưu tiên hơn các mục lịch sử bên dưới:** đã nạp
> `firmware/esp32_gateway` lên COM3 và chạy ESP32 chủ động gửi Wi-Fi TCP tới PC
> → `scripts/demo/flow_features.py` → RF baseline thật qua `MLBasedIDS` →
> `alerts.jsonl`. Chạy lại bằng `scripts/demo/run_gateway.ps1`.
> Run `reports/esp32/gateway_20261126T093815Z`: 228 packet, 36 flow, 24/24 HTTP,
> 36 alert; verify PCAP/vector/model/probability PASS. Tests 25 pass, 1 skip.
> **Cả 12 flow normal bị báo DoS**; đây là tích hợp chạy thật nhưng chất lượng
> phân loại chưa đạt. Extractor mới `lab-tcp-v1` tính 79 feature theo hợp đồng
> riêng, chưa xác nhận tương đương IoTID20, không dùng candidate cũ bị reject.
> Cả 100 cây RF chia gốc theo Flow_Duration quanh 551; Normal test <=550 trong
> khi HTTP normal thực tế 11961–25323 microsecond. Giữ nguyên model/threshold,
> chưa retrain, chưa LLM/mitigation. Xem `reports/esp32/README.md` và
> `firmware/esp32_gateway/README.md` để lấy trạng thái mới nhất.

> Đọc file này trước ở phiên sau; không cần quét lại toàn repo để nắm ngữ cảnh.
> Chỉ mở thêm file nguồn liên quan khi triển khai, debug hoặc kiểm chứng thay đổi.
> Cập nhật thực nghiệm ngày 2026-11-21. Commit nền được khảo sát: `de76c705fc05ebe50fa87b861882824701e4bb55`; các file demo mới hiện chưa commit.
> Mục 1–9 là khảo sát lịch sử ngày 2026-11-20. Những câu “chưa chạy/chưa có firmware/chưa giải nén” trong các mục đó mô tả thời điểm khảo sát, không còn là toàn bộ hiện trạng. Ưu tiên bảng hiện trạng dưới đây và mục 10–12.

## Hiện trạng đã kiểm chứng — đọc trước

| Hạng mục | Kết quả thực tế ngày 2026-11-21 | Giới hạn |
|---|---|---|
| Thiết bị | ESP32-D0WD-V3 rev 3.1, CP210x COM3, đã nạp firmware và kiểm tra hash | Không có cảm biến ngoài được kiểm chứng; không chạy ML trên ESP32 |
| Dịch vụ IoT | ESP32 tạo AP `IoT-IDS-ESP32`; HTTP `/` và `/telemetry` chạy thật | Chưa có chức năng chặn tấn công |
| ML offline | RF chạy lại 46.194 mẫu: đúng 45.525, sai 669; accuracy 98,5518%, macro-F1 97,5676% | CSV IoTID20, không phải traffic ESP32 |
| Tầng giải thích | Đã chạy MockLLM cho ví dụ cảnh báo | Mô phỏng theo quy tắc; chưa gọi API LLM thật trong các phiên demo |
| Capture ESP32 | 20/20 HTTP 200; bắt 206 gói, 20 TCP stream, đủ hai chiều | Kịch bản bình thường; chưa có vector 79 feature tương thích |
| IDS live hoàn chỉnh | Chưa hoàn thành | Chưa có false-positive rate, precision/recall hay latency IDS trên ESP32 |

**Topology đã chọn: chỉ PC hiện tại + ESP32; chưa cần laptop.** PC kết nối Wi-Fi AP của ESP32, tạo HTTP và bắt traffic gửi/nhận của chính PC trên card Wi-Fi. PC cũng chạy RF offline. USB cấp nguồn/nạp/serial; dữ liệu HTTP đi qua Wi-Fi. Không giả định PC là gateway của thiết bị thứ ba.

**Tiến độ extractor (mục 13):** đã chạy Python CICFlowMeter 0.5.0 trên PCAP thật, tạo 20 flow nhưng đếm 226 gói thay vì 206; có khác biệt payload/header/đơn vị và CWR. Candidate bị từ chối cho RF. Chưa xác lập build extractor gốc IoTID20. Mốc tiếp theo là kiểm tra candidate Java ghim commit và bằng chứng PCAP–CSV gốc. Không lấp 0 cho feature chưa biết cách tính, không coi tên cột giống nhau là đủ tương thích.

## 1. Ý định và điều kiện của người dùng

- Đồ án môn IDS; repo phát triển từ ý tưởng Think Fast: ML IDS tầng 1 và LLM reasoning tầng 2 tại gateway.
- Việc đã yêu cầu: đọc repo và lưu một file MD để các phiên sau tiết kiệm token.
- Mục tiêu tiếp theo: tìm cách demo thực tế với **1 ESP32 + PC hiện tại + 1 laptop**; được dùng thêm Docker/VM tùy ý.
- Demo phải thể hiện rõ ESP32 làm gì và các mô hình đã train hoạt động ra sao. Chưa có yêu cầu nạp firmware, cài môi trường hay triển khai demo trong phiên khảo sát này.
- Chưa biết dòng ESP32, cảm biến/LED ngoài, router/AP, card mạng, hệ điều hành laptop và khả năng bố trí đường đi traffic. Không mặc định đã có các phần cứng này.
- Workspace: `E:\Downloads\iot\iot-ids-reasoning`; shell PowerShell trên Windows.

## 2. Hiện trạng quan trọng nhất

**Repo hiện là pipeline phân loại flow từ CSV và reasoning, chưa phải IDS bắt traffic trực tiếp.**

- Có code train/evaluate 6 model: RandomForest, DecisionTree, KNN, CNN, LSTM, CNN_LSTM.
- Có báo cáo/metadata, prediction CSV, confusion matrix và metric cho cả 6 model.
- **Trọng số có thật trong checkout này: chỉ `models/RandomForest/RandomForest.joblib`**, 6.121.252 byte. Không thấy `.joblib`/`.pt` khác kể cả archive/experiments.
- SHA-256 RF đã tính ở phiên khảo sát: `e7f31493831db123e8ae9e4c1f09b6ebc687c1bad5e81d7d5e01e47e7144d269`.
- Các file trọng số bị `.gitignore` loại; có metadata không đồng nghĩa có model để chạy. Muốn demo đủ 6 model nên tìm lại artifact gốc và kiểm tra checksum trước; train lại là thí nghiệm mới, không đảm bảo tái tạo đúng binary đã khóa.
- `dataset/processed/iotid20/` hiện có ZIP 29.981.146 byte, `report.json`, `statistics.json`; chưa có CSV giải nén. ZIP chứa `IoTID20-79-feat/{train,validation,test}.csv`.
- Không thấy firmware ESP32, dịch vụ MQTT/HTTP cho thiết bị, packet capture, PCAP-to-flow extractor, dashboard live hoặc Docker deployment trong code khảo sát.
- `MitigationDispatcher` chỉ append action vào list trong RAM; **chưa chặn IP, áp firewall hay điều khiển ESP32**.

## 3. Dataset và hợp đồng đầu vào ML

- Dataset: IoTID20, phiên bản nội bộ `iotid20-full79-float32-grouped-v1`.
- Target `Cat`, 5 lớp: `Normal`, `DoS`, `Mirai`, `Scan`, `MITM ARP Spoofing`.
- 79 traffic feature, thứ tự chuẩn ở `configs/iotid20.json`; lúc inference ưu tiên `bundle["features"]` và `model.classes_`, không tự đoán thứ tự.
- Mỗi CSV: `row_id` + 79 feature + `Cat`; `row_id` là chỉ số dòng dữ liệu raw tính từ 0, không phải feature.
- Loại khỏi input: `Flow_ID`, `Src_IP`, `Dst_IP`, `Timestamp`, `Label`, `Cat`, `Sub_Cat`.
- Vẫn dùng port/protocol, duration, số packet/byte hai chiều, packet length, IAT, TCP flags/window, active/idle, bulk/subflow statistics. IP có thể giữ ở metadata phục vụ UI/truy vết, không đưa vào vector model.
- Bỏ record trùng toàn bộ raw; giá trị feature thiếu/không phải số/inf/vượt float32 thay bằng 0; chuyển float32; gom vector 79 feature giống nhau vào cùng split, kể cả nhóm có nhãn xung đột.
- Split seed 42, mục tiêu 80/10/10; **369.554 train / 46.195 validation / 46.194 test**. CSV giữ thứ tự raw; training tự shuffle khi cần.
- Không trùng nhóm feature float32 giữa split theo audit đã lưu; **không phải split độc lập theo capture/session/thiết bị**, không loại được mọi leakage/domain shortcut.
- Test đã được xem ở các vòng phát triển trước; không gọi là pristine holdout.
- Preprocessing inference phải khớp train: đúng tên/thứ tự/đơn vị/chiều flow/timeout/định nghĩa thống kê. Không tự lấp 0 cho feature chưa biết cách tính để giả làm extractor tương thích.
- Đầu vào public loader là feature thô đã làm sạch. Scaler của KNN/neural được đóng gói bên trong; không scale hai lần.

## 4. Model và chất lượng đã ghi nhận

Nguồn: `evaluation/baselines_summary.csv`, `reports/retraining_audit.md`, metadata từng model. Đây là **kết quả offline trên IoTID20**, chưa phải kết quả traffic ESP32.

| Model | Test accuracy | Test macro-F1 | Artifact tại máy này |
|---|---:|---:|---|
| RandomForest | 98,55% | 97,57% | Có |
| DecisionTree | 97,35% | 95,53% | Thiếu |
| KNN | 93,35% | 89,39% | Thiếu |
| CNN | 91,59% | 85,81% | Thiếu |
| LSTM | 90,75% | 82,89% | Thiếu |
| CNN_LSTM | 91,03% | 82,89% | Thiếu |

- RF hiện tại: 100 cây, unlimited depth, min leaf 2, `max_features=None`, `class_weight=None`, bootstrap, seed 42, n_jobs 4. Tránh nhầm với RF cũ depth 20/balanced/sqrt.
- DT: Gini, depth 20, min leaf 2, balanced. KNN: k=5, distance weighting, brute-force + StandardScaler.
- CNN: Conv1D 16/32, kernel 3, pooling, dense 64, dropout 0.2; signed_log1p + StandardScaler.
- LSTM: hidden 32, flatten mọi hidden state, dense 32; StandardScaler. CNN_LSTM thêm Conv1D/pooling phía trước, readout flatten; StandardScaler.
- **LSTM xử lý chuỗi vị trí feature trong một flow (`[flow,79,1]`), không phải chuỗi flow theo thời gian.**
- Neural yếu ở MITM: F1 khoảng 0,41–0,55; RF khoảng 0,93. Không nói mọi model đều tốt ở mọi lớp.
- Latency trong bảng evaluation là thời gian batch chia số mẫu, không phải độ trễ single-flow hoặc end-to-end.
- Sáu baseline có khóa `configs/baselines.lock.json`; config có `configs/model_configs.lock.json`. Không ghi đè/tháo khóa để thử demo. Dùng output experiment riêng khi cần.
- `models/*/previous_v1/` là lịch sử; `reports/configuration_audit.*` là audit cũ. Nguồn kết luận mới hơn là `reports/retraining_audit.*`.
- Một số README dataset còn câu cảnh báo model chưa retrain; đối chiếu metadata/audit mới thay vì lấy câu đó làm hiện trạng.

## 5. Luồng chạy và các điểm nối code

```text
CSV flow → vector 79 feature → bundle.predict_proba
  → nhãn argmax, attack_score = 1 - P(Normal)
  → score < 0.70: trả kết quả, không gọi LLM
  → score >= 0.70: telemetry máy chạy IDS + context theo nhãn ML
      → prompt + SHA-256 → MockLLM hoặc API LLM
      → confidence >= 0.60: accepted, ghi mitigation vào RAM
      → ghi latency/energy và trạng thái đạt constraint
```

- `scripts/ids_models/runtime.py::load_bundle(path)`: joblib cho sklearn; `.pt` qua `NeuralPredictor` dựng model/scaler từ checkpoint, CPU.
- `reasoning/integrations/iotid20.py`: mapping 6 model, loader, đọc CSV, context 5 lớp, identity normalizer, tự giải nén **test.csv** nếu thiếu.
- `reasoning/detector.py::MLBasedIDS.detect`: interface `predict_proba/classes_`; nhãn argmax và attack score là hai đại lượng riêng.
- `reasoning/pipeline.py::SemanticIDSPipeline.process`: xử lý từng vector, hiện đồng bộ; `process_stream` lặp và gom list.
- `reasoning/prompt.py`: prompt chứa 5 telemetry chuẩn hóa (CPU, memory, latency, energy, anomaly) + mô tả nhãn IDS. **Không gửi toàn bộ 79 feature, packet evidence hay trạng thái ESP32**. LLM có thể bị phụ thuộc nhãn ML đã gợi ý.
- Prompt có SHA-256 kiểm tra nội dung; không phải chữ ký mật mã xác thực nguồn. Chế độ few-shot hiện chủ yếu đổi câu instruction, không thấy chèn ví dụ trong `build_prompt`.
- `reasoning/telemetry.py`: psutil của **máy chạy pipeline**, không phải ESP32. CPU sampling mặc định block 0,1 s; memory mặc định RSS process. Energy là ước lượng công suất, không wattmeter.
- `configs/reasoning.json`: tau_alert 0.70, gamma_min 0.60, latency budget 1,5 s, energy budget 100 J, prompt 1.200 byte; cấu hình endpoint/model có sẵn nhưng chưa xác minh còn hoạt động.
- Acceptance chỉ theo confidence; constraint latency/energy được kiểm tra sau dispatch, không ngăn dispatch. Không kiểm tra đầy đủ sự nhất quán label/severity.
- `reasoning/llm_client.py`: MockLLM offline và OpenAI-compatible live. Mock không chứng minh chất lượng reasoning.

Ví dụ API inference (chưa chạy lại ở phiên khảo sát):

```python
from scripts.ids_models.runtime import load_bundle
bundle = load_bundle("models/RandomForest/RandomForest.joblib")
x = flows[bundle["features"]].astype("float32")  # đã làm sạch đúng hợp đồng
p = bundle["model"].predict_proba(x)
classes = list(bundle["model"].classes_)
labels = [classes[i] for i in p.argmax(axis=1)]
attack_score = 1 - p[:, classes.index("Normal")]
```

## 6. Reasoning đã có bằng chứng gì?

- Full runs lưu ở `reports/reasoning/batch_full_deepinfra/` và `batch_full_minimax/`; tổng hợp `reports/reasoning/summary.md`.
- Cả hai dùng RF, cùng 46.194 flow test, RF đúng 45.525; 42.357 alert gọi LLM, tương đương 91,69%. Tỷ lệ cao vì test chứa nhiều attack, không đại diện lưu lượng thực.
- DeepInfra: accepted 86,69% alert; latency trung bình 2,13 s; 5,72% alert đạt 1,5 s.
- MiniMax: accepted 99,83%; trung bình 7,53 s; chỉ 1 alert đạt 1,5 s.
- **Accepted không phải accuracy/F1 LLM**, không chứng minh đã sửa lỗi RF. Cần đánh giá nhãn/severity theo rubric riêng.
- Kết quả là báo cáo nhập từ lần chạy trước, không được tái chạy trong phiên này. Không có JSONL checkpoint để resume trực tiếp.
- Link `demo/` trong `reports/README.md` không khớp thư mục hiện có; kết quả demo thực tế ở `reports/reasoning/demo/`.

## 7. Lệnh và môi trường để quay lại nhanh

Chạy từ gốc repo, sau khi xác nhận interpreter/dependencies tương thích:

```powershell
python scripts/reasoning/run.py --rows 8
python scripts/reasoning/run.py --rows 8 --model RandomForest
python -m pytest tests/test_reasoning.py -q
python -m unittest discover -s tests -v
```

- Lệnh run mặc định dùng ML thật + MockLLM trên CSV, **không phải live network**. `--live` chỉ đổi sang API LLM thật.
- Live đọc `THINKFAST_LLM_API_KEY` (fallback `OPENAI_API_KEY`), optional `THINKFAST_LLM_BASE_URL`, `THINKFAST_LLM_MODEL`; không lưu key vào repo.
- `requirements.txt` ghi môi trường Python 3.14, sklearn 1.9.1, numpy 2.5.4, torch 2.14.1+cpu cùng các pin khác. Đây là pin trong repo, chưa kiểm tra khả năng cài trên PC này. `requirements-reasoning.txt` thêm psutil/openai/numpy không pin.
- Chưa tạo `.venv`, cài dependency, giải nén dataset hay gọi API trong phiên khảo sát. Script run có lọc cảnh báo unpickle version; không coi im lặng là bằng chứng tương thích.
- `scripts/audit_baselines.py` kiểm tra checksum/metric/inference và ghi báo cáo; cần đủ artifacts + CSV. Không chạy chỉ để đọc ngữ cảnh, và không dùng `--seal` tùy tiện.
- Các entry point train/evaluate nằm trong `scripts/<Model>/`; logic chung ở `scripts/ids_models/`, RF còn dùng `scripts/RandomForest/common.py`.

## 8. Việc cần giải quyết khi chuyển sang demo thật

Đây là hướng khảo sát tiếp theo, **chưa phải topology đã chọn hay phương án đã kiểm thử**:

1. Xác định vai trò hữu ích của ESP32: thiết bị IoT thật cung cấp dịch vụ/telemetry hoặc điều khiển LED; người xem thấy hoạt động bình thường, ảnh hưởng khi có traffic thử nghiệm, và phục hồi. ML hiện chạy ở PC/gateway; chưa có bản port lên ESP32.
2. Xác định điểm capture nhìn thấy traffic hai chiều liên quan ESP32. Không mặc định một PC cùng Wi-Fi sẽ thấy mọi unicast giữa laptop và ESP32; Docker/VM cũng không tự giải quyết vị trí quan sát.
3. Làm rõ nguồn/định nghĩa extractor tạo feature IoTID20, đối chiếu công cụ dự kiến dùng về tên, đơn vị thời gian, forward/backward, flow timeout, packet/header length, flags và thống kê. Repo chưa cung cấp extractor để bảo đảm việc này.
4. Thu traffic benign của ESP32 trước, đo false positive với RF; sau đó thử kịch bản Scan/DoS có kiểm soát trong lab. Chưa cam kết model sẽ nhận đúng lớp; khác thiết bị/giao thức có thể tạo domain shift. Nhãn Mirai không được suy ra chỉ từ việc tạo flood; nhãn MITM trong dataset không chứng minh model quan sát trực tiếp ARP.
5. Tìm lại 5 artifact còn thiếu nếu muốn chạy so sánh cả 6 model trên cùng traffic. Hiển thị model/checksum, flow ID/thời gian/IP metadata, prediction/probability, ground truth theo kịch bản và kết quả sai, không chỉ chọn mẫu đúng.
6. Tách bằng chứng: replay CSV chứng minh nạp/inference và tái lập baseline; flow bắt từ ESP32 mới chứng minh demo live. Không gắn nhãn live cho kết quả CSV phát lại.
7. Đo end-to-end gồm chờ đóng flow, extract, ML, queue và LLM; pipeline hiện đồng bộ nên cần xem xét hàng đợi/rate limit nếu tích hợp LLM. ML alert nên có số đo riêng với reasoning.
8. Nếu có mitigation thật, cần lớp thực thi và kiểm chứng tác động/phục hồi; code hiện chỉ ghi đề xuất. Nếu cần thêm dữ liệu lab để thích nghi model, lưu dataset/model phiên bản riêng, chia session độc lập và giữ nguyên baseline đã khóa.

Tiêu chí để nói demo thành công: ESP32 có chức năng nhìn thấy được; traffic của nó được bắt và truy vết đến vector/model thật; có benign lẫn attack thử nghiệm với nhãn rõ; báo cáo precision/recall hoặc confusion matrix, false positive và latency trên dữ liệu lab; phân biệt kết quả quan sát với phần mô phỏng/ước lượng.

## 9. Quy tắc sử dụng bản ghi này

- Phiên sau dùng file này làm ngữ cảnh nền; không đọc lại hàng loạt prediction CSV, JSON full run hoặc toàn bộ README.
- Khi cần sửa code, chỉ mở module tương ứng ở mục 5 và test liên quan. Khi repo/artifact thay đổi, xác minh phần bị ảnh hưởng và cập nhật file này.
- Không tự retrain, thay baseline hoặc tuyên bố cả 6 model chạy được vì có báo cáo.
- Chưa có kết luận thực nghiệm về ESP32. Bước tiếp theo là khảo sát topology + feature extraction + thử benign RF, trước khi hứa chất lượng demo.

## 10. ESP32 demo (2026-11-21)

- Windows nhận CP210x USB-UART tại COM3; esptool xác nhận ESP32-D0WD-V3 revision 3.1, MAC 68:fe:71:87:81:18.
- Arduino ESP32 core 3.3.5 có sẵn. Cấu hình build: esp32:esp32:esp32doit-devkit-v1.
- Firmware: firmware/esp32_demo/esp32_demo.ino. Tạo AP IoT-IDS-ESP32 (password iotdemo32), HTTP http://192.168.4.1 và /telemetry; serial 115200 baud.
- Telemetry là uptime, free heap, HTTP request count và số client thật. Firmware chưa tích hợp ML hoặc capture/extract 79 feature; không xem đây là IDS live hoàn chỉnh.
- Khi nạp phải đóng Serial Monitor đang giữ COM3. Phiên này chỉ dừng serial-monitor.exe, không đóng Arduino IDE.
- Kết quả: build thành công (931355 byte flash, 45640 byte RAM tĩnh), upload COM3 thành công và hash verified. Serial xác nhận READY và telemetry định kỳ.
- PC đã kết nối AP, GET / trả HTTP 200; GET /telemetry trả JSON thật (clients=1, free_heap=229128, uptime_ms=7960 tại lần kiểm tra).
- Lưu ý pyserial: đặt DTR=False và nhả RTS=False trước khi đóng cổng; trạng thái đường điều khiển sau đọc serial ban đầu đã khiến AP không khả dụng. Reset với RTS rồi nhả đã khôi phục, HTTP được xác minh sau đó.

## 11. Demo RandomForest offline đã chạy (2026-11-21)

- Lệnh tái chạy: python scripts/reasoning/demo_offline.py.
- Môi trường có sẵn: Python 3.13, sklearn 1.9.1, numpy 2.2.6. Đã nạp bundle thật; thứ tự 79 feature được đối chiếu với model.feature_names_in_.
- Đã giải nén test.csv bằng loader có sẵn, inference toàn bộ 46194 mẫu: đúng 45525, sai 669; accuracy 0.985518, macro-F1 0.975676, khớp baseline đã lưu.
- Output riêng: reports/reasoning/offline_walkthrough/results.json và predictions.csv. Không sửa trọng số/baseline.
- Demo chạy pipeline cho mẫu đầu tiên của mỗi lớp theo nhãn thật và mẫu sai đầu tiên, không chọn mẫu theo việc dự đoán đúng. Mẫu sai row_id=214: Scan dự đoán Mirai, attack_score khoảng 0.764.
- Tầng 2 dùng MockLLM, không gọi API thật; trả đề xuất định sẵn theo nhãn ML, không chứng minh khả năng reasoning/sửa sai. Không thực thi chặn. Dữ liệu demo là CSV IoTID20, không phải traffic ESP32.

## 12. Thu traffic ESP32 bình thường — đã thực hiện 2026-11-21

### Thiết lập và nguồn bằng chứng

- PC Windows → card Realtek 8852BE Wi-Fi → AP ESP32. IP quan sát trong PCAP: PC `192.168.4.2`, ESP32 `192.168.4.1:80`.
- Wireshark/dumpcap/tshark và Npcap đã có sẵn, không phải cài mới. Interface GUID: `182258BD-2753-4990-846C-BF2FD786C1F5`.
- Script mới: `scripts/demo/capture_benign.py`. Gửi tuần tự 20 GET `/telemetry`, mục tiêu 1 request/giây, timeout mỗi request 3 giây. Không chạy attack.
- Capture có bộ lọc `host 192.168.4.1 and tcp port 80`, đặt thời gian bắt 28 giây. Khoảng từ gói đầu đến gói cuối là 18,9700451 giây; đây không phải toàn bộ thời gian chạy script.
- Thời điểm gói đầu/cuối theo giờ Việt Nam: 19:05:43–19:06:02 ngày 2026-11-21.

### Số liệu đo thật

| Chỉ số | Kết quả |
|---|---:|
| HTTP thành công trong script | 20/20 (100%) |
| GET / HTTP 200 nhìn thấy trong PCAP | 20 / 20 |
| Tổng gói tin | 206 |
| PC → ESP32 | 106 |
| ESP32 → PC | 100 |
| TCP stream theo tshark | 20 |
| Gói bị drop theo dumpcap | 0 |
| Thời gian HTTP trung bình | 19,8058 ms |
| Thời gian HTTP lớn nhất | 66,6391 ms |
| Số client ESP32 đầu/cuối | 1 / 1 |
| Uptime đầu/cuối | 1.076.241 / 1.095.194 ms |
| Bộ đếm HTTP ESP32 đầu/cuối | 148 / 167 |
| Free heap đầu/cuối | 228.356 / 225.252 byte |

- Latency đo ở PC, bao gồm yêu cầu HTTP, nhận và parse JSON; không phải latency ML/LLM/IDS. Hai giá trị free heap không đủ để kết luận rò rỉ bộ nhớ.
- Bộ đếm request là tích lũy từ lúc board chạy, không bắt đầu tại 0 cho mỗi phiên. 20 phản hồi có bộ đếm từ 148 đến 167.
- “Benign” là nhãn theo kịch bản do ta tạo, chưa phải dự đoán của RF.
- TCP stream của tshark dùng để truy vết kết nối, không mặc định bằng flow do extractor training tạo ra.

### File và cách chạy lại

Thư mục bằng chứng: `reports/esp32/benign_20261121T120541Z/`:

- `traffic.pcapng`: gói mạng thật, mở bằng Wireshark.
- `packets.tsv`: từng gói với timestamp, hai IP/port, TCP stream, flags và HTTP.
- `requests.json`: kết quả và telemetry của từng yêu cầu HTTP.
- `summary.json`: các số liệu tổng hợp ở trên.
- `capture.log`: log dumpcap, xác nhận 206 gói và 0 drop.

SHA-256 PCAP: `7608d7220cf668cb179df1e8c2c2be80e403c5e32c9ead3c379a89f69b35806b`.

Chạy từ gốc repo khi PC đang nối AP ESP32:

```powershell
python scripts/demo/capture_benign.py --interface '\Device\NPF_{182258BD-2753-4990-846C-BF2FD786C1F5}'
```

Mỗi lần tạo thư mục có timestamp mới. Nếu đổi máy/card mạng, lấy interface bằng `C:\Program Files\Wireshark\dumpcap.exe -D`. Các client HTTP khác có thể cùng xuất hiện trong bộ lọc; đối chiếu requests.json với packets.tsv trước khi gán mọi gói cho script.

### Đã chứng minh và chưa chứng minh

**Đã chứng minh:** ESP32 chạy dịch vụ thật; PC giao tiếp thành công; vị trí capture nhìn thấy cả request lẫn response; có dữ liệu gốc truy vết được. PC + ESP32 đủ cho bước này.

**Chưa chứng minh:** RF nhận diện traffic ESP32; false positive trên benign; phát hiện Scan/DoS; LLM reasoning thật; mitigation thật. Chưa tạo CSV 79 feature từ PCAP này và chưa đưa nó vào RF.

### Công việc tiếp theo cụ thể

1. Xác minh extractor/version và quy tắc tạo feature của IoTID20. Nguồn upstream đã xem: [CICFlowMeter](https://github.com/ahlashkari/CICFlowMeter) tự mô tả là V4.0 và công cụ tạo flow hai chiều; điều này chưa chứng minh nó khớp bản tạo IoTID20.
2. Đối chiếu đủ 79 feature trong bundle: đơn vị duration/IAT, độ dài payload/header, hướng flow, điều kiện đóng/timeout, độ lệch chuẩn, active/idle, bulk/subflow và TCP window/flags. Ghi lại version/commit và tham số extractor.
3. Dùng PCAP benign vừa lưu để kiểm tra flow có request/response đầy đủ và các đặc trưng kiểm tra tay được. Không thêm cột 0 để che feature chưa triển khai.
4. Chỉ sau khi xác lập tương thích mới inference RF trên lab; báo cáo mọi dự đoán và tỷ lệ cảnh báo nhầm, kể cả khi kết quả kém. Sau đó mới mở rộng kịch bản thử nghiệm giới hạn trong lab.

Không retrain, không thay baseline trong phiên này. Mục 12 hoàn thành bước capture benign, không tuyên bố hoàn thành toàn bộ IDS live.

## 13. Kiểm tra extractor trên PCAP thật (2026-11-21)

### Kết luận hiện tại

**Đã trích thử 20 flow từ PCAP ESP32, nhưng từ chối dùng đầu ra này cho baseline RF.** Có sai lệch đo được, không chỉ thiếu tài liệu. Chưa inference trên traffic lab; chưa có tỷ lệ báo động nhầm. Không thay model và không retrain.

### Nguồn và môi trường đã kiểm tra

- [Trang chính thức của tác giả IoTID20](https://sites.google.com/view/iot-network-intrusion-dataset/home): có mô tả nguồn dataset và bài báo DOI 10.1007/978-3-030-47358-7_52. Trang đã đọc chưa nêu đầy đủ extractor commit/version và tham số để tái tạo. Không suy diễn rằng bản mới nhất tương thích.
- [CICFlowMeter Java upstream](https://github.com/ahlashkari/CICFlowMeter), commit đã checkout: `98a5ebad0df579cc8b43eedd3421b3ae87699901`, build.gradle khai báo 4.0. Đã đọc source; chưa build/chạy Java extractor. Bản checkout nằm trong thư mục TEMP `iot-ids-cicflowmeter-audit` (không phải artifact bền vững trong repo).
- [Python CICFlowMeter](https://github.com/hieulw/cicflowmeter), package PyPI `cicflowmeter==0.5.0`, đã cài trong `.venv-flow`, độc lập với môi trường sklearn. Môi trường này bị loại khỏi git bằng `.git/info/exclude`.
- Khóa dependency tại `reports/esp32/extractor_audit/requirements.lock.txt`; SHA-256 các file Python của package đã ghi trong `audit.json`.
- CLI package gặp lỗi truyền positional argument (`bool` vào fields.split). Script audit dùng FlowSession + PcapReader đồng bộ, không sửa công thức của package và không dùng background GC theo đồng hồ thực cho PCAP cũ.

### Số liệu đối chiếu độc lập với tshark

| Kiểm tra | Kết quả |
|---|---:|
| Flow CSV candidate | 20 |
| Cột model có tên tương ứng sau chuẩn hóa chữ/dấu | 78/79 |
| Tên chưa khớp | CWE_Flag_Count (candidate có cwr_flag_count) |
| Số gói thật trong PCAP | 206 |
| Tổng gói candidate báo | 226 |
| Flow bị lệch số gói | 20/20 |

Không coi 78 tên tương ứng là 78 feature đã đúng ngữ nghĩa. Không tự ánh xạ CWE sang CWR: candidate gán `cwr_flag_count` bằng `fwd_urg_flags`, không phải đếm bit CWR đúng nghĩa.

Ví dụ flow cổng PC **63341** → ESP32:80:

| Đại lượng | tshark/PCAP | Python candidate |
|---|---:|---:|
| Gói forward | 5 | 6 |
| Gói backward | 5 | 5 |
| TCP payload forward | 124 byte | totlen_fwd_pkts = 472 |
| Toàn bộ frame forward | 406 byte | 472 (thêm gói đầu 66 byte) |
| Tổng TCP header forward | 112 byte | fwd_header_len = 120 |
| Duration | khoảng 0,016211 giây | 0,0162108 giây |

Các sai lệch được truy về mã nguồn:

1. `Flow.__init__` đã thêm packet đầu; `FlowSession.process` tiếp tục add_packet cho cùng packet. Mỗi flow trong PCAP này bị cộng thêm một gói forward. Tổng tăng đúng 20 gói.
2. Python `features/packet_length.py` dùng `len(packet)`; Java IPv4 PacketReader dùng TCP payload length. Tên “packet length” không có cùng định nghĩa ở hai implementation.
3. Python header thống kê từ IP IHL; Java PacketReader dùng TCP header length. Sai lệch không thể sửa chỉ bằng đổi tên cột.
4. Python duration/IAT dùng giây. Java IPv4 PacketReader dùng timestampInMicros; BasicFlow xuất duration/IAT theo microsecond. Không khẳng định đây là bằng chứng đủ về bản gốc IoTID20.
5. Python variance dùng numpy.var mặc định; Java dùng SummaryStatistics. Cần đối chiếu mẫu số thống kê, không chỉ đơn vị.
6. Python đặt các subflow feature bằng tổng packet/byte; Java có logic subflow riêng. Python gán CWR từ URG như trên. Các nhóm này chưa được chấp nhận.
7. Python constants EXPIRED_UPDATE=240 giây; Java Cmd flowTimeout=120000000 microsecond và activityTimeout=5000000 microsecond. Cần đối chiếu cả cách đóng flow, FIN/RST và flush cuối file, không chỉ giá trị timeout.

### Artifact và cách tái lập

- `scripts/demo/audit_extractor.py`: trích candidate bằng package rồi so với tshark; kiểm tra regression rằng PCAP có 206 gói nhưng candidate có 226 và 20 flow lệch. Đây là kiểm tra tái hiện lỗi, không phải pass tương thích.
- `reports/esp32/extractor_audit/candidate_flows.csv`: dữ liệu THỬ NGHIỆM, không đưa trực tiếp vào RF.
- `feature_mapping.json`: đối chiếu cả 79 tên feature, trạng thái name-match-only hoặc missing-name.
- `audit.json`: quyết định REJECT_FOR_BASELINE_INFERENCE, hash, version, đối chiếu từng flow và inference_performed=false.
- `requirements.lock.txt`: dependency của môi trường thử extractor.

```powershell
.\.venv-flow\Scripts\python.exe scripts/demo/audit_extractor.py
```

Đã chạy lại thành công; script xác nhận đầy đủ sai lệch nêu trên. Không có feature nào được lấp 0 để ép đủ input model.

### Bước tiếp theo sau audit

Ưu tiên chạy bản Java upstream được ghim commit như một candidate thứ hai, tạo phép thử đơn giản kiểm tra đếm gói/payload/header/thời gian và đối chiếu các nhóm còn lại. Đồng thời tìm bằng chứng về build tạo IoTID20 hoặc cặp PCAP–CSV gốc để kiểm tra tái tạo. Sửa vài lỗi của Python hiện tại chưa đủ để tuyên bố tương thích 79 feature. Nếu không lấy được hợp đồng gốc, phải ghi rõ giới hạn và lựa chọn thí nghiệm mới theo extractor cố định; không thay baseline cũ một cách âm thầm.
