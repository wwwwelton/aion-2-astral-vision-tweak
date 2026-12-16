"""Edição pontual de INIs vizinhos, com backups independentes e sem reformatar o arquivo."""
import os
import re
import stat
import tempfile
from collections import Counter
from pathlib import Path

import config_lock

HEADER = re.compile(r"^\s*\[([^\]\r\n]+)\]\s*$")


def _file(engine: Path, path: Path, backup_for: Path | None = None) -> Path:
    root = engine.parent.resolve()
    if path.is_symlink() or path.parent.resolve() != root or not path.is_file():
        raise ValueError("Escolha um arquivo regular desta pasta, sem links simbólicos.")
    if backup_for is None:
        if path.suffix.lower() != ".ini" or path.name.lower() == engine.name.lower():
            raise ValueError("Use o gerenciador principal para o Engine.ini.")
    elif not path.name.startswith(backup_for.name + ".astral-backup-"):
        raise ValueError("Backup não pertence a este arquivo.")
    if path.stat().st_nlink != 1:
        raise ValueError("Arquivos com hard links não podem ser editados.")
    return path


def list_files(engine: Path) -> list[Path]:
    files = []
    for path in engine.parent.iterdir():
        if path.suffix.lower() == ".ini" and path.name.lower() != engine.name.lower():
            if not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1:
                files.append(path)
    return sorted(files, key=lambda path: path.name.lower())


def _decode(data: bytes) -> tuple[str, str]:
    encoding = ("utf-16-le" if data.startswith(b"\xff\xfe")
                else "utf-16-be" if data.startswith(b"\xfe\xff")
                else "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8")
    return data.decode(encoding), encoding


def _rows(text: str):
    section, rows, arrays = "", [], set()
    for index, line in enumerate(text.splitlines(keepends=True)):
        body = line.rstrip("\r\n")
        if index == 0:
            body = body.lstrip("\ufeff")
        header = HEADER.fullmatch(body)
        if header:
            section = header.group(1).strip()
        elif "=" in body and body.strip() and body.lstrip()[0] not in ";#":
            key, value = body.split("=", 1)
            key = key.strip()
            if key and key[0] in "+-.!":
                arrays.add((section.lower(), key[1:].strip().lower()))
            elif key:
                rows.append((index, section, key, value.strip()))
    return [row for row in rows if (row[1].lower(), row[2].lower()) not in arrays]


def entries(engine: Path, path: Path) -> list[tuple[str, str, str]]:
    text, _ = _decode(_file(engine, path).read_bytes())
    rows = list(_rows(text))
    counts = Counter((section.lower(), key.lower()) for _, section, key, _ in rows)
    return [(section, key, value) for _, section, key, value in rows
            if counts[section.lower(), key.lower()] == 1]


def backups(engine: Path, path: Path) -> list[Path]:
    _file(engine, path)
    return sorted((p for p in path.parent.iterdir()
                   if p.name.startswith(path.name + ".astral-backup-")
                   and p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1),
                  key=lambda p: p.stat().st_mtime_ns, reverse=True)


def _replace(engine: Path, path: Path, before: bytes, after: bytes) -> Path:
    _file(engine, path)
    mode = stat.S_IMODE(path.stat().st_mode)
    fd, backup_name = tempfile.mkstemp(prefix=path.name + ".astral-backup-", dir=path.parent)
    backup = Path(backup_name)
    with os.fdopen(fd, "wb") as stream:
        stream.write(before)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".astral-tmp-", dir=path.parent)
    temporary = Path(temp_name)
    writable = False
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(after)
        _file(engine, path)
        if path.read_bytes() != before:
            raise ValueError("O arquivo mudou durante a edição; abra-o novamente.")
        os.chmod(path, mode | stat.S_IWRITE)
        writable = True
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
        if writable:
            os.chmod(path, mode)
    return backup


@config_lock.serialized
def update(engine: Path, path: Path, section: str, key: str, value: str,
           *, expected: bytes | None = None) -> Path:
    if (not all(isinstance(v, str) and not any(c in v for c in "\r\n\x00\v\f\x1c\x1d\x1e\x85\u2028\u2029")
                for v in (section, key, value)) or not key.strip()
            or key[0] in ";#+-.!" or "=" in key):
        raise ValueError("Informe seção, chave e valor em uma única linha.")
    before = _file(engine, path).read_bytes()
    if expected is not None and before != expected:
        raise ValueError("O arquivo mudou desde a seleção; abra-o novamente.")
    text, encoding = _decode(before)
    matches = [row for row in _rows(text) if row[1].lower() == section.lower()
               and row[2].lower() == key.lower()]
    if len(matches) != 1:
        raise ValueError("Chave ausente ou repetida; nenhuma alteração feita.")
    lines = text.splitlines(keepends=True)
    index = matches[0][0]
    line = lines[index]
    body = line.rstrip("\r\n")
    prefix, old = body.split("=", 1)
    padding = old[:len(old) - len(old.lstrip())]
    lines[index] = prefix + "=" + padding + value + line[len(body):]
    return _replace(engine, path, before, "".join(lines).encode(encoding))


@config_lock.serialized
def restore(engine: Path, path: Path, backup: Path) -> Path:
    before = _file(engine, path).read_bytes()
    after = _file(engine, backup, path).read_bytes()
    return _replace(engine, path, before, after)
