"""Merge dos INIs do Ultra com backups, rollback e recuperação de escrita interrompida."""
import base64
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

import sibling_ini
import config_lock

FILES = ("GameUserSettings.ini", "Scalability.ini")
CLIENT_KEYS = {"sg.cloudquality", "sg.modelquality", "sg.massivegamequality"}


def _digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _read(path):
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
        raise ValueError(f"Arquivo não regular ou com links: {path.name}")
    return path.read_bytes() if path.exists() else None


def _mode(path):
    return stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600


def _write(path, data, mode, replace):
    before = _read(path)
    if data is None:
        if path.exists():
            os.chmod(path, mode | stat.S_IWRITE)
            try:
                path.unlink()
            except OSError:
                os.chmod(path, mode)
                raise
        return
    fd, name = tempfile.mkstemp(prefix=path.name + ".astral-tmp-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        if _read(path) != before:
            raise ValueError(f"{path.name} mudou durante a preparação da gravação.")
        if path.exists():
            os.chmod(path, _mode(path) | stat.S_IWRITE)
        replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
        if path.exists():
            os.chmod(path, mode)


def _settings(data):
    text, _ = sibling_ini._decode(data or b"")
    return {(section.lower(), key.lower()): value
            for _, section, key, value in sibling_ini._rows(text)}


def _patch(data, values, headers=None, names=None):
    text, encoding = sibling_ini._decode(data or b"")
    newline = "\r\n" if "\r\n" in text or data is None else "\n"
    out, seen = [], set()
    section = ""

    def emit(name):
        pending = [(key, value) for (owner, key), value in values.items()
                   if owner == name and (owner, key) not in seen and value is not None]
        if pending and out and not out[-1].endswith(("\r", "\n")):
            out[-1] += newline
        for key, value in pending:
            label = (names or {}).get((name, key), key)
            out.append(f"{label}={value}{newline}")
            seen.add((name, key))

    for index, line in enumerate(text.splitlines(keepends=True)):
        body = line.rstrip("\r\n")
        header = sibling_ini.HEADER.fullmatch(body.lstrip("\ufeff") if index == 0 else body)
        if header:
            emit(section)
            section = header.group(1).strip().lower()
        elif "=" in body and body.strip() and body.lstrip()[0] not in ";#+-.!":
            key, old_value = body.split("=", 1)
            clean_key = key.lstrip("\ufeff") if index == 0 else key
            pair = (section, clean_key.strip().lower())
            if pair in values:
                if pair not in seen and values[pair] is not None:
                    padding = old_value[:len(old_value) - len(old_value.lstrip())]
                    out.append(key + "=" + padding + values[pair] + line[len(body):])
                seen.add(pair)
                continue
        out.append(line)
    emit(section)
    for name, key in values:
        if values[name, key] is not None and (name, key) not in seen:
            if out and not out[-1].endswith(("\r", "\n")):
                out[-1] += newline
            out.append(f"[{(headers or {}).get(name, name)}]{newline}")
            emit(name)
    return "".join(out).encode(encoding)


def _paths(engine):
    return (engine.with_name(engine.name + ".astral-ultra.json"),
            engine.with_name(engine.name + ".astral-ultra.pending.json"))


def pending(engine):
    return _paths(engine)[1].exists()


def _unpack(value):
    return base64.b64decode(value, validate=True) if value is not None else None


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _validate_receipt(records):
    if not isinstance(records, dict) or not records.keys() <= set(FILES):
        raise ValueError("Estado dos INIs Ultra inválido.")
    for record in records.values():
        if (not isinstance(record, dict) or set(record) != {"backup", "baseline", "written", "settings"}
                or not _hash(record["written"])
                or (record["backup"] is not None and not isinstance(record["backup"], str))
                or (record["baseline"] is not None and not _hash(record["baseline"]))
                or not isinstance(record["settings"], list)):
            raise ValueError("Registro dos INIs Ultra inválido.")
        for setting in record["settings"]:
            if (not isinstance(setting, list) or len(setting) != 3
                    or not all(isinstance(value, str) and not any(c in value for c in "\r\n\x00")
                               for value in setting)
                    or not setting[0] or not setting[1]):
                raise ValueError("Chave gerenciada pelo Ultra inválida.")


def _transaction(engine, changes, replace, expected=None):
    _, journal = _paths(engine)
    entries = {}
    for path, after in changes.items():
        before = _read(path)
        if expected is not None and path in expected and before != expected[path]:
            raise ValueError(f"{path.name} mudou durante a preparação; reaplique.")
        entries[path.name] = {"before": base64.b64encode(before).decode("ascii") if before is not None else None,
                              "mode": _mode(path), "after": _digest(after)}
    _write(journal, json.dumps(entries).encode("utf-8"), 0o600, replace)
    written = []
    try:
        for path, data in changes.items():
            record = entries[path.name]
            if _read(path) != _unpack(record["before"]):
                raise ValueError(f"{path.name} mudou durante a gravação; reaplique.")
            written.append(path)
            _write(path, data, record["mode"], replace)
    except Exception:
        try:
            for path in reversed(written):
                record = entries[path.name]
                if _read(path) == _unpack(record["before"]):
                    if path.exists():
                        os.chmod(path, record["mode"])
                    continue
                if _digest(_read(path)) != record["after"]:
                    raise OSError(f"{path.name} mudou durante o rollback.")
                _write(path, _unpack(record["before"]), record["mode"], replace)
            journal.unlink()
        except Exception as error:
            raise OSError("Escrita incompleta: feche o jogo e reabra o instalador para recuperar os INIs.") from error
        raise
    journal.unlink()


@config_lock.serialized
def recover(engine, replace=os.replace):
    receipt, journal = _paths(engine)
    data = _read(journal)
    if data is None:
        return
    records = json.loads(data)
    allowed = {*FILES, engine.name, "Engine.ini.astralvision.json", receipt.name}
    if not isinstance(records, dict) or not records.keys() <= allowed:
        raise ValueError("Diário de recuperação Ultra inválido.")
    for record in records.values():
        if (not isinstance(record, dict) or set(record) != {"before", "mode", "after"}
                or type(record["mode"]) is not int or not 0 <= record["mode"] <= 0o777
                or (record["before"] is not None and not isinstance(record["before"], str))
                or (record["after"] is not None and not _hash(record["after"]))):
            raise ValueError("Registro de recuperação Ultra inválido.")
        _unpack(record["before"])
    for name, record in reversed(list(records.items())):
        path = engine.parent / name
        before = _unpack(record["before"])
        current = _read(path)
        if current == before:
            if path.exists():
                os.chmod(path, record["mode"])
            continue
        if _digest(current) != record["after"]:
            raise ValueError(f"{name} mudou após a interrupção; preserve o diário e os backups para recuperação manual.")
        _write(path, before, record["mode"], replace)
    journal.unlink()


def _baseline(engine, name, current, record):
    if record is None:
        return current
    backup_name = record["backup"]
    if backup_name is not None:
        if (Path(backup_name).name != backup_name or
                not backup_name.startswith(name + ".astral-ultra-backup-")):
            raise ValueError("Caminho de backup Ultra inválido.")
        original = _read(engine.parent / backup_name)
        if original is None or _digest(original) != record["baseline"]:
            raise ValueError(f"Backup Ultra ausente ou alterado: {backup_name}")
    else:
        original = None
    if _digest(current) == record["written"]:
        return original
    if current is None:
        return None
    old = _settings(original)
    now = _settings(current)
    restore = {(section, key): old.get((section, key))
               for section, key, value in record["settings"] if now.get((section, key)) == value}
    restored = _patch(current, restore)
    if original is None:
        text, _ = sibling_ini._decode(restored)
        if not any(line.strip() and not sibling_ini.HEADER.fullmatch(line.strip()) for line in text.splitlines()):
            return None
    return restored


@config_lock.serialized
def apply(engine, folder, updates, replace=os.replace):
    """Aplica/restaura os dois INIs junto do Engine.ini e do estado do instalador."""
    if not set(updates) <= {engine, engine.with_name("Engine.ini.astralvision.json")}:
        raise ValueError("Destino de atualização Ultra inválido.")
    receipt, journal = _paths(engine)
    if pending(engine):
        raise ValueError("Recuperação Ultra pendente; reabra o instalador com o jogo fechado.")
    previous = json.loads(_read(receipt) or b"{}")
    _validate_receipt(previous)
    changes, expected, records = {}, {}, {}
    for name in FILES:
        path = engine.parent / name
        current = _read(path)
        expected[path] = current
        base = _baseline(engine, name, current, previous.get(name))
        if folder is None:
            if name in previous:
                changes[path] = base
            continue
        template = _read(folder / name)
        if template is None:
            raise FileNotFoundError(f"Arquivo complementar do Ultra ausente: {name}")
        values = _settings(template)
        if name == "GameUserSettings.ini":
            existing = _settings(base)
            values = {pair: value for pair, value in values.items()
                      if pair[1] not in CLIENT_KEYS or pair in existing}
        template_text, _ = sibling_ini._decode(template)
        rows = sibling_ini._rows(template_text)
        headers = {section.lower(): section for _, section, _, _ in rows}
        names = {(section.lower(), key.lower()): key for _, section, key, _ in rows}
        after = _patch(base, values, headers, names)
        backup = None
        if base is not None:
            fd, filename = tempfile.mkstemp(prefix=name + ".astral-ultra-backup-", dir=engine.parent)
            backup = Path(filename).name
            with os.fdopen(fd, "wb") as stream:
                stream.write(base)
        records[name] = {"backup": backup, "baseline": _digest(base), "written": _digest(after),
                         "settings": [[section, key, value] for (section, key), value in values.items()]}
        changes[path] = after
    if folder is not None or previous:
        changes[receipt] = json.dumps(records, indent=2).encode("utf-8") if records else None
    changes.update(updates)
    if any(path.parent != engine.parent for path in changes):
        raise ValueError("Arquivos Ultra devem ficar na mesma pasta do Engine.ini.")
    _transaction(engine, changes, replace, expected)
