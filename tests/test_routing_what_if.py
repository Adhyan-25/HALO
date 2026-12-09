import unittest
from tools.routing_what_if import simulate


class OfflineScenarioTests(unittest.TestCase):
    def test_replay_respects_quota_and_reports_failures(self):
        result = simulate(requests=5, local_misses_every=1, cloud_fail_every=2,
                          cloud_quota=3, retries=1)
        self.assertEqual(result["cloud_attempts"], 3)
        self.assertEqual(result["retry_attempts"], 1)
        self.assertEqual(result["completed"], 2)
        self.assertEqual(result["stopped_by_quota"], 3)

    def test_local_success_does_not_consume_cloud_quota(self):
        result = simulate(requests=5, local_misses_every=0, cloud_fail_every=1,
                          cloud_quota=0, retries=3)
        self.assertEqual(result["completed"], 5)
        self.assertEqual(result["cloud_attempts"], 0)

    def test_invalid_scenario_rejected(self):
        with self.assertRaises(ValueError):
            simulate(requests=100001, local_misses_every=0, cloud_fail_every=0,
                     cloud_quota=0, retries=0)


if __name__ == "__main__":
    unittest.main()
