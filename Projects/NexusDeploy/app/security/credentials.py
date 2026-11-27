import base64
import ctypes
import os
from ctypes import wintypes

from sqlalchemy import String
from sqlalchemy import inspect
from sqlalchemy import text
from sqlalchemy.types import TypeDecorator


PROTECTED_PREFIX = "dpapi:v1:"
CRYPTPROTECT_UI_FORBIDDEN = 0x01


class CredentialProtectionError(RuntimeError):
    """Raised when Windows cannot protect or unprotect a credential."""


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


if os.name == "nt":
    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPCWSTR,
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    _crypt32.CryptProtectData.restype = wintypes.BOOL
    _crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DATA_BLOB),
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(DATA_BLOB),
    ]
    _crypt32.CryptUnprotectData.restype = wintypes.BOOL
    _kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    _kernel32.LocalFree.restype = wintypes.HLOCAL


def _blob_from_bytes(value):
    buffer = ctypes.create_string_buffer(value)
    blob = DATA_BLOB(
        len(value),
        ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)),
    )
    return buffer, blob


def _take_blob(blob):
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        _kernel32.LocalFree(blob.pbData)


def _call_dpapi(value, protect):
    if os.name != "nt":
        raise CredentialProtectionError(
            "当前系统不支持 Windows DPAPI，请使用 Windows 管理工作站。"
        )

    buffer, input_blob = _blob_from_bytes(value)
    output_blob = DATA_BLOB()
    action = "保护" if protect else "解密"

    if protect:
        succeeded = _crypt32.CryptProtectData(
            ctypes.byref(input_blob),
            "NexusDeploy credential",
            None,
            None,
            None,
            CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(output_blob),
        )
    else:
        succeeded = _crypt32.CryptUnprotectData(
            ctypes.byref(input_blob),
            None,
            None,
            None,
            None,
            CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(output_blob),
        )

    del buffer

    if not succeeded:
        error_code = ctypes.get_last_error()
        raise CredentialProtectionError(
            f"Windows DPAPI {action}凭据失败，错误码 {error_code}。"
        )

    return _take_blob(output_blob)


def protect_secret(value):
    if value is None or value == "":
        return value or ""

    text_value = str(value)
    if text_value.startswith(PROTECTED_PREFIX):
        return text_value

    protected = _call_dpapi(text_value.encode("utf-8"), protect=True)
    return PROTECTED_PREFIX + base64.b64encode(protected).decode("ascii")


def unprotect_secret(value):
    if value is None or value == "":
        return value or ""

    text_value = str(value)
    if not text_value.startswith(PROTECTED_PREFIX):
        return text_value

    try:
        protected = base64.b64decode(
            text_value[len(PROTECTED_PREFIX):],
            validate=True,
        )
    except ValueError as error:
        raise CredentialProtectionError("凭据密文格式无效。") from error

    return _call_dpapi(protected, protect=False).decode("utf-8")


def is_protected_secret(value):
    return bool(value) and str(value).startswith(PROTECTED_PREFIX)


class EncryptedString(TypeDecorator):
    """Store DPAPI-protected text while exposing plaintext to ORM code."""

    impl = String(1000)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return protect_secret(value)

    def process_result_value(self, value, dialect):
        return unprotect_secret(value)


def migrate_plaintext_credentials(engine, progress=None):
    """Encrypt legacy plaintext credential columns in place."""

    table_names = set(inspect(engine).get_table_names())
    migrated = 0

    with engine.begin() as connection:
        for table_name in ("devices", "deploy_profiles"):
            if table_name not in table_names:
                continue

            rows = connection.execute(
                text(f"SELECT id, password FROM {table_name}")
            ).mappings().all()

            for row in rows:
                value = row["password"]
                if not value or is_protected_secret(value):
                    continue

                connection.execute(
                    text(
                        f"UPDATE {table_name} "
                        "SET password = :password WHERE id = :id"
                    ),
                    {
                        "password": protect_secret(value),
                        "id": row["id"],
                    },
                )
                migrated += 1

                if progress:
                    progress(table_name, row["id"])

    return migrated
