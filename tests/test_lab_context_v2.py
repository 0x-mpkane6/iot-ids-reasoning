import unittest
from scripts.demo.flow_features import Packet
from scripts.demo.lab_context_v2 import ConnectionContext
from scripts.demo.flow_lifecycle import ready_to_emit


def p(stream, time, port=80, flags=2, reverse=False):
    return Packet(stream + 1, time, 'pc' if reverse else 'esp', 'esp' if reverse else 'pc',
                  port if reverse else 40000 + stream, 40000 + stream if reverse else port,
                  stream, 0, 20, flags, 1024)


class V2Tests(unittest.TestCase):
    def test_successful_ports_do_not_count_as_unanswered(self):
        ctx = ConnectionContext()
        first = ctx.observe(p(0, 0))
        ctx.observe(p(0, 1, flags=18, reverse=True))
        result = ctx.observe(p(0, 2, flags=16))
        self.assertEqual(first['Current_SynAck'], 0)
        self.assertEqual(result['Current_Handshake'], 1)
        self.assertEqual(result['Long_Unanswered_Ports'], 0)
        self.assertEqual(result['Long_Answered_Ports'], 1)

    def test_slow_probe_retained_and_retries_not_counted_as_ports(self):
        ctx = ConnectionContext()
        ctx.observe(p(0, 0, 80))
        result = ctx.observe(p(1, 4000000, 81))
        self.assertEqual(result['Recent_Dst_Ports'], 1)
        self.assertEqual(result['Long_Unanswered_Ports'], 2)
        result = ctx.observe(p(2, 5000000, 81))
        self.assertEqual(result['Long_Unanswered_Ports'], 2)
        result = ctx.observe(p(3, 16000000, 82))
        self.assertEqual(result['Long_Unanswered_Ports'], 1)

    def test_no_premature_expiry_when_fin_ack_is_queued(self):
        packets = [p(0, 0, flags=4)]
        self.assertFalse(ready_to_emit(packets, 1, 10, backlog_empty=False))
        self.assertFalse(ready_to_emit(packets, 10, 10.1))
        self.assertTrue(ready_to_emit(packets, 10, 10.3))
        self.assertFalse(ready_to_emit([p(0, 0)], 10, 11))


if __name__ == '__main__':
    unittest.main()
