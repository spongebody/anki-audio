import shutil
from pathlib import Path
from typing import List

from pydub import AudioSegment


class FFmpegNotFoundError(RuntimeError):
    pass


def ensure_ffmpeg_available() -> None:
    if AudioSegment.converter or shutil.which("ffmpeg"):
        return
    raise FFmpegNotFoundError(
        "ffmpeg not found. Install ffmpeg and ensure it is on PATH so pydub can cut audio."
    )


def load_audio(path: Path) -> AudioSegment:
    ensure_ffmpeg_available()
    return AudioSegment.from_file(path)


def slice_audio(
    audio: AudioSegment, start_ms: int, end_ms: int, target: Path
) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    # clamp to audio length
    start_ms = max(0, start_ms)
    end_ms = min(len(audio), end_ms)
    if end_ms <= start_ms:
        end_ms = min(len(audio), start_ms + 1500)  # fallback at least 1.5s
    clip = audio[start_ms:end_ms]
    clip.export(target, format="mp3", bitrate="128k")
    return target
