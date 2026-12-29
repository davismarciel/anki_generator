from __future__ import annotations

import os

from anki_generator import create_app, debug_enabled
from anki_generator.domain.cards import parse_cards
from anki_generator.services.anki import build_apkg

app = create_app()

__all__ = ["app", "build_apkg", "parse_cards"]


if __name__ == "__main__":
    app.run(
        host=os.getenv("ANKI_GENERATOR_HOST", "127.0.0.1"),
        port=int(os.getenv("ANKI_GENERATOR_PORT", "5000")),
        debug=debug_enabled(),
    )
