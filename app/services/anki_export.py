import base64
import hashlib
from pathlib import Path
from typing import List, Optional

import genanki
import httpx


def _deck_id(deck_name: str) -> int:
    digest = hashlib.sha256(deck_name.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def create_apkg(
    cards: List[dict], deck_name: str, output_path: Path
) -> Path:
    model_id = 2024121801
    model = genanki.Model(
        model_id,
        "AudioBasic",
        fields=[
            {"name": "Audio"},
            {"name": "English"},
            {"name": "Chinese"},
            {"name": "Tags"},
        ],
        templates=[
            {
                "name": "Card 1",
                "qfmt": "{{Audio}}",
                "afmt": "{{FrontSide}}<hr id=answer><div>{{English}}</div><div>{{Chinese}}</div><div>{{Tags}}</div>",
            }
        ],
        css=".card { font-family: arial; font-size: 20px; }",
    )

    deck = genanki.Deck(_deck_id(deck_name), deck_name)
    media_files: List[str] = []
    for card in cards:
        audio_filename = Path(card["audio_path"]).name
        english = card.get("english") or ""
        chinese = card.get("chinese") or ""
        tags = card.get("tags", [])
        note = genanki.Note(
            model=model,
            fields=[f"[sound:{audio_filename}]", english, chinese, " ".join(tags)],
            tags=tags,
        )
        deck.add_note(note)
        media_files.append(str(card["audio_path"]))

    package = genanki.Package(deck)
    package.media_files = media_files
    output_path.parent.mkdir(parents=True, exist_ok=True)
    package.write_to_file(str(output_path))
    return output_path


async def push_to_ankiconnect(
    cards: List[dict],
    deck_name: str,
    api_url: str = "http://127.0.0.1:8765",
    model_name: str = "Basic",
) -> Optional[str]:
    """
    Returns error message if failed; None on success.
    """
    async with httpx.AsyncClient(timeout=30) as client:
        # ensure deck exists
        await client.post(
            api_url,
            json={"action": "createDeck", "version": 6, "params": {"deck": deck_name}},
        )

        for card in cards:
            try:
                audio_path: Path = Path(card["audio_path"])
                audio_filename = audio_path.name
                english = card.get("english") or ""
                chinese = card.get("chinese") or ""
                tags = card.get("tags", [])
                back = "<br>".join(filter(None, [english, chinese, " ".join(tags)]))
                audio_b64 = base64.b64encode(audio_path.read_bytes()).decode("utf-8")
                note = {
                    "deckName": deck_name,
                    "modelName": model_name,
                    "fields": {"Front": f"[sound:{audio_filename}]", "Back": back},
                    "tags": tags,
                    "audio": [
                        {
                            "filename": audio_filename,
                            "data": audio_b64,
                            "fields": ["Front"],
                        }
                    ],
                }
                payload = {"action": "addNote", "version": 6, "params": {"note": note}}
                resp = await client.post(api_url, json=payload)
                data = resp.json()
                if data.get("error"):
                    return str(data["error"])
            except Exception as exc:
                return str(exc)
    return None
