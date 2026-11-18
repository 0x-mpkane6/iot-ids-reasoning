# Reasoning layer batch eval — mmg/MiniMax-M3.1-Flash

Endpoint `http://14.225.220.227:20128/v1` · sample `all` · n=46194 (resumed)

| class | n | RF✓ | alert | LLM ok | err | accept | avg conf | avg T_t(s) | severity |
|---|---|---|---|---|---|---|---|---|---|
| Normal | 3860 | 3802 | 40 | 40 | 0 | 40 | 0.913 | 8.2 | {'Warning': 15, 'Critical': 25} |
| DoS | 5939 | 5934 | 5939 | 5939 | 0 | 5887 | 0.866 | 6.8 | {'Warning': 3587, 'Normal': 548, 'Critical': 1752} |
| Mirai | 28135 | 27984 | 28129 | 28129 | 0 | 28113 | 0.895 | 7.9 | {'Warning': 18523, 'Critical': 9585, 'Normal': 5} |
| Scan | 5674 | 5393 | 5670 | 5670 | 0 | 5666 | 0.954 | 6.3 | {'Warning': 5252, 'Critical': 414} |
| MITM ARP Spoofing | 2586 | 2412 | 2579 | 2579 | 0 | 2578 | 0.932 | 8.2 | {'Critical': 1636, 'Warning': 942} |

Note: T_t > 1.5 s is remote-LLM latency (eq.30). 'alert' = rows with s_t >= tau_alert that invoke the LLM; benign rows are filtered by the IDS first.
