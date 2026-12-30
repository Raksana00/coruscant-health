import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings


def _master():
    return AESGCM(hashlib.sha256(settings.DOCUMENT_MASTER_KEY.encode()).digest())


def encrypt(data, context):
    key = AESGCM.generate_key(256)
    n1, n2 = os.urandom(12), os.urandom(12)
    return n1 + _master().encrypt(n1, key, context), n2 + AESGCM(key).encrypt(n2, data, context)


def decrypt(wrapped, blob, context):
    wrapped, blob = bytes(wrapped), bytes(blob)
    key = _master().decrypt(wrapped[:12], wrapped[12:], context)
    return AESGCM(key).decrypt(blob[:12], blob[12:], context)
