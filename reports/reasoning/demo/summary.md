# Reasoning layer — live results

Endpoint `http://14.225.220.227:20128/v1` · models ['ds-flash', 'gemini-flash-high'] · mode `cot`

| true | row | RF | s_t | trig | model | LLM label | conf | sev | acc | T_t(s) |
|---|---|---|---|---|---|---|---|---|---|---|
| Normal | 128 | Normal | 0.0 | N | - |  |  |  |  |  |
| DoS | 38 | DoS | 1.0 | Y | ds-flash | DoS | 0.74 | Warning | True | 10.6 |
| DoS | 38 | DoS | 1.0 | Y | gemini-flash-high | Denial-of-Service (Transport/Network Layer) | 0.88 | Warning | True | 12.5 |
| Mirai | 3 | Mirai | 1.0 | Y | ds-flash | Mirai IoT botnet activity (probable scan or early-stage command-and-control task) | 0.88 | Warning | True | 8.1 |
| Mirai | 3 | Mirai | 1.0 | Y | gemini-flash-high | Mirai Botnet (C2 Beaconing / Reconnaissance) | 0.95 | Critical | True | 9.3 |
| Scan | 45 | Scan | 1.0 | Y | ds-flash | Network/port scanning reconnaissance | 0.98 | Warning | True | 13.0 |
| Scan | 45 | Scan | 1.0 | Y | gemini-flash-high | Port Scan Reconnaissance | 0.95 | Warning | True | 31.2 |
| MITM ARP Spoofing | 552 | MITM ARP Spoofing | 0.9817 | Y | ds-flash | MITM ARP Spoofing | 0.97 | Critical | True | 12.7 |
| MITM ARP Spoofing | 552 | MITM ARP Spoofing | 0.9817 | Y | gemini-flash-high | MITM ARP Spoofing | 0.98 | Critical | True | 10.6 |

Note: T_t > 1.5 s is remote-LLM latency (eq.30), not a pipeline defect; CPU/energy telemetry is near-idle on single-row inference.
