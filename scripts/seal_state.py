"""Store capture baselines with authenticated encryption for a public repository."""

import argparse
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12


def files(root):
    return {path.relative_to(root): path for path in root.rglob("*") if path.is_file()}


def sync(plaintext, encrypted, operation, key):
    cipher = AESGCM(key)
    if operation == "open":
        for relative, path in files(encrypted).items():
            sealed = path.read_bytes()
            data = cipher.decrypt(sealed[:NONCE_BYTES], sealed[NONCE_BYTES:], str(relative).encode())
            destination = plaintext / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        return

    old = files(encrypted)
    for relative, path in files(plaintext).items():
        data = path.read_bytes()
        aad = str(relative).encode()
        destination = old.pop(relative, None)
        if destination:
            sealed = destination.read_bytes()
            if cipher.decrypt(sealed[:NONCE_BYTES], sealed[NONCE_BYTES:], aad) == data:
                continue
        destination = encrypted / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        nonce = os.urandom(NONCE_BYTES)
        destination.write_bytes(nonce + cipher.encrypt(nonce, data, aad))
    for path in old.values():
        path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["open", "seal"])
    parser.add_argument("plaintext", type=Path)
    parser.add_argument("encrypted", type=Path)
    args = parser.parse_args()
    try:
        key = bytes.fromhex(os.environ["WATCH_STATE_KEY"])
        if len(key) != 32:
            raise ValueError
    except (KeyError, ValueError):
        parser.error("WATCH_STATE_KEY must be a 64-character hexadecimal secret")
    try:
        sync(args.plaintext, args.encrypted, args.operation, key)
    except InvalidTag:
        parser.exit(3, "error: the capture history could not be decrypted. WATCH_STATE_KEY differs from the key "
                       "that sealed it, or a snapshot file was altered.\n")


if __name__ == "__main__":
    main()
