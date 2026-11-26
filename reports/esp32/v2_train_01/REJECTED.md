# Diagnostic capture — excluded from all v2 training and evaluation

This run exposed premature flow closure: 250 ms expiration was checked using
packet timestamps while the reader queue still contained trailing TCP packets.
36 streams were split into 54 rows. It is retained as failure evidence only.
The corrected gateway drains the queue before expiring flows and measures the
grace period from the most recent receipt on a monotonic clock. The v2 dataset
loader requires that lifecycle and rejects this run. Recollected sessions are
`v2_train_02` and `v2_train_03`.
