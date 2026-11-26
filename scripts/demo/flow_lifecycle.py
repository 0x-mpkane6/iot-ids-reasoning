"""Expire flows only after pending packet output is drained, using receipt time."""


def ready_to_emit(packets, last_received, now, close_grace_s=.25, backlog_empty=True):
    if not backlog_empty:
        return False
    terminal = any(p.flags & 4 for p in packets) or len({(p.src, p.sport) for p in packets if p.flags & 1}) == 2
    return now - last_received >= (close_grace_s if terminal else 2.)
