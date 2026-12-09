"""Assert the browser parity vectors remain synced with the reference CLI."""
import json
from pathlib import Path
import unittest

from tools.routing_what_if import simulate


class RoutingWhatIfParity(unittest.TestCase):
    def test_reference_vectors(self):
        path = Path(__file__).with_name("routing-what-if-fixtures.json")
        for item in json.loads(path.read_text(encoding="utf-8")):
            for policy, expected in item["expected"].items():
                with self.subTest(policy=policy, assumptions=item["assumptions"]):
                    self.assertEqual(simulate(**item["assumptions"], policy=policy), expected)
