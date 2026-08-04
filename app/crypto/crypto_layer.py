import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def encrypt_data(key: bytes, data: bytes, associated_data: bytes = None) -> bytes:
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    return nonce + aesgcm.encrypt(nonce, data, associated_data)


def decrypt_data(key: bytes, payload: bytes, associated_data: bytes = None) -> bytes:
    nonce = payload[:12]
    ciphertext = payload[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext, associated_data)
