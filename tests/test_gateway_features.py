import json
from pathlib import Path
import unittest

from scripts.demo.flow_features import Packet, extract


def packet(frame, time, reverse=False, length=0, flags=16, header=20, window=1024):
    return Packet(frame, time, 'b' if reverse else 'a', 'a' if reverse else 'b',
                  80 if reverse else 1234, 1234 if reverse else 80,
                  0, length, header, flags, window)


class FlowFeatureTests(unittest.TestCase):
    def test_hand_calculated_bidirectional_flow(self):
        packets = [packet(1, 1000000, flags=2, header=24),
                   packet(2, 1001000, reverse=True, flags=18, window=2048),
                   packet(3, 1003000, length=100, flags=24)]
        f = extract(packets)
        schema = json.loads((Path(__file__).resolve().parents[1] / 'configs/iotid20.json').read_text())['features']
        self.assertEqual(set(f), set(schema))
        self.assertEqual(f['Tot_Fwd_Pkts'], 2)
        self.assertEqual(f['Tot_Bwd_Pkts'], 1)
        self.assertEqual(f['TotLen_Fwd_Pkts'], 100)
        self.assertEqual(f['Fwd_Header_Len'], 44)
        self.assertEqual(f['Flow_Duration'], 3000)
        self.assertEqual(f['Flow_IAT_Mean'], 1500)
        self.assertAlmostEqual(f['Flow_IAT_Std'], 707.1067811865476)
        self.assertEqual(f['Flow_Pkts/s'], 1000)
        self.assertEqual(f['Fwd_IAT_Tot'], 3000)
        self.assertEqual(f['Init_Bwd_Win_Byts'], 2048)
        self.assertEqual(f['Fwd_Seg_Size_Min'], 20)
        self.assertEqual(f['SYN_Flag_Cnt'], 2)
        self.assertEqual(f['ACK_Flag_Cnt'], 2)
        self.assertEqual(f['Fwd_PSH_Flags'], 1)
        self.assertEqual(f['Down/Up_Ratio'], .5)
        self.assertAlmostEqual(f['Pkt_Len_Var'], 10000 / 3)

    def test_single_syn_has_no_invented_backward_data(self):
        f = extract([packet(1, 0, flags=2)])
        self.assertEqual(f['Tot_Fwd_Pkts'], 1)
        self.assertEqual(f['Tot_Bwd_Pkts'], 0)
        self.assertEqual(f['Init_Bwd_Win_Byts'], -1)
        self.assertEqual(f['Flow_Byts/s'], 0)
        self.assertEqual(f['Bwd_IAT_Min'], 0)

    def test_cwr_is_not_urg(self):
        f = extract([packet(1, 0, flags=128)])
        self.assertEqual(f['CWE_Flag_Count'], 1)
        self.assertEqual(f['URG_Flag_Cnt'], 0)

    def test_bulk_and_idle(self):
        packets = [packet(i + 1, i * 100000, length=10) for i in range(4)]
        packets += [packet(5, 6000000, reverse=True, length=20)]
        f = extract(packets)
        self.assertEqual(f['Fwd_Byts/b_Avg'], 40)
        self.assertEqual(f['Fwd_Pkts/b_Avg'], 4)
        self.assertAlmostEqual(f['Fwd_Blk_Rate_Avg'], 40 / .3)
        self.assertEqual(f['Idle_Max'], 5700000)
        self.assertEqual(f['Active_Max'], 300000)
        self.assertEqual(f['Subflow_Fwd_Pkts'], 2)

    def test_parse_microseconds_and_reject_incomplete_packets(self):
        p = Packet.parse('1\t1770000000.123456789\ta\tb\t1234\t80\t0\t0\t24\t0x0002\t8192\n')
        self.assertEqual(p.time, 1770000000123456)
        self.assertEqual(p.flags, 2)
        with self.assertRaises(ValueError):
            Packet.parse('1\t2\n')
        with self.assertRaises(ValueError):
            extract([packet(1, 10), packet(2, 0)])


if __name__ == '__main__':
    unittest.main()
