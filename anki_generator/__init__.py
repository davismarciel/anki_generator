from __future__ import annotations

import os

from flask import Flask


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        JSON_AS_ASCII=False,
    )

    if test_config:
        app.config.update(test_config)

    from anki_generator.web.routes import web

    app.register_blueprint(web)
    return app


def debug_enabled() -> bool:
    return os.getenv("ANKI_GENERATOR_DEBUG", "").lower() in {"1", "true", "yes"}
