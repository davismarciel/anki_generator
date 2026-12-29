from __future__ import annotations

import hashlib
import html
import io
import re
import tempfile
import unicodedata
from pathlib import Path

import genanki

ANKI_ID_MIN = 1 << 30
ANKI_ID_RANGE = 1 << 30


def stable_anki_id(namespace: str, value: str) -> int:
    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    digest = hashlib.blake2b(f"{namespace}:{normalized}".encode(), digest_size=8).digest()
    return ANKI_ID_MIN + (int.from_bytes(digest, "big") % ANKI_ID_RANGE)


def safe_download_name(deck_name: str) -> str:
    normalized = unicodedata.normalize("NFKC", deck_name)
    normalized = re.sub(r"[\\/\x00-\x1f\x7f]+", "-", normalized)
    normalized = re.sub(r"[^\w(). -]+", "", normalized, flags=re.UNICODE)
    normalized = re.sub(r"[\s.]+", "_", normalized).strip("_-.")
    return f"{normalized[:100] or 'deck'}.apkg"


def normalize_tags(raw_tags: str) -> list[str]:
    tags = []
    seen = set()
    for value in re.split(r"[,\s]+", raw_tags):
        tag = re.sub(r"[^\w:-]+", "_", value.strip(), flags=re.UNICODE).strip("_")
        if tag and tag.casefold() not in seen:
            seen.add(tag.casefold())
            tags.append(tag)
    return tags[:50]


def _card_css(theme: str, font_size: int) -> str:
    palettes = {
        "automatic": ("#f7f8fc", "#151821", "#dfe3ed", "#11141b", "#eef1f8", "#303746"),
        "light": ("#f7f8fc", "#151821", "#dfe3ed", "#f7f8fc", "#151821", "#dfe3ed"),
        "dark": ("#11141b", "#eef1f8", "#303746", "#11141b", "#eef1f8", "#303746"),
    }
    light_bg, light_text, light_border, dark_bg, dark_text, dark_border = palettes[theme]
    return f"""
.card {{
  box-sizing: border-box;
  min-height: 100%;
  padding: 28px 22px;
  background: {light_bg};
  color: {light_text};
  font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: {font_size}px;
  line-height: 1.45;
  text-align: center;
}}
.card-content {{ max-width: 760px; margin: 0 auto; overflow-wrap: anywhere; }}
.front {{ font-weight: 650; }}
.back {{ font-size: 0.78em; }}
.answer-divider {{ border: 0; border-top: 1px solid {light_border}; margin: 24px auto; max-width: 420px; }}
.nightMode .card, .night_mode .card {{ background: {dark_bg}; color: {dark_text}; }}
.nightMode .answer-divider, .night_mode .answer-divider {{ border-color: {dark_border}; }}
""".strip()


def _build_model(note_type: str, theme: str, font_size: int) -> genanki.Model:
    templates = [
        {
            "name": "Frente → Verso",
            "qfmt": '<div class="card-content"><div class="front">{{Frente}}</div></div>',
            "afmt": (
                '<div class="card-content"><div class="front">{{Frente}}</div>'
                '<hr class="answer-divider"><div class="back">{{Verso}}</div></div>'
            ),
        }
    ]
    if note_type == "bidirectional":
        templates.append(
            {
                "name": "Verso → Frente",
                "qfmt": '<div class="card-content"><div class="front">{{Verso}}</div></div>',
                "afmt": (
                    '<div class="card-content"><div class="front">{{Verso}}</div>'
                    '<hr class="answer-divider"><div class="back">{{Frente}}</div></div>'
                ),
            }
        )

    model_version = f"front-back-v2:{note_type}:{theme}:{font_size}"
    return genanki.Model(
        stable_anki_id("anki-generator:model", model_version),
        f"Anki Generator — {'Bidirecional' if note_type == 'bidirectional' else 'Básico'}",
        fields=[{"name": "Frente"}, {"name": "Verso"}],
        templates=templates,
        css=_card_css(theme, font_size),
    )


def build_apkg(
    deck_name: str,
    cards: list[tuple[str, str]],
    *,
    subdeck: str = "",
    raw_tags: str = "",
    note_type: str = "basic",
    theme: str = "automatic",
    font_size: int = 34,
) -> io.BytesIO:
    if note_type not in {"basic", "bidirectional"}:
        raise ValueError("Tipo de card inválido.")
    if theme not in {"automatic", "light", "dark"}:
        raise ValueError("Tema de card inválido.")
    font_size = max(18, min(int(font_size), 64))

    full_deck_name = deck_name.strip()
    if subdeck.strip():
        full_deck_name = f"{full_deck_name}::{subdeck.strip()}"

    model = _build_model(note_type, theme, font_size)
    deck = genanki.Deck(stable_anki_id("anki-generator:deck", full_deck_name), full_deck_name)
    tags = normalize_tags(raw_tags)

    for front, back in cards:
        note = genanki.Note(
            model=model,
            fields=[html.escape(front, quote=False), html.escape(back, quote=False)],
            tags=tags,
        )
        deck.add_note(note)

    buffer = io.BytesIO()
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".apkg", delete=False) as temp_file:
            temp_path = Path(temp_file.name)
        genanki.Package(deck).write_to_file(str(temp_path))
        buffer.write(temp_path.read_bytes())
        buffer.seek(0)
        return buffer
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
