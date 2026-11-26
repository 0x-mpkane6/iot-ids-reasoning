import unittest
from scripts.demo.flow_features import Packet
from scripts.demo.lab_context import ConnectionContext, LAB_FEATURES


def p(stream, time, port, flags=2, reverse=False):
    return Packet(stream + 1, time, 'pc' if reverse else 'esp', 'esp' if reverse else 'pc',
                  port if reverse else 40000 + stream, 40000 + stream if reverse else port,
                  stream, 0, 20, flags, 1024)


class ContextTests(unittest.TestCase):
    def test_no_future_leakage_and_no_syn_retransmission_double_count(self):
        ctx = ConnectionContext()
        first = ctx.observe(p(0, 0, 80))
        ctx.observe(p(0, 100, 80))
        current = ctx.observe(p(1, 1000, 81))
        self.assertEqual(first['Recent_Dst_Ports'], 1)
        self.assertEqual(current['Recent_Connections'], 2)
        self.assertEqual(current['Recent_Dst_Ports'], 2)
        self.assertEqual(current['Recent_Same_Port_Connections'], 1)

    def test_response_direction_and_expiration(self):
        ctx = ConnectionContext()
        ctx.observe(p(0, 0, 80))
        reply = ctx.observe(p(0, 100, 80, flags=18, reverse=True))
        self.assertEqual(reply['Recent_Connections'], 1)
        result = ctx.observe(p(1, 3000001, 81))
        self.assertEqual(result['Recent_Connections'], 1)
        self.assertEqual(result['Recent_Dst_Ports'], 1)

    def test_same_port_retry_is_not_multi_port_scan(self):
        ctx = ConnectionContext()
        for stream in range(10):
            result = ctx.observe(p(stream, stream * 100000, 80))
        self.assertEqual(result['Recent_Connections'], 10)
        self.assertEqual(result['Recent_Dst_Ports'], 1)
        self.assertEqual(result['Recent_Same_Port_Connections'], 10)

    def test_no_endpoint_or_scenario_features(self):
        self.assertFalse(set(LAB_FEATURES) & {'Src_Port', 'Dst_Port', 'Flow_Duration', 'scenario', 'flow_id'})


if __name__ == '__main__':
    unittest.main()
