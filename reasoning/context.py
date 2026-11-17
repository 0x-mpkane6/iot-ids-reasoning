"""Context map R(y_t): predicted attack class -> textual descriptor (Section IV-D)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AttackContext:
    label: str
    description: str
    default_mitigations: tuple[str, ...]


_BRUTE_FORCE = AttackContext(
    label="brute force",
    description=(
        "Repeated login attempts over network protocols such as SSH or RDP, "
        "typically using dictionary-based or credential-stuffing attacks."
    ),
    default_mitigations=(
        "Block the offending IP address",
        "Apply rate limiting on authentication endpoints",
        "Enforce multi-factor authentication (MFA)",
    ),
)

_DOS = AttackContext(
    label="DoS",
    description=(
        "Denial-of-Service: a single source saturates system resources "
        "(CPU, memory, sockets) to exhaust availability."
    ),
    default_mitigations=(
        "Enable SYN cookies",
        "Apply WAF rate-limiting",
        "Block the offending IP address",
    ),
)

_DDOS = AttackContext(
    label="DDoS",
    description=(
        "Distributed Denial-of-Service: many distributed sources flood the "
        "target with sustained high-volume traffic, saturating bandwidth."
    ),
    default_mitigations=(
        "Apply rate-limiting",
        "Enable SYN-proxying",
        "Blackhole distributed malicious IP sources",
    ),
)

_PORT_SCAN = AttackContext(
    label="port scanning",
    description=(
        "Reconnaissance that generates abnormal connection surges and "
        "sequential port access, probing for exposed services."
    ),
    default_mitigations=(
        "Apply dynamic firewall rules",
        "Enable scan-throttling",
        "Alert and monitor the probing source",
    ),
)

_BENIGN = AttackContext(
    label="BENIGN",
    description="Normal traffic consistent with the learned benign baseline.",
    default_mitigations=(),
)


_REGISTRY: dict[str, AttackContext] = {
    "benign": _BENIGN,
    "brute force": _BRUTE_FORCE,
    "web attack & brute force": _BRUTE_FORCE,
    "ftp-patator": _BRUTE_FORCE,
    "ssh-patator": _BRUTE_FORCE,
    "dos": _DOS,
    "dos hulk": _DOS,
    "dos goldeneye": _DOS,
    "dos slowloris": _DOS,
    "dos slowhttptest": _DOS,
    "heartbleed": _DOS,
    "ddos": _DDOS,
    "port scan": _PORT_SCAN,
    "portscan": _PORT_SCAN,
    "port scanning": _PORT_SCAN,
}


def describe(label: str) -> AttackContext:
    """Return R(y_t); unknown labels fall back to a generic anomaly context."""
    key = label.strip().lower()
    if key in _REGISTRY:
        return _REGISTRY[key]
    return AttackContext(
        label=label,
        description=f"Unrecognized anomaly of type '{label}'. Investigate manually.",
        default_mitigations=("Isolate the host", "Escalate for human review"),
    )
