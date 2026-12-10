"""Fixture-only device pairing; no access to browsers, accounts, or providers."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor

from desktop_identity import DesktopIdentity

DEVICE_CODE = "d" * 43
IDENTITY_TOKEN = "t" * 43
MATCH_CODE = "QTDR-KHBN"


class FixtureAuthority:
    def __init__(self):
        self.approved = False
        self.outcome = "authorization_pending"
        self.exchanges = 0
        self.canceled = []
        self.revoked = []

    def start(self):
        return {"device_code": DEVICE_CODE, "user_code": MATCH_CODE, "interval": 5, "expires_in": 300}

    def confirm(self, visible_code, *, allow, verified):
        if not verified or visible_code != MATCH_CODE:
            return False
        self.approved = allow
        self.outcome = "approved" if allow else "access_denied"
        return True

    def exchange(self, device_code):
        assert device_code == DEVICE_CODE
        self.exchanges += 1
        if self.approved:
            self.approved = False
            self.outcome = "expired_token"
            return {"status": "approved", "scope": "identity", "token": IDENTITY_TOKEN, "expires_in": 120}
        return {"status": self.outcome}

    def cancel(self, code):
        self.canceled.append(code)
        self.approved = False

    def revoke(self, token):
        self.revoked.append(token)


class DesktopIdentityTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.authority = FixtureAuthority()
        self.identity = DesktopIdentity(self.authority, clock=lambda: self.now)

    def test_requires_explicit_verified_matching_code_and_hides_secrets(self):
        self.assertEqual(self.identity.status(), {"state": "signed-out"})
        pending = self.identity.start()
        self.assertEqual(pending, {"state": "pending", "user_code": MATCH_CODE, "expires_in": 300})
        self.assertFalse(self.authority.confirm("WRNG-CODE", allow=True, verified=True))
        self.assertFalse(self.authority.confirm(MATCH_CODE, allow=True, verified=False))
        self.assertEqual(self.identity.poll()["state"], "pending")
        self.assertEqual(self.authority.exchanges, 0)
        self.now += 5
        self.assertEqual(self.identity.poll()["state"], "pending")
        self.assertTrue(self.authority.confirm(MATCH_CODE, allow=True, verified=True))
        self.now += 5
        with ThreadPoolExecutor() as jobs:
            results = list(jobs.map(lambda _: self.identity.poll(), range(8)))
        self.assertEqual(self.authority.exchanges, 2)
        self.assertTrue(all(result == {"state": "connected", "scope": "identity", "expires_in": 120} for result in results))
        self.assertNotIn(IDENTITY_TOKEN, json.dumps(results))
        self.assertNotIn(DEVICE_CODE, json.dumps([pending, results]))
        self.assertEqual(self.identity.sign_out(), {"state": "signed-out"})
        self.assertEqual(self.authority.revoked, [IDENTITY_TOKEN])

    def test_slow_down_increases_interval_by_five_seconds(self):
        self.identity.start()
        self.authority.outcome = "slow_down"
        self.now += 5
        self.identity.poll()
        self.now += 9
        self.identity.poll()
        self.assertEqual(self.authority.exchanges, 1)
        self.now += 1
        self.identity.poll()
        self.assertEqual(self.authority.exchanges, 2)

    def test_cancel_deny_and_expiration_stop_polling(self):
        self.identity.start()
        self.identity.sign_out()
        self.assertEqual(self.identity.poll()["state"], "signed-out")
        self.assertEqual(self.authority.canceled, [DEVICE_CODE])
        self.identity.start()
        self.authority.confirm(MATCH_CODE, allow=False, verified=True)
        self.now += 5
        self.assertEqual(self.identity.poll(), {"state": "denied"})
        self.identity.start()
        self.now += 300
        self.assertEqual(self.identity.poll(), {"state": "expired"})
        self.assertEqual(self.authority.exchanges, 1)

    def test_connected_state_expires_without_refresh(self):
        self.identity.start()
        self.authority.confirm(MATCH_CODE, allow=True, verified=True)
        self.now += 5
        self.assertEqual(self.identity.poll()["state"], "connected")
        self.now += 120
        self.assertEqual(self.identity.poll(), {"state": "expired"})
        self.assertEqual(self.authority.exchanges, 1)

    def test_rejects_nonidentity_or_refresh_grants(self):
        for grant in (
            {"status": "approved", "scope": "admin", "token": IDENTITY_TOKEN, "expires_in": 120},
            {"status": "approved", "scope": "identity", "token": "header.payload.signature", "expires_in": 120},
            {"status": "approved", "scope": "identity", "token": IDENTITY_TOKEN, "expires_in": 9000},
            {"status": "approved", "scope": "identity", "token": IDENTITY_TOKEN, "expires_in": 120, "refresh_token": "must not be accepted"},
        ):
            with self.subTest(grant=grant):
                self.identity.start()
                self.authority.exchange = lambda _: grant
                self.now += 5
                self.assertEqual(self.identity.poll(), {"state": "unavailable"})

    def test_transport_timeout_backs_off_and_failed_revocation_still_disconnects(self):
        self.identity.start()
        old_exchange = self.authority.exchange
        def timeout(_):
            raise TimeoutError("not logged")
        self.authority.exchange = timeout
        self.now += 5
        self.assertEqual(self.identity.poll()["state"], "pending")
        self.authority.exchange = old_exchange
        self.authority.confirm(MATCH_CODE, allow=True, verified=True)
        self.now += 9
        self.assertEqual(self.identity.poll()["state"], "pending")
        self.now += 1
        self.assertEqual(self.identity.poll()["state"], "connected")
        self.authority.revoke = timeout
        self.assertEqual(self.identity.sign_out(), {"state": "signed-out"})


if __name__ == "__main__":
    unittest.main()
