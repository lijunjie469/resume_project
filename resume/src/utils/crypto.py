"""API Key 加解密 — AES-256-GCM"""
import os
import hashlib
import base64
import secrets
import logging
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

logger = logging.getLogger(__name__)

_ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")


def _get_key() -> bytes:
    """从环境变量 ENCRYPTION_KEY 派生 32 字节 AES-256 密钥"""
    if not _ENCRYPTION_KEY:
        raise RuntimeError("ENCRYPTION_KEY 环境变量未设置，无法加解密 API Key")
    return hashlib.sha256(_ENCRYPTION_KEY.encode()).digest()


def encrypt(plaintext: str) -> str:
    """AES-256-GCM 加密，返回 base64(nonce + ciphertext)"""
    if not plaintext:
        return ""
    key = _get_key()
    nonce = secrets.token_bytes(12)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode()


def decrypt(ciphertext: str) -> str:
    """解密 AES-256-GCM，返回明文"""
    if not ciphertext:
        return ""
    key = _get_key()
    raw = base64.b64decode(ciphertext)
    nonce, data = raw[:12], raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, data, None).decode("utf-8")
