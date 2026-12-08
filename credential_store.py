"""Provider-key storage through Windows Credential Manager; no plaintext fallback."""
from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes


PROVIDERS = frozenset({"anthropic", "gemini", "groq", "openai", "openrouter"})


class CredentialStoreUnavailable(RuntimeError):
    pass


class _WindowsCredentialManager:
    available = os.name == "nt"

    def __init__(self):
        if not self.available:
            return
        try:
            self._advapi = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        except (AttributeError, OSError):
            self.available = False
            return

        class Credential(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR),
            ]

        self._Credential = Credential
        self._advapi.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
        self._advapi.CredWriteW.restype = wintypes.BOOL
        self._advapi.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                           ctypes.POINTER(ctypes.POINTER(Credential))]
        self._advapi.CredReadW.restype = wintypes.BOOL
        self._advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._advapi.CredDeleteW.restype = wintypes.BOOL
        self._advapi.CredFree.argtypes = [ctypes.c_void_p]
        self._advapi.CredFree.restype = None

    @staticmethod
    def _target(target: str) -> str:
        return target

    def write(self, target: str, value: str) -> None:
        blob = value.encode("utf-8")
        storage = ctypes.create_string_buffer(blob)
        record = self._Credential()
        record.Type = 1  # CRED_TYPE_GENERIC
        record.TargetName = self._target(target)
        record.CredentialBlobSize = len(blob)
        record.CredentialBlob = ctypes.cast(storage, ctypes.POINTER(ctypes.c_ubyte))
        record.Persist = 2  # CRED_PERSIST_LOCAL_MACHINE, scoped to this Windows user
        record.UserName = "HALO"
        if not self._advapi.CredWriteW(ctypes.byref(record), 0):
            raise CredentialStoreUnavailable("Windows Credential Manager could not save this connection.")

    def read(self, target: str) -> str | None:
        pointer = ctypes.POINTER(self._Credential)()
        if not self._advapi.CredReadW(self._target(target), 1, 0, ctypes.byref(pointer)):
            error = ctypes.get_last_error()
            if error == 1168:  # ERROR_NOT_FOUND
                return None
            raise CredentialStoreUnavailable("Windows Credential Manager could not read this connection.")
        try:
            row = pointer.contents
            if row.CredentialBlobSize > 2048:
                raise CredentialStoreUnavailable("The saved connection is invalid.")
            blob = ctypes.string_at(row.CredentialBlob, row.CredentialBlobSize)
            return blob.decode("utf-8")
        except UnicodeError as exc:
            raise CredentialStoreUnavailable("The saved connection is invalid.") from exc
        finally:
            self._advapi.CredFree(pointer)

    def delete(self, target: str) -> None:
        if not self._advapi.CredDeleteW(self._target(target), 1, 0):
            error = ctypes.get_last_error()
            if error != 1168:
                raise CredentialStoreUnavailable("Windows Credential Manager could not remove this connection.")


class CredentialStore:
    """Validate provider IDs and delegate all persistence to the native credential store."""

    def __init__(self, backend=None):
        self._backend = backend if backend is not None else _WindowsCredentialManager()
        self.available = bool(getattr(self._backend, "available", False))

    @staticmethod
    def _target(provider: str) -> str:
        if not isinstance(provider, str) or provider not in PROVIDERS:
            raise ValueError("Choose a supported provider.")
        return f"HALO/provider/{provider}"

    def _require_available(self) -> None:
        if not self.available:
            raise CredentialStoreUnavailable("Windows Credential Manager is unavailable; the key is only available for this session.")

    def get(self, provider: str) -> str:
        target = self._target(provider)
        self._require_available()
        value = self._backend.read(target) or ""
        if len(value) > 2048 or not re.fullmatch(r"[!-~]*", value):
            raise CredentialStoreUnavailable("The saved connection is invalid.")
        return value

    def set(self, provider: str, value: str) -> None:
        target = self._target(provider)
        if not isinstance(value, str) or not re.fullmatch(r"[!-~]{8,2048}", value):
            raise ValueError("Enter a valid provider key.")
        self._require_available()
        self._backend.write(target, value)

    def delete(self, provider: str) -> None:
        target = self._target(provider)
        self._require_available()
        self._backend.delete(target)

    def list(self) -> dict[str, str]:
        self._require_available()
        result = {}
        for provider in sorted(PROVIDERS):
            value = self._backend.read(self._target(provider)) or ""
            if value:
                if len(value) > 2048 or not re.fullmatch(r"[!-~]+", value):
                    raise CredentialStoreUnavailable("The saved connection is invalid.")
                result[provider] = value
        return result
