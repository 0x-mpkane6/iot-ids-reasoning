# Tầng suy luận LLM (LLM reasoning)

Bổ sung tầng suy luận ngữ nghĩa bằng LLM cho tầng IDS, theo Algorithm 1 của bài
"Think Fast: Real-Time IoT Intrusion Reasoning Using IDS and LLMs at the Edge
Gateway". Tầng này nhận nhãn dự đoán và `attack_score = 1 - P(Normal)` từ model
RandomForest hiện có, rồi chạy pipeline: thu telemetry, dựng prompt gọn (<= 1.2
kB) có ký hash toàn vẹn, gọi LLM để suy luận (zero-shot / few-shot / CoT), kiểm
tra ngưỡng tin cậy và phát sinh biện pháp giảm thiểu.

Phần IDS (train/evaluate RandomForest) không bị thay đổi. Tầng này là `extension`
mà README gốc đã nhắc tới ("đưa nhãn dự đoán và attack_score sang tầng alert/LLM").

## Chạy

Chạy từ gốc repo. Không cần tải dataset: dùng bundle và `test.csv` đã commit.

```bash
# Cài phụ thuộc riêng của tầng reasoning (không đụng requirements.txt của IDS)
pip install -r requirements-reasoning.txt

# Offline, dùng LLM giả lập (deterministic, không cần API key)
PYTHONPATH=. python scripts/reasoning/run.py --rows 6

# Chạy LLM thật qua endpoint OpenAI-compatible
export THINKFAST_LLM_API_KEY=sk-...
export THINKFAST_LLM_MODEL=qwen3.8-max           # tuỳ chọn
export THINKFAST_LLM_BASE_URL=https://home.ai-box.vn/v1   # tuỳ chọn
PYTHONPATH=. python scripts/reasoning/run.py --rows 6 --live

# Test
pip install pytest && PYTHONPATH=. pytest -q tests/test_reasoning.py
```

## Cấu hình

`configs/reasoning.json` giữ các hằng số đúng theo bài báo:

| Khóa | Ý nghĩa | Mặc định |
|---|---|---|
| `tau_alert` | Ngưỡng anomaly để gọi LLM | 0.70 |
| `gamma_min` | Sàn tin cậy, dưới mức này thì loại output (eq. 32) | 0.60 |
| `t_max_s` | Trần độ trễ end-to-end T_t (eq. 30) | 1.5 |
| `e_budget_j` | Ngân sách năng lượng mỗi chu kỳ (eq. 31) | 100 |
| `prompt_max_bytes` | Giới hạn kích thước prompt B_max (eq. 21) | 1200 |
| `baseline` | Vector dung lượng m-bar chuẩn hoá telemetry (eq. 17) | [100, 2048, 50, 300, 1] |
| `energy` | Mô hình công suất ước lượng (eq. 29) ~ Raspberry Pi 4 | idle 2.7W, max 6.4W |

## Ghi chú trung thực

- RF dùng feature thô (`scaling: none`), nên tầng này KHÔNG áp z-score lại; dùng
  identity normalizer để không phá model.
- Năng lượng là ƯỚC LƯỢNG từ CPU (mô hình công suất), không phải đo bằng wattmeter.
- Độ trễ T_t phụ thuộc tốc độ LLM: với LLM đặt xa/reasoning chậm, T_t có thể vượt
  1.5s — script in rõ `True/False` cho ràng buộc, không che.
- Telemetry khi chạy trên vài dòng tĩnh là near-idle; số CPU/energy chỉ có ý nghĩa
  khi có traffic tấn công thật trên gateway.
- `attack_score` chưa calibration; `confidence` của LLM không phải xác suất kiểm chứng.

## Tích hợp model khác

`reasoning/integrations/iotid20.py` ánh xạ 5 lớp IoTID20 (Normal, DoS, Mirai,
Scan, MITM ARP Spoofing) sang mô tả ngữ cảnh + biện pháp. Model khác chỉ cần lộ
`predict_proba` + `classes_` và một context resolver tương ứng.
