import struct, unittest
from nearfly_edge.blood_pressure import parse, reading_id, sfloat

class T(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(sfloat(0x0078), 120); self.assertEqual(sfloat(0xF4B0), 120)          # 1200 x 10^-1
        self.assertEqual(sfloat(0xF065), 10.1); self.assertEqual(sfloat(0x0FFF), -1); self.assertEqual(sfloat(0x100C), 120)
        for none in (0x07FF, 0x0800, 0x07FE, 0x0802): self.assertIsNone(sfloat(none))
    def test_everything_in_one(self):
        b = bytes([0b11110]) + struct.pack("<HHH", 118, 76, 90) + struct.pack("<HBBBBB", 2026, 12, 17, 8, 5, 9) + struct.pack("<H", 64) + bytes([1]) + struct.pack("<H", 4)
        self.assertEqual(parse(b), {"systolic": 118, "diastolic": 76, "mean": 90, "unit": "mmHg", "monitorTime": "2026-12-17T08:05:09", "pulse": 64, "user": 1, "status": 4})
    def test_kpa_and_the_shortest(self):
        self.assertEqual(parse(bytes([1]) + struct.pack("<HHH", 0xF09D, 0xF065, 0x07FF)), {"systolic": 15.7, "diastolic": 10.1, "mean": None, "unit": "kPa"})
    def test_cut_off(self):
        for b in (b"", bytes(6), bytes([2]) + bytes(8), bytes([4]) + bytes(7)):
            with self.assertRaises(ValueError): parse(b)
    def test_same_measurement_same_id(self):
        self.assertEqual(reading_id("AA:BB", b"1"), reading_id("aa:bb", b"1")); self.assertNotEqual(reading_id("AA:BB", b"1"), reading_id("AA:BC", b"1"))
unittest.main() if __name__ == "__main__" else None
