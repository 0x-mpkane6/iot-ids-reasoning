from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from ..context import AttackContext
from ..features import Normalizer


_CONTEXTS: dict[str, AttackContext] = {
    "normal": AttackContext(
        label="Normal",
        description="Benign IoT traffic consistent with the learned baseline.",
        default_mitigations=(),
    ),
    "dos": AttackContext(
        label="DoS",
        description=("Denial-of-Service: a source floods the IoT device/gateway "
                     "to exhaust CPU, sockets or bandwidth."),
        default_mitigations=("Enable SYN cookies", "Apply rate-limiting",
                             "Block the offending IP address"),
    ),
    "mirai": AttackContext(
        label="Mirai",
        description=("Mirai IoT botnet: compromised devices (often weak/default "
                     "credentials) generate coordinated floods or scanning under "
                     "command-and-control."),
        default_mitigations=("Quarantine/isolate the infected device",
                             "Block command-and-control (C2) traffic",
                             "Reset default credentials and update firmware",
                             "Apply egress filtering on the gateway"),
    ),
    "scan": AttackContext(
        label="Scan",
        description=("Network/port scanning reconnaissance: abnormal connection "
                     "surges and sequential port probing to map exposed services."),
        default_mitigations=("Apply dynamic firewall rules",
                             "Enable scan-throttling",
                             "Close unused ports and disable unused services"),
    ),
    "mitm arp spoofing": AttackContext(
        label="MITM ARP Spoofing",
        description=("ARP spoofing man-in-the-middle: forged ARP replies poison "
                     "the cache to intercept or alter LAN traffic."),
        default_mitigations=("Enable Dynamic ARP Inspection (DAI)",
                             "Pin static ARP entries for critical hosts",
                             "Enable switch port security",
                             "Alert on duplicate MAC/IP bindings"),
    ),
}


def describe(label: str) -> AttackContext:
    key = label.strip().lower()
    if key in _CONTEXTS:
        return _CONTEXTS[key]
    return AttackContext(
        label=label,
        description=f"Unrecognized IoTID20 anomaly '{label}'. Investigate manually.",
        default_mitigations=("Isolate the host", "Escalate for human review"),
    )


def identity_normalizer(n_features: int) -> Normalizer:
    return Normalizer(mu=np.zeros(n_features), sigma=np.ones(n_features))


def load_bundle(bundle_path: str | Path):
    import joblib

    bundle = joblib.load(Path(bundle_path))
    required = {"model", "features", "target", "classes"}
    missing = required - set(bundle)
    if missing:
        raise ValueError(f"not a reference RF bundle; missing keys: {sorted(missing)}")
    return bundle


def read_rows(csv_path: str | Path, features: list[str], limit: int = 10,
              offset: int = 0) -> list[tuple[np.ndarray, str, str]]:
    rows: list[tuple[np.ndarray, str, str]] = []
    with Path(csv_path).open(newline="") as handle:
        reader = csv.DictReader(handle)
        for i, record in enumerate(reader):
            if i < offset:
                continue
            if len(rows) >= limit:
                break
            vec = np.array([float(record[f]) for f in features], dtype="float32")
            rows.append((vec, record.get("Cat", "?"), record.get("row_id", str(i))))
    return rows
