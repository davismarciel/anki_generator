from __future__ import annotations

from urllib.parse import quote

from flask import Blueprint, jsonify, render_template, request, send_file
from werkzeug.exceptions import RequestEntityTooLarge

from anki_generator.domain.cards import parse_cards
from anki_generator.services.anki import build_apkg, safe_download_name

web = Blueprint("web", __name__)

DEFAULT_FORM = {
    "deck_name": "Idioma — Estudos",
    "cards": "",
    "delimiter": "auto",
    "has_header": False,
    "duplicate_policy": "skip",
    "note_type": "basic",
    "tags": "",
    "subdeck": "",
    "theme": "automatic",
    "font_size": "34",
}


def _truthy(value: object) -> bool:
    return str(value).lower() in {"1", "true", "yes", "on"}


def _request_values() -> dict:
    payload = request.get_json(silent=True) if request.is_json else request.form
    payload = payload or {}
    values = DEFAULT_FORM | {
        "deck_name": str(payload.get("deck_name", DEFAULT_FORM["deck_name"])).strip(),
        "cards": str(payload.get("cards", "")),
        "delimiter": str(payload.get("delimiter", "auto")),
        "has_header": _truthy(payload.get("has_header", False)),
        "duplicate_policy": str(payload.get("duplicate_policy", "skip")),
        "note_type": str(payload.get("note_type", "basic")),
        "tags": str(payload.get("tags", "")).strip(),
        "subdeck": str(payload.get("subdeck", "")).strip(),
        "theme": str(payload.get("theme", "automatic")),
        "font_size": str(payload.get("font_size", "34")),
    }
    return values


def _validated_options(values: dict) -> tuple[int | None, str | None]:
    if not values["deck_name"]:
        return None, "Dê um nome ao deck antes de exportar."
    if len(values["deck_name"]) > 120 or len(values["subdeck"]) > 120:
        return None, "O nome do deck ou subdeck ultrapassa 120 caracteres."
    if len(values["tags"]) > 500:
        return None, "As tags ultrapassam o limite de 500 caracteres."
    if values["note_type"] not in {"basic", "bidirectional"}:
        return None, "Tipo de card inválido."
    if values["theme"] not in {"automatic", "light", "dark"}:
        return None, "Tema inválido."
    try:
        font_size = int(values["font_size"])
    except ValueError:
        return None, "O tamanho da fonte precisa ser um número."
    if not 18 <= font_size <= 64:
        return None, "Use um tamanho de fonte entre 18 e 64 px."
    return font_size, None


def _is_fetch_request() -> bool:
    return request.headers.get("X-Requested-With") == "fetch"


@web.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


@web.app_errorhandler(RequestEntityTooLarge)
def request_too_large(_error):
    message = "O arquivo ou texto ultrapassa o limite de 5 MB."
    if request.path.startswith("/api/") or _is_fetch_request():
        return jsonify(error=message), 413
    return render_template("index.html", form=DEFAULT_FORM, preview=None, error=message), 413


@web.get("/")
def index():
    return render_template("index.html", form=DEFAULT_FORM, preview=None, error=None)


@web.get("/favicon.ico")
def favicon():
    return "", 204


@web.post("/api/preview")
def preview():
    values = _request_values()
    try:
        result = parse_cards(
            values["cards"],
            delimiter=values["delimiter"],
            has_header=values["has_header"],
            duplicate_policy=values["duplicate_policy"],
        )
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(result.to_dict())


@web.post("/generate")
def generate():
    values = _request_values()
    font_size, option_error = _validated_options(values)
    try:
        result = parse_cards(
            values["cards"],
            delimiter=values["delimiter"],
            has_header=values["has_header"],
            duplicate_policy=values["duplicate_policy"],
        )
    except ValueError as exc:
        option_error = str(exc)
        result = None

    if option_error or result is None or not result.can_export:
        if option_error:
            message = option_error
        elif result and result.invalid_count:
            message = f"Corrija {result.invalid_count} linha(s) antes de exportar."
        else:
            message = "Adicione pelo menos um card válido antes de exportar."

        preview_data = result.to_dict() if result else None
        if _is_fetch_request():
            return jsonify(error=message, preview=preview_data), 422
        return (
            render_template(
                "index.html",
                form=values,
                preview=preview_data,
                error=message,
            ),
            422,
        )

    buffer = build_apkg(
        values["deck_name"],
        result.cards,
        subdeck=values["subdeck"],
        raw_tags=values["tags"],
        note_type=values["note_type"],
        theme=values["theme"],
        font_size=font_size or 34,
    )
    filename = safe_download_name(values["deck_name"])
    response = send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/octet-stream",
    )
    response.headers["X-Deck-Filename"] = quote(filename)
    response.headers["X-Deck-Card-Count"] = str(result.valid_count)
    response.headers["X-Deck-Duplicate-Count"] = str(result.duplicate_count)
    return response
