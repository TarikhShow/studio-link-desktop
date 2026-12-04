import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cloud import protect


@unittest.skipUnless(os.name == 'nt', 'Windows DPAPI test runs on the Windows CI runner')
class WindowsDPAPITests(unittest.TestCase):
    def test_round_trip_and_non_ascii_payload(self):
        payload = 'Studio Link — توکن آزمایشی؛ دادهٔ خصوصی'.encode('utf-8')
        encrypted = protect(payload)
        self.assertNotEqual(encrypted, payload)
        self.assertEqual(protect(encrypted, True), payload)


if __name__ == '__main__':
    unittest.main()
