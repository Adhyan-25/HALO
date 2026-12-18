"""Interrupt only the upstream sockets belonging to a single Workbench generation."""
import http.client
import socket
import threading
import urllib.request
from contextlib import contextmanager, suppress
from contextvars import ContextVar

_active = {}
_lock = threading.Lock()
_current = ContextVar("generation", default=None)


@contextmanager
def generation(identifier):
    if not identifier:
        yield
        return
    with _lock:
        requests = _active.setdefault(identifier, {})
        entry = object()
        requests[entry] = None
    token = _current.set((requests, entry))
    try:
        yield
    finally:
        _current.reset(token)
        with _lock:
            del requests[entry]
            if not requests:
                del _active[identifier]


def track(connection):
    current = _current.get()
    if current:
        requests, entry = current
        with _lock:
            if requests[entry] is False:
                raise ConnectionAbortedError()
            requests[entry] = connection.sock


def stop(identifier):
    with _lock:
        requests = _active.get(identifier, {})
        for entry, upstream in requests.items():
            requests[entry] = False
            if upstream:
                with suppress(OSError):
                    upstream.shutdown(socket.SHUT_RDWR)
        return bool(requests)


class _HTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        super().connect()
        track(self)


class _HTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_HTTPSConnection, req)


def https_handlers():
    return [_HTTPSHandler()] if _current.get() else []
