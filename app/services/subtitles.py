import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import pysubs2

SENTENCE_ENDINGS = (".", "!", "?")


@dataclass
class SubtitleLine:
    start_ms: int
    end_ms: int
    text: str


@dataclass
class Sentence:
    start_ms: int
    end_ms: int
    text: str


@dataclass
class CardMaterial:
    start_ms: int
    end_ms: int
    english: str
    chinese: Optional[str]


def sanitize_text(text: str) -> str:
    # Remove ASS tags like {\an8}, replace line breaks with space, collapse whitespace
    text = re.sub(r"{[^}]+}", "", text)
    text = text.replace("\n", " ").replace("\\N", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_subtitles(path: Path) -> List[SubtitleLine]:
    subs = pysubs2.load(str(path))
    lines: List[SubtitleLine] = []
    for event in subs:
        cleaned = sanitize_text(event.text)
        if not cleaned:
            continue
        lines.append(
            SubtitleLine(start_ms=int(event.start), end_ms=int(event.end), text=cleaned)
        )
    return lines


def split_segments(text: str) -> List[str]:
    # Split by punctuation boundaries but keep the delimiter.
    # Example: "Hi. How are you?" -> ["Hi.", "How are you?"]
    segments = re.split(r"(?<=[.!?])\s+", text)
    return [seg.strip() for seg in segments if seg.strip()]


def lines_to_sentences(lines: List[SubtitleLine]) -> List[Sentence]:
    sentences: List[Sentence] = []
    buffer: List[str] = []
    start_ms: Optional[int] = None
    end_ms: Optional[int] = None

    for line in lines:
        segments = split_segments(line.text)
        for seg in segments:
            if start_ms is None:
                start_ms = line.start_ms
            end_ms = line.end_ms
            buffer.append(seg)
            if seg.endswith(SENTENCE_ENDINGS):
                sentences.append(
                    Sentence(
                        start_ms=start_ms,
                        end_ms=end_ms,
                        text=" ".join(buffer).strip(),
                    )
                )
                buffer = []
                start_ms = None
                end_ms = None

        # if the line doesn't end a sentence, keep buffer for next line
    if buffer:
        sentences.append(
            Sentence(
                start_ms=start_ms or lines[0].start_ms,
                end_ms=end_ms or lines[-1].end_ms,
                text=" ".join(buffer).strip(),
            )
        )
    return sentences


def merge_sentences_to_cards(
    sentences: List[Sentence], sentences_per_card: int
) -> List[CardMaterial]:
    cards: List[CardMaterial] = []
    sentences_per_card = max(1, sentences_per_card)
    for i in range(0, len(sentences), sentences_per_card):
        chunk = sentences[i : i + sentences_per_card]
        if not chunk:
            continue
        english = " ".join(s.text for s in chunk).strip()
        start_ms = chunk[0].start_ms
        end_ms = chunk[-1].end_ms
        cards.append(
            CardMaterial(
                start_ms=start_ms,
                end_ms=end_ms,
                english=english,
                chinese=None,
            )
        )
    return cards


def chinese_for_range(lines: List[SubtitleLine], start_ms: int, end_ms: int) -> str:
    matched = []
    for line in lines:
        if line.end_ms < start_ms:
            continue
        if line.start_ms > end_ms:
            break
        matched.append(line.text)
    return " ".join(matched).strip()
