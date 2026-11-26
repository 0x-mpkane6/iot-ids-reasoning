"""Auditable TCP/IPv4 lab extractor, version lab-tcp-v1.

Payload lengths (not frame sizes), TCP header lengths, microsecond timing,
sample variance. This is an explicit experimental contract, NOT a claim of
bit equivalence with the unknown IoTID20 extractor build. No missing feature
is padded. Zero denotes an observed absent event or empty statistic.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import statistics

VERSION = 'lab-tcp-v1'
FIELDS = ['frame.number', 'frame.time_epoch', 'ip.src', 'ip.dst',
          'tcp.srcport', 'tcp.dstport', 'tcp.stream', 'tcp.len',
          'tcp.hdr_len', 'tcp.flags', 'tcp.window_size_value']


@dataclass(frozen=True)
class Packet:
    frame: int
    time: int
    src: str
    dst: str
    sport: int
    dport: int
    stream: int
    length: int
    header: int
    flags: int
    window: int

    @classmethod
    def parse(cls, line):
        p = line.rstrip('\r\n').split('\t')
        if len(p) != len(FIELDS) or any(not v for v in p):
            raise ValueError(f'Incomplete TCP packet: {line!r}')
        return cls(int(p[0]), int(Decimal(p[1]) * 1000000), p[2], p[3],
                   *map(int, p[4:9]), int(p[9], 16), int(p[10]))


def stats(values):
    return dict(Min=min(values, default=0), Max=max(values, default=0),
                Mean=statistics.mean(values) if values else 0,
                Std=statistics.stdev(values) if len(values) > 1 else 0)


def gaps(packets):
    return [b.time - a.time for a, b in zip(packets, packets[1:])]


def bulk(packets, forward):
    """Runs of >=4 payload packets, <=1s apart; opposite payload interrupts."""
    runs, run = [], []
    for p in packets:
        if not p.length:
            continue
        if (p.src, p.sport) != forward:
            if run:
                runs.append(run)
            run = []
        else:
            if run and p.time - run[-1].time > 1000000:
                runs.append(run)
                run = []
            run.append(p)
    if run:
        runs.append(run)
    runs = [r for r in runs if len(r) >= 4]
    size = sum(p.length for r in runs for p in r)
    duration = sum(r[-1].time - r[0].time for r in runs)
    return (size / len(runs) if runs else 0,
            sum(map(len, runs)) / len(runs) if runs else 0,
            size * 1000000 / duration if duration else 0)


def extract(packets):
    if not packets:
        raise ValueError('empty flow')
    if any(b.time < a.time for a, b in zip(packets, packets[1:])):
        raise ValueError('non-monotonic capture timestamps')
    first = packets[0]
    origin = first.src, first.sport
    fwd = [p for p in packets if (p.src, p.sport) == origin]
    bwd = [p for p in packets if (p.src, p.sport) != origin]
    duration = packets[-1].time - first.time
    f = dict(Src_Port=first.sport, Dst_Port=first.dport, Protocol=6,
             Flow_Duration=duration)
    for name, group in [('Fwd', fwd), ('Bwd', bwd)]:
        lengths = [p.length for p in group]
        f[f'Tot_{name}_Pkts'] = len(group)
        f[f'TotLen_{name}_Pkts'] = sum(lengths)
        f.update({f'{name}_Pkt_Len_{k}': v for k, v in stats(lengths).items()})
        intervals = gaps(group)
        f[f'{name}_IAT_Tot'] = sum(intervals)
        f.update({f'{name}_IAT_{k}': v for k, v in stats(intervals).items()})
        for flag, bit in [('PSH', 8), ('URG', 32)]:
            f[f'{name}_{flag}_Flags'] = sum(bool(p.flags & bit) for p in group)
        f[f'{name}_Header_Len'] = sum(p.header for p in group)
        f[f'{name}_Pkts/s'] = len(group) * 1000000 / duration if duration else 0
        f[f'{name}_Seg_Size_Avg'] = statistics.mean(lengths) if lengths else 0
        endpoint = origin if name == 'Fwd' else (first.dst, first.dport)
        for key, value in zip(['Byts/b_Avg', 'Pkts/b_Avg', 'Blk_Rate_Avg'], bulk(packets, endpoint)):
            f[f'{name}_{key}'] = value
    lengths = [p.length for p in packets]
    f['Flow_Byts/s'] = sum(lengths) * 1000000 / duration if duration else 0
    f['Flow_Pkts/s'] = len(packets) * 1000000 / duration if duration else 0
    f.update({f'Flow_IAT_{k}': v for k, v in stats(gaps(packets)).items()})
    f.update({f'Pkt_Len_{k}': v for k, v in stats(lengths).items()})
    f['Pkt_Len_Var'] = statistics.variance(lengths) if len(lengths) > 1 else 0
    for name, bit in [('FIN', 1), ('SYN', 2), ('RST', 4), ('PSH', 8),
                      ('ACK', 16), ('URG', 32), ('ECE', 64), ('CWE', 128)]:
        key = 'CWE_Flag_Count' if name == 'CWE' else f'{name}_Flag_Cnt'
        f[key] = sum(bool(p.flags & bit) for p in packets)
    f['Down/Up_Ratio'] = len(bwd) / len(fwd)
    f['Pkt_Size_Avg'] = statistics.mean(lengths)
    subflows = 1 + sum(g > 1000000 for g in gaps(packets))
    for name, group in [('Fwd', fwd), ('Bwd', bwd)]:
        f[f'Subflow_{name}_Pkts'] = len(group) / subflows
        f[f'Subflow_{name}_Byts'] = sum(p.length for p in group) / subflows
        f[f'Init_{name}_Win_Byts'] = group[0].window if group else -1
    f['Fwd_Act_Data_Pkts'] = sum(p.length > 0 for p in fwd)
    f['Fwd_Seg_Size_Min'] = min(p.header for p in fwd)
    active, idle = [], []
    start = previous = first.time
    for p in packets[1:]:
        if p.time - previous > 5000000:
            active.append(previous - start)
            idle.append(p.time - previous)
            start = p.time
        previous = p.time
    active.append(previous - start)
    for name, values in [('Active', active), ('Idle', idle)]:
        f.update({f'{name}_{k}': v for k, v in stats(values).items()})
    return f
