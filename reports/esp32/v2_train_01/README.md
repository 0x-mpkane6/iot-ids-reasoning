# Excluded diagnostic capture

This run used an earlier short flow-close deadline and exposed premature TCP
stream fragmentation while tshark output was queued. It is retained as failure
evidence, not accepted training, validation or test data.

The v2 experiment uses `v2_train_02` and `v2_train_03` after the receipt-clock,
queue-drain lifecycle correction. `lab_rf_v2.py` rejects this diagnostic run.
See [the corrected contract](../../../scripts/demo/flow_features_v2.md) and
[the split plan](../v2_experiment_plan.json).
