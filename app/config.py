"""Loads config/config.json, each source it lists, and the user's own settings.

data/settings.json has the same shape and wins over both, so an app update never
overwrites what the user has set.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        if default is None:
            raise
        return default


def write_json(path, value):
    """Write beside the real file, then swap, so a crash cannot leave half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def merge(base, changes):
    result = dict(base)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            value = merge(result[key], value)
        result[key] = value
    return result


def load_config(data_dir=DATA_DIR, config_dir=CONFIG_DIR):
    settings = read_json(Path(data_dir) / "settings.json", {})
    source_settings = settings.get("sources", {})
    config = merge(
        read_json(Path(config_dir) / "config.json"),
        {k: v for k, v in settings.items() if k != "sources"},
    )
    config["sources"] = {
        name: merge(
            {"id": name, **read_json(Path(config_dir) / "sources" / (name + ".json"))},
            source_settings.get(name, {}),
        )
        for name in config["sources"]
    }
    return config


def save_settings(changes, data_dir=DATA_DIR):
    path = Path(data_dir) / "settings.json"
    write_json(path, merge(read_json(path, {}), changes))
