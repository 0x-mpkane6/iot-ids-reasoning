"""Causal 3-second per-source TCP connection context, no scenario/label input."""
from collections import defaultdict, deque

VERSION = 'lab-tcp-context-v1'
CONTEXT_FEATURES = ['Recent_Connections', 'Recent_Dst_Ports', 'Recent_Same_Port_Connections']
# Explicitly exclude endpoint values, absolute times, duration, payload length,
# sequence/flow IDs and firmware scenario strings from the lab classifier.
LAB_FEATURES = ['Tot_Fwd_Pkts', 'Tot_Bwd_Pkts', 'SYN_Flag_Cnt',
                'RST_Flag_Cnt', 'ACK_Flag_Cnt'] + CONTEXT_FEATURES


class ConnectionContext:
    def __init__(self, window_us=3000000):
        self.window_us = window_us
        self.recent = defaultdict(deque)
        self.origins = {}
        self.snapshots = {}

    def observe(self, packet):
        # First observed packet establishes orientation; only initial SYNs count.
        if packet.stream not in self.origins:
            self.origins[packet.stream] = (packet.src, packet.dport)
            if packet.flags & 2 and not packet.flags & 16:
                self.recent[packet.src].append((packet.time, packet.stream, packet.dport))
        source, port = self.origins[packet.stream]
        recent = self.recent[source]
        while recent and recent[0][0] < packet.time - self.window_us:
            recent.popleft()
        self.snapshots[packet.stream] = dict(
            Recent_Connections=len(recent),
            Recent_Dst_Ports=len({r[2] for r in recent}),
            Recent_Same_Port_Connections=sum(r[2] == port for r in recent))
        return self.snapshots[packet.stream].copy()
