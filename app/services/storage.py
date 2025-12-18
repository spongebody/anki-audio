import json
import uuid
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_ROOT = BASE_DIR / "data" / "sessions"


def init_storage() -> None:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)


def create_session_dir() -> Path:
    init_storage()
    session_id = uuid.uuid4().hex
    session_dir = DATA_ROOT / session_id
    (session_dir / "clips").mkdir(parents=True, exist_ok=True)
    (session_dir / "exports").mkdir(parents=True, exist_ok=True)
    return session_dir


def session_path(session_id: str) -> Path:
    return DATA_ROOT / session_id


def save_upload(upload_file, target_path: Path) -> Path:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with target_path.open("wb") as out_file:
        for chunk in iter(lambda: upload_file.file.read(1024 * 1024), b""):
            out_file.write(chunk)
    upload_file.file.close()
    return target_path


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
