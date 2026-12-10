"""Unwired native state for an identity-only device pairing pilot.

An authority is deliberately injected. There is no production service, public
API, browser-cookie reader, provider access, filesystem persistence, or refresh.
The adapter must implement start(), exchange(code), cancel(code), revoke(token)
with bounded network timeouts. See RFC 8628 for the server-side requirements.
"""
import math
import re
import threading
import time


_OPAQUE = re.compile(r"[A-Za-z0-9_-]{43,128}")
_USER_CODE = re.compile(r"[A-Z0-9]{4}-[A-Z0-9]{4}")


def _bounded_seconds(seconds, ceiling):
    return type(seconds) is int and 0 < seconds <= ceiling


class DesktopIdentity:
    def __init__(self, authority, *, clock=time.monotonic):
        self._authority = authority
        self._clock = clock
        self._lock = threading.Lock()
        self._reset("signed-out")

    def _reset(self, state):
        self._state = state
        self._device_code = self._token = self._user_code = None
        self._deadline = self._next = self._interval = 0

    def _status(self):
        if self._state in ("pending", "connected"):
            remaining = math.ceil(self._deadline - self._clock())
            if remaining <= 0:
                self._reset("expired")
            elif self._state == "pending":
                return {"state": self._state, "user_code": self._user_code, "expires_in": remaining}
            else:
                return {"state": self._state, "scope": "identity", "expires_in": remaining}
        return {"state": self._state}

    def status(self):
        with self._lock:
            return self._status()

    def start(self):
        """Start only after an explicit user action; never restart automatically."""
        with self._lock:
            if self._status()["state"] in ("pending", "connected"):
                return self._status()
            self._reset("unavailable")
            began = self._clock()
            try:
                offer = self._authority.start()
            except OSError:
                return self._status()
            if not isinstance(offer, dict) or set(offer) != {"device_code", "user_code", "interval", "expires_in"}:
                return self._status()
            code, user_code, interval, ttl = (offer[k] for k in ("device_code", "user_code", "interval", "expires_in"))
            if not (isinstance(code, str) and _OPAQUE.fullmatch(code)
                    and isinstance(user_code, str) and _USER_CODE.fullmatch(user_code)
                    and _bounded_seconds(interval, 60) and _bounded_seconds(ttl, 300)):
                return self._status()
            self._state = "pending"
            self._device_code, self._user_code = code, user_code
            self._interval = max(5, interval)
            self._deadline = began + ttl
            self._next = self._clock() + self._interval
            return self._status()

    def poll(self):
        """Return renderer-safe state; the private code and token stay native."""
        with self._lock:
            if self._status()["state"] != "pending" or self._clock() < self._next:
                return self._status()
            began = self._clock()
            try:
                result = self._authority.exchange(self._device_code)
            except OSError:
                self._interval *= 2
                self._next = self._clock() + self._interval
                return self._status()
            if self._status()["state"] != "pending":
                return self._status()
            state = result.get("status") if isinstance(result, dict) else None
            if state in ("authorization_pending", "slow_down"):
                if state == "slow_down":
                    self._interval += 5
                self._next = self._clock() + self._interval
            elif state == "access_denied":
                self._reset("denied")
            elif state == "expired_token":
                self._reset("expired")
            elif (state == "approved" and set(result) == {"status", "scope", "token", "expires_in"}
                    and result["scope"] == "identity" and isinstance(result["token"], str)
                    and _OPAQUE.fullmatch(result["token"]) and _bounded_seconds(result["expires_in"], 900)):
                self._reset("connected")
                self._token = result["token"]
                self._deadline = began + result["expires_in"]
            else:
                self._reset("unavailable")
            return self._status()

    def sign_out(self):
        """Cancel pending pairing or revoke completed identity; always clear locally."""
        with self._lock:
            code, token = self._device_code, self._token
            self._reset("signed-out")
            try:
                if code:
                    self._authority.cancel(code)
                if token:
                    self._authority.revoke(token)
            except OSError:
                # Never keep local access on a failed request. Server TTL still applies.
                pass
            return self._status()
