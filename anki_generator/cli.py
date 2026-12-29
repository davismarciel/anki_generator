from __future__ import annotations

import argparse
import sys
from pathlib import Path

from anki_generator.domain.cards import parse_cards
from anki_generator.services.anki import build_apkg


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-generator",
        description="Valida um CSV/TSV e gera um deck .apkg.",
    )
    parser.add_argument("input", nargs="?", default="cards.csv", type=Path)
    parser.add_argument("--output", "-o", default=Path("deck.apkg"), type=Path)
    parser.add_argument("--deck-name", default="Idioma — Estudos")
    parser.add_argument("--subdeck", default="")
    parser.add_argument("--tags", default="")
    parser.add_argument(
        "--delimiter",
        choices=("auto", "comma", "semicolon", "tab"),
        default="auto",
    )
    parser.add_argument(
        "--duplicates",
        choices=("skip", "keep"),
        default="skip",
    )
    parser.add_argument(
        "--note-type",
        choices=("basic", "bidirectional"),
        default="basic",
    )
    parser.add_argument(
        "--theme",
        choices=("automatic", "light", "dark"),
        default="automatic",
    )
    parser.add_argument("--font-size", type=int, default=34)
    header_group = parser.add_mutually_exclusive_group()
    header_group.add_argument("--header", dest="has_header", action="store_true")
    header_group.add_argument("--no-header", dest="has_header", action="store_false")
    parser.set_defaults(has_header=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw = args.input.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"Não foi possível ler {args.input}: {exc}", file=sys.stderr)
        return 2

    result = parse_cards(
        raw,
        delimiter=args.delimiter,
        has_header=args.has_header,
        duplicate_policy=args.duplicates,
    )
    if result.invalid_count:
        print("Corrija as linhas abaixo antes de exportar:", file=sys.stderr)
        for row in result.rows:
            if row.status == "invalid":
                print(f"  linha {row.line_number}: {row.message}", file=sys.stderr)
        return 2
    if not result.cards:
        print("Nenhum card válido encontrado.", file=sys.stderr)
        return 2

    try:
        buffer = build_apkg(
            args.deck_name,
            result.cards,
            subdeck=args.subdeck,
            raw_tags=args.tags,
            note_type=args.note_type,
            theme=args.theme,
            font_size=args.font_size,
        )
        args.output.write_bytes(buffer.getvalue())
    except (OSError, ValueError) as exc:
        print(f"Não foi possível gerar o deck: {exc}", file=sys.stderr)
        return 2

    duplicate_note = (
        f"; {result.duplicate_count} duplicata(s) revisada(s)"
        if result.duplicate_count
        else ""
    )
    print(f"Deck criado: {args.output} ({result.valid_count} cards{duplicate_note})")
    return 0
