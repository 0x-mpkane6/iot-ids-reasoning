# Reasoning layer — live results

Endpoint `http://14.225.220.227:20128/v1` · models ['gemini-flash-high'] · mode `cot`

| true | row | RF | s_t | trig | model | LLM label | conf | sev | acc | T_t(s) |
|---|---|---|---|---|---|---|---|---|---|---|
| Normal | 128 | Normal | 0.0 | N | - |  |  |  |  |  |
| Normal | 344 | Normal | 0.0 | N | - |  |  |  |  |  |
| Normal | 774 | Normal | 0.0 | N | - |  |  |  |  |  |
| Normal | 868 | Normal | 0.0 | N | - |  |  |  |  |  |
| Normal | 1079 | Normal | 0.0 | N | - |  |  |  |  |  |
| DoS | 38 | DoS | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| DoS | 141 | DoS | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| DoS | 181 | DoS | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| DoS | 231 | DoS | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| DoS | 270 | DoS | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Mirai | 3 | Mirai | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Mirai | 4 | Mirai | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Mirai | 6 | Mirai | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Mirai | 14 | Mirai | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Mirai | 29 | Mirai | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Scan | 45 | Scan | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Scan | 94 | Scan | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Scan | 214 | Mirai | 0.764 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Scan | 408 | Scan | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| Scan | 443 | Scan | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| MITM ARP Spoofing | 552 | MITM ARP Spoofing | 0.9817 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| MITM ARP Spoofing | 753 | MITM ARP Spoofing | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| MITM ARP Spoofing | 1017 | MITM ARP Spoofing | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| MITM ARP Spoofing | 1230 | Mirai | 0.991 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |
| MITM ARP Spoofing | 1249 | MITM ARP Spoofing | 1.0 | Y | gemini-flash-high | ERROR: Error code: 503 - {'error': {'message': '[openai-compatible- |  |  | False |  |

Note: T_t > 1.5 s is remote-LLM latency (eq.30), not a pipeline defect; CPU/energy telemetry is near-idle on single-row inference.
