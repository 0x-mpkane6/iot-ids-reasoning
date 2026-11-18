# Reasoning layer batch eval — deepseek-ai/DeepSeek-V4.1-Flash-1017

Endpoint `https://api.deepinfra.com/v1/openai` · sample `all` · n=46194 · elapsed 9046s

| class | n | RF✓ | alert | LLM ok | err | accept | avg conf | avg T_t(s) | severity |
|---|---|---|---|---|---|---|---|---|---|
| Normal | 3860 | 3802 | 40 | 40 | 0 | 40 | 0.839 | 2.2 | {'Warning': 10, 'Critical': 30} |
| DoS | 5939 | 5934 | 5939 | 5939 | 0 | 1034 | 0.869 | 2.0 | {'Critical': 831, 'Warning': 203} |
| Mirai | 28135 | 27984 | 28129 | 28129 | 0 | 27489 | 0.777 | 2.3 | {'Critical': 26496, 'Warning': 993} |
| Scan | 5674 | 5393 | 5670 | 5670 | 0 | 5658 | 0.832 | 1.9 | {'Warning': 5400, 'Critical': 258} |
| MITM ARP Spoofing | 2586 | 2412 | 2579 | 2579 | 0 | 2499 | 0.888 | 1.8 | {'Critical': 2437, 'Warning': 62} |

Note: T_t > 1.5 s is remote-LLM latency (eq.30). 'alert' = rows with s_t >= tau_alert that invoke the LLM; benign rows are filtered by the IDS first.
