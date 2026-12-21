"""Authenticated streaming files. Only publish whole snapshot directories."""
import io
import json
import os
import re
import shutil
import time
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

NAME = re.compile(r"cef5-[0-9]{10}-[a-f0-9]{16}")
PARTS = ("database", "media", "redis", "scheduler")
BLOCK = 1024 * 1024


def context(key, path, nonce, tag=None):
    if len(key) != 32:
        raise ValueError("Expected 32 raw key bytes")
    cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag))
    ctx = cipher.encryptor() if tag is None else cipher.decryptor()
    ctx.authenticate_additional_data((path.parent.name.removesuffix(".partial") + "/" + path.name).encode())
    return ctx


def seal(key, path, stream):
    nonce = os.urandom(12)
    writer = context(key, path, nonce)
    with path.open("xb") as out:
        out.write(nonce)
        while chunk := stream.read(BLOCK):
            out.write(writer.update(chunk))
        out.write(writer.finalize())
        out.write(writer.tag)
        out.flush()
        os.fsync(out.fileno())


def read(key, path, target=None):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Invalid snapshot part")
    with path.open("rb") as source:
        size = source.seek(-16, 2)
        tag = source.read(16)
        source.seek(0)
        reader = context(key, path, source.read(12), tag)
        while source.tell() < size:
            block = source.read(min(BLOCK, size-source.tell()))
            if not block:
                raise ValueError("Truncated snapshot")
            clear = reader.update(block)
            if target is not None:
                target.write(clear)
        reader.finalize()


def manifest(key, folder, full=False):
    if folder.is_symlink() or not NAME.fullmatch(folder.name):
        raise ValueError("Unexpected snapshot name")
    buf = io.BytesIO()
    read(key, folder / "manifest", buf)
    data = json.loads(buf.getvalue())
    for name in PARTS:
        part = folder/name
        if part.is_symlink() or not part.is_file() or part.stat().st_size != data["sizes"][name]:
            raise ValueError("Invalid part")
        if full:
            read(key, part)
    return data


def snapshots(root):
    return sorted((p for p in Path(root).iterdir() if NAME.fullmatch(p.name)), reverse=True)


def prune(root, key, now=None):
    # Only after successful restore. Keep at least two generations.
    cutoff = (time.time() if now is None else now) - 14 * 86400
    for folder in snapshots(root)[2:]:
        if int(folder.name.split("-")[1]) >= cutoff:
            continue
        manifest(key, folder, full=True)
        if {p.name for p in folder.iterdir()} != {*PARTS, "manifest"}:
            raise ValueError("Unexpected backup directory content")
        shutil.rmtree(folder)
