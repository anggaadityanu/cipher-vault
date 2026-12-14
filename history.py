import json
import threading
from datetime import datetime
from pathlib import Path

HISTORY_FILE = Path(__file__).with_name("history.json")
MAX_ENTRIES = 200
_lock = threading.Lock()


def load():
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def add(action, file_name, input_bytes, output_bytes, status, message=None, sha256=None):
    entry = {
        "waktu": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "aksi": action,
        "berkas": file_name,
        "ukuran_masuk": input_bytes,
        "ukuran_keluar": output_bytes,
        "status": status,
        "pesan": message,
        "sha256": sha256,
    }
    with _lock:
        items = load()
        items.insert(0, entry)
        HISTORY_FILE.write_text(
            json.dumps(items[:MAX_ENTRIES], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return entry


def clear():
    with _lock:
        HISTORY_FILE.write_text("[]", encoding="utf-8")