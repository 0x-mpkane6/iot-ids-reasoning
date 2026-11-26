"""Causal 10-second connection outcomes plus unchanged v1 context."""
from collections import defaultdict, deque
from scripts.demo.lab_context import ConnectionContext as LegacyContext, CONTEXT_FEATURES as LEGACY_FEATURES

VERSION = 'lab-tcp-context-v2'
NEW_FEATURES = ['Long_Connections', 'Long_Unanswered_Ports', 'Long_Answered_Ports',
                'Current_SynAck', 'Current_Handshake']
CONTEXT_FEATURES = LEGACY_FEATURES + NEW_FEATURES
LAB_FEATURES = ['Tot_Fwd_Pkts', 'Tot_Bwd_Pkts', 'SYN_Flag_Cnt', 'ACK_Flag_Cnt',
                'Fwd_Act_Data_Pkts'] + NEW_FEATURES


class ConnectionContext:
    def __init__(self, window_us=10000000):
        self.window_us = window_us
        self.legacy = LegacyContext()
        self.states = {}
        self.recent = defaultdict(deque)

    def observe(self, packet):
        result = self.legacy.observe(packet)
        if packet.stream not in self.states:
            state = dict(time=packet.time, src=packet.src, dst=packet.dst,
                         sport=packet.sport, port=packet.dport, synack=False, handshake=False)
            self.states[packet.stream] = state
            if packet.flags & 2 and not packet.flags & 16:
                self.recent[(packet.src, packet.dst)].append(state)
        state = self.states[packet.stream]
        forward = (packet.src, packet.sport) == (state['src'], state['sport'])
        if not forward and packet.flags & 18 == 18:
            state['synack'] = True
        if forward and state['synack'] and packet.flags & 16 and not packet.flags & 6:
            state['handshake'] = True
        recent = self.recent[(state['src'], state['dst'])]
        while recent and recent[0]['time'] < packet.time - self.window_us:
            recent.popleft()
        result.update(Long_Connections=len(recent),
                      Long_Unanswered_Ports=len({r['port'] for r in recent if not r['synack']}),
                      Long_Answered_Ports=len({r['port'] for r in recent if r['synack']}),
                      Current_SynAck=int(state['synack']), Current_Handshake=int(state['handshake']))
        return result
