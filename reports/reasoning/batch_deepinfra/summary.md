# Reasoning layer batch eval — deepseek-ai/DeepSeek-V4.1-Flash-1017

Endpoint `https://api.deepinfra.com/v1/openai` · sample `balanced` · n=1000 · elapsed 294s

| class | n | RF✓ | alert | LLM ok | err | accept | avg conf | avg T_t(s) | severity |
|---|---|---|---|---|---|---|---|---|---|
| Normal | 200 | 197 | 2 | 2 | 0 | 2 | 0.81 | 5.5 | {'Critical': 1, 'Warning': 1} |
| DoS | 200 | 200 | 200 | 200 | 0 | 25 | 0.9 | 1.7 | {'Critical': 25} |
| Mirai | 200 | 199 | 200 | 200 | 0 | 191 | 0.773 | 2.1 | {'Critical': 182, 'Warning': 9} |
| Scan | 200 | 187 | 200 | 200 | 0 | 200 | 0.823 | 1.7 | {'Warning': 189, 'Critical': 11} |
| MITM ARP Spoofing | 200 | 188 | 200 | 200 | 0 | 179 | 0.885 | 1.7 | {'Critical': 173, 'Warning': 6} |

Note: T_t > 1.5 s is remote-LLM latency (eq.30). 'alert' = rows with s_t >= tau_alert that invoke the LLM; benign rows are filtered by the IDS first.
