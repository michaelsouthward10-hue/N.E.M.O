"""Validated settings with recoverable, atomic writes."""
from copy import deepcopy
import logging
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

import yaml

from nemo.core.paths import CONFIG_DIR, CONFIG_PATH, DEFAULT_CONFIG_PATH
from nemo.version import APP_VERSION

DEFAULT_SETTINGS = {
    "project": {"name": "NEMO", "version": APP_VERSION},
    "vault": {"path": ""},
    "ai": {"provider": "ollama", "endpoint": "http://localhost:11434", "model": "qwen3:8b", "context_tokens": 8192, "embedding_model": ""},
    "indexing": {"automatic": True, "interval_seconds": 10},
    "memory": {"recall_other_conversations": False},
    "display": {"theme": "cyan"},
}
_recovery_notice = ""


def recovery_notice():
    """An actionable startup message for the desktop and CLI."""
    return _recovery_notice


def _warn(message):
    global _recovery_notice
    _recovery_notice = message
    logging.getLogger(__name__).warning("%s", message)


def _valid(section, key, default, value):
    if type(value) is not type(default):
        return False
    if (section, key) == ("ai", "endpoint"):
        try:
            url = urlsplit(value)
            return url.scheme in {"http", "https"} and bool(url.hostname) and (url.port is None or 0 < url.port <= 65535)
        except ValueError:
            return False
    if (section, key) == ("ai", "model"):
        return bool(value.strip())
    if (section, key) == ("ai", "context_tokens"):
        return 2048 <= value <= 32768
    if (section, key) == ("indexing", "interval_seconds"):
        return 5 <= value <= 86400
    if (section, key) == ("vault", "path"):
        return "\x00" not in value
    return True


def _validated(data):
    settings = deepcopy(DEFAULT_SETTINGS)
    if not isinstance(data, dict):
        return settings, ["settings document"]
    invalid = []
    for section, values in data.items():
        if section not in DEFAULT_SETTINGS:
            settings[section] = values
        elif not isinstance(values, dict):
            invalid.append(str(section))
        else:
            for key, value in values.items():
                if key not in DEFAULT_SETTINGS[section] or _valid(section, key, DEFAULT_SETTINGS[section][key], value):
                    settings[section][key] = value
                else:
                    invalid.append(f"{section}.{key}")
    settings["project"]["version"] = APP_VERSION
    return settings, invalid


def _backup(raw):
    """Keep the exact previously saved bytes before repairing settings."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="wb", dir=CONFIG_PATH.parent,
                                     prefix=f"{CONFIG_PATH.name}.invalid-", delete=False) as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
        return Path(file.name)


def load_settings():
    global _recovery_notice
    _recovery_notice = ""
    try:
        raw = CONFIG_PATH.read_bytes()
    except FileNotFoundError:
        settings = deepcopy(DEFAULT_SETTINGS)
        try:
            if DEFAULT_CONFIG_PATH != CONFIG_PATH and DEFAULT_CONFIG_PATH.exists():
                settings, _ = _validated(yaml.safe_load(DEFAULT_CONFIG_PATH.read_bytes()))
            save_settings(settings)
        except (OSError, yaml.YAMLError, UnicodeError):
            _warn("Could not initialize settings. Defaults are in use; check the settings directory and save again.")
        return settings
    except OSError:
        _warn("Could not read settings. Defaults are in use; check the settings file permissions before saving.")
        return deepcopy(DEFAULT_SETTINGS)

    try:
        settings, invalid = _validated(yaml.safe_load(raw))
    except (yaml.YAMLError, UnicodeError):
        settings, invalid = deepcopy(DEFAULT_SETTINGS), ["settings document"]

    if invalid:
        fields = ", ".join(invalid)
        try:
            backup = _backup(raw)
            save_settings(settings)
            _warn(f"Recovered invalid settings ({fields}). Original saved as {backup.name}. Review AI and vault settings.")
        except OSError:
            _warn(f"Recovered invalid settings ({fields}) in memory only. The original settings file was not replaced. Review file permissions and settings.")
    return settings


def save_settings(settings):
    """Write a temporary file beside the original, then replace atomically."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CONFIG_PATH.parent,
                                         prefix=".settings-", suffix=".tmp", delete=False) as file:
            name = file.name
            yaml.safe_dump(settings, file, sort_keys=False, allow_unicode=True)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, CONFIG_PATH)
    finally:
        if name and Path(name).exists():
            Path(name).unlink()
