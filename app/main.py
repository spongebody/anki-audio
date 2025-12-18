import asyncio
import os
import re
from pathlib import Path
from typing import List, Optional

from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .services import subtitles as subs
from .services.anki_export import create_apkg, push_to_ankiconnect
from .services.audio import FFmpegNotFoundError, load_audio, slice_audio
from .services.llm import OpenRouterClient
from .services.storage import DATA_ROOT, create_session_dir, read_json, save_upload, session_path, write_json

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # 200MB

DATA_ROOT.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Anki Audio Card Generator", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static mounts
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/sessions", StaticFiles(directory=DATA_ROOT), name="sessions")


class CardOut(BaseModel):
    index: int
    start: float
    end: float
    english: str
    chinese: str
    tags: List[str]
    audio_url: str


class PrepareResponse(BaseModel):
    session_id: str
    deck_name: str
    total_cards: int
    preview: List[CardOut]
    warnings: List[str] = []


class ExportRequest(BaseModel):
    session_id: str
    deck_name: Optional[str] = None
    tags: Optional[List[str]] = None


class ExportResponse(BaseModel):
    deck_name: str
    download_url: str
    total_cards: int


def _default_deck_name(sub_path: Path) -> str:
    return f"English::Audio::{sub_path.stem or 'Deck'}"


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[\\\\/:*?\"<>|]", "_", name)
    cleaned = cleaned.strip().strip(".")
    return cleaned or "deck"


def _parse_tags(raw: str) -> List[str]:
    if not raw:
        return []
    tags = []
    for part in re.split(r"[;,\\s]+", raw):
        if part:
            tags.append(part.strip())
    return tags


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/prepare", response_model=PrepareResponse)
async def prepare_cards(
    audio: UploadFile = File(...),
    subtitle_en: UploadFile = File(...),
    subtitle_zh: Optional[UploadFile] = File(None),
    sentences_per_card: int = Form(1),
    deck_name: str = Form(""),
    tags: str = Form(""),
    use_llm_translation: bool = Form(False),
    llm_model: str = Form("gpt-4o-mini"),
    skip_chinese: bool = Form(False),
):
    if sentences_per_card < 1:
        sentences_per_card = 1
    session_dir = create_session_dir()
    session_id = session_dir.name
    warnings: List[str] = []

    source_dir = session_dir / "source"
    source_dir.mkdir(parents=True, exist_ok=True)
    audio_path = source_dir / audio.filename
    en_path = source_dir / subtitle_en.filename
    zh_path = source_dir / subtitle_zh.filename if subtitle_zh else None

    # 用户选择仅英文卡片时，忽略中文字幕及翻译
    if skip_chinese:
        subtitle_zh = None
        zh_path = None

    try:
        save_upload(audio, audio_path)
        save_upload(subtitle_en, en_path)
        if subtitle_zh:
            save_upload(subtitle_zh, zh_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to save uploads: {exc}") from exc

    if audio_path.stat().st_size > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Audio file too large. Max 200MB per spec.",
        )
    if en_path.stat().st_size > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400, detail="Subtitle file too large. Max 200MB per spec."
        )

    deck_name = deck_name.strip() or _default_deck_name(en_path)
    tag_list = _parse_tags(tags)

    try:
        en_lines = subs.load_subtitles(en_path)
        sentences = subs.lines_to_sentences(en_lines)
        materials = subs.merge_sentences_to_cards(sentences, sentences_per_card)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse subtitles: {exc}") from exc

    zh_lines = []
    if zh_path:
        try:
            zh_lines = subs.load_subtitles(zh_path)
        except Exception as exc:
            warnings.append(f"Failed to parse Chinese subtitle: {exc}")

    for mat in materials:
        if zh_lines:
            mat.chinese = subs.chinese_for_range(zh_lines, mat.start_ms, mat.end_ms)

    # LLM translation fallback
    api_key = os.getenv("OPENROUTER_API_KEY", "")
    llm_client = OpenRouterClient(api_key=api_key, model=llm_model)
    if use_llm_translation and skip_chinese:
        warnings.append("Skip Chinese enabled; ignore LLM translation.")
    if use_llm_translation and not skip_chinese and not api_key:
        warnings.append("OPENROUTER_API_KEY missing, skip LLM translation.")
    if use_llm_translation and not skip_chinese and llm_client.available and not zh_lines:
        for mat in materials:
            translation = await llm_client.translate(mat.english)
            if translation:
                mat.chinese = translation
            else:
                mat.chinese = mat.chinese or ""
    else:
        for mat in materials:
            mat.chinese = mat.chinese or ""

    # Audio slicing
    try:
        audio_seg = await asyncio.to_thread(load_audio, audio_path)
    except FFmpegNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read audio: {exc}") from exc

    cards_payload = []
    for idx, mat in enumerate(materials, start=1):
        clip_path = session_dir / "clips" / f"card_{idx:04d}.mp3"
        await asyncio.to_thread(slice_audio, audio_seg, mat.start_ms, mat.end_ms, clip_path)
        card = {
            "index": idx,
            "start": round(mat.start_ms / 1000, 3),
            "end": round(mat.end_ms / 1000, 3),
            "english": mat.english,
            "chinese": mat.chinese,
            "tags": tag_list,
            "audio_url": f"/sessions/{session_id}/clips/{clip_path.name}",
            "audio_path": str(clip_path),
        }
        cards_payload.append(card)

    session_data = {
        "session_id": session_id,
        "deck_name": deck_name,
        "tags": tag_list,
        "audio_path": str(audio_path),
        "subtitle_en": str(en_path),
        "subtitle_zh": str(zh_path) if zh_path else None,
        "cards": cards_payload,
    }
    write_json(session_dir / "session.json", session_data)

    preview = [CardOut(**c) for c in cards_payload[:10]]
    return PrepareResponse(
        session_id=session_id,
        deck_name=deck_name,
        total_cards=len(cards_payload),
        preview=preview,
        warnings=warnings,
    )


@app.post("/api/export/apkg", response_model=ExportResponse)
async def export_apkg(payload: ExportRequest):
    session_dir = session_path(payload.session_id)
    session_file = session_dir / "session.json"
    session_data = read_json(session_file)
    if not session_data:
        raise HTTPException(status_code=404, detail="Session not found, please prepare again.")

    deck_name = payload.deck_name or session_data.get("deck_name") or "English::Audio"
    tags = payload.tags or session_data.get("tags", [])
    cards = session_data.get("cards", [])
    if not cards:
        raise HTTPException(status_code=400, detail="No cards found to export.")

    # update tags if provided
    if tags:
        for card in cards:
            card["tags"] = tags
    apkg_name = f"{_safe_filename(deck_name)}.apkg"
    output_path = session_dir / "exports" / apkg_name
    await asyncio.to_thread(create_apkg, cards, deck_name, output_path)

    download_url = f"/sessions/{payload.session_id}/exports/{apkg_name}"
    return ExportResponse(deck_name=deck_name, download_url=download_url, total_cards=len(cards))


class AnkiConnectRequest(BaseModel):
    session_id: str
    deck_name: Optional[str] = None
    tags: Optional[List[str]] = None


@app.post("/api/export/ankiconnect")
async def export_ankiconnect(payload: AnkiConnectRequest):
    session_dir = session_path(payload.session_id)
    session_data = read_json(session_dir / "session.json")
    if not session_data:
        raise HTTPException(status_code=404, detail="Session not found.")
    deck_name = payload.deck_name or session_data.get("deck_name") or "English::Audio"
    tags = payload.tags or session_data.get("tags", [])
    cards = session_data.get("cards", [])
    if not cards:
        raise HTTPException(status_code=400, detail="No cards found to export.")
    if tags:
        for card in cards:
            card["tags"] = tags
    error = await push_to_ankiconnect(cards, deck_name)
    if error:
        raise HTTPException(status_code=500, detail=error)
    return {"deck_name": deck_name, "total_cards": len(cards)}
