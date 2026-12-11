"""Current-user Windows DPAPI protection for the optional local platform store."""
import ctypes
from ctypes import wintypes
import json
import sys

from release_source import ReleaseError


class Blob(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def crypt(data, *, protect):
    if sys.platform != "win32":
        raise ReleaseError("local_credentials_unavailable", "The local platform store requires Windows DPAPI.")
    api = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    fn = api.CryptProtectData if protect else api.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    try:
        if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
            raise ReleaseError("local_credentials_unavailable", "Windows could not open the local platform store for this user.")
        return ctypes.string_at(output.data, output.length)
    finally:
        ctypes.memset(buffer, 0, len(buffer))
        if output.data:
            ctypes.memset(output.data, 0, output.length)
            kernel.LocalFree(output.data)


def read_store(path):
    from deploy_store import safe

    try:
        path = safe(path)
        with path.open("rb") as stream:
            encoded = stream.read(32769)
        if not 0 < len(encoded) <= 32768:
            raise ValueError
        values = json.loads(crypt(encoded, protect=False))
        if (not isinstance(values, dict) or set(values) - {"modrinth", "cf_core", "cf_author"}
                or any(not isinstance(v, str) or not v or not v.isascii()
                       or any(c.isspace() or not c.isprintable() for c in v) for v in values.values())):
            raise ValueError
        return values
    except (OSError, ValueError):
        raise ReleaseError("invalid_platform_store", "The local platform store could not be read.") from None
