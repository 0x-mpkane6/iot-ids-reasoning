# Extended ESP32 lab contract v2

`lab_context_v2.py` preserves all v1 context values and adds five features:

| Feature | Definition at the last observed packet of the flow |
|---|---|
| `Long_Connections` | Initial SYN streams in the last 10 seconds, grouped by source and destination IP |
| `Long_Unanswered_Ports` | Distinct destination ports in that window for which no SYN-ACK has yet been observed |
| `Long_Answered_Ports` | Distinct destination ports whose connections have an observed SYN-ACK |
| `Current_SynAck` | Whether the current connection has an observed backward SYN-ACK |
| `Current_Handshake` | Whether a subsequent forward ACK without SYN/RST has been observed |

Counts do not use scenario, source/destination port values as classifier inputs,
absolute time, or future packets. SYN retransmissions count once. An unanswered
connection is an observation, not proof that a remote service is malicious or down.
Snapshots are copied numeric values, so later SYN-ACKs cannot retroactively change
an earlier feature row.

The v2 RF selects these five features plus `Tot_Fwd_Pkts`, `Tot_Bwd_Pkts`,
`SYN_Flag_Cnt`, `ACK_Flag_Cnt` and `Fwd_Act_Data_Pkts`. The last feature indicates
application-bearing forward packets, not the content or length of telemetry.
All 79 original flow features + 3 v1 context + 5 v2 context (**87**) remain in
`features.csv`. The actual RF input has **10** elements, in bundle order.

## Flow closure correction

The reader thread queues tshark packet output. The inference loop must drain
that queue before checking idle expiration. Using packet timestamps for a short
deadline while that queue was backed up split streams in the rejected diagnostic
run `reports/esp32/v2_train_01`. The corrected code uses a monotonic receipt clock:

- After a RST or FINs from both endpoints, wait 250 ms after the most recent
  packet receipt, with the output queue empty.
- Otherwise retain the 2-second inactivity timeout.
- Capture EOF flushes remaining flows. The 120-second maximum flow policy is
  unchanged.

`flow_lifecycle.py` implements the readiness check. Model v2 records hashes of
both context modules, the base extractor and lifecycle module, plus the 250 ms
setting. Dataset loading rejects the diagnostic lifecycle and short sessions
with split TCP streams. Independent verification also asserts one row per TCP
stream for these bounded lab experiments and accounts for every captured frame.

## New scenarios

Firmware v3 accepts additional scenarios, only within the ESP32 AP subnet:

- `multiservice`: real HTTP telemetry across listening ports 18101–18104,
  labeled Normal.
- `healthcheck`: repeatedly connect and close one listening port, with no HTTP
  request, labeled Normal.
- `openscan`: connect and close multiple listening ports, labeled PortScan.
- `slow_scan`: probe closed/filtered ports with configurable pauses over 3 s,
  labeled PortScan.

Existing normal, bounded burst, unavailable-service retry and fast scan remain.
The lab phases wait 11 s between them to clear the 10-second window. This is an
explicit experimental control, not evidence about overlapping traffic. Legitimate
multi-service TCP-only health checks can resemble open-port scans; intent cannot
be inferred from these features alone. Scans slower than the context window,
other devices and real attack families remain outside the validated scope.
