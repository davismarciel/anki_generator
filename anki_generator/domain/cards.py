from __future__ import annotations

import csv
import io
import re
from dataclasses import asdict, dataclass
from typing import Literal

DelimiterOption = Literal["auto", "comma", "semicolon", "tab"]
DuplicatePolicy = Literal["skip", "keep"]

DELIMITERS = {
    "comma": ",",
    "semicolon": ";",
    "tab": "\t",
}

DELIMITER_LABELS = {
    ",": "Vírgula",
    ";": "Ponto e vírgula",
    "\t": "Tabulação",
}


@dataclass(frozen=True)
class ParsedRow:
    line_number: int
    front: str
    back: str
    status: Literal["valid", "invalid", "duplicate", "header"]
    message: str = ""
    exportable: bool = False
    duplicate_of: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class ParseResult:
    rows: tuple[ParsedRow, ...]
    delimiter: str
    duplicate_policy: DuplicatePolicy

    @property
    def cards(self) -> list[tuple[str, str]]:
        return [(row.front, row.back) for row in self.rows if row.exportable]

    @property
    def valid_count(self) -> int:
        return len(self.cards)

    @property
    def invalid_count(self) -> int:
        return sum(row.status == "invalid" for row in self.rows)

    @property
    def duplicate_count(self) -> int:
        return sum(row.status == "duplicate" for row in self.rows)

    @property
    def header_count(self) -> int:
        return sum(row.status == "header" for row in self.rows)

    @property
    def can_export(self) -> bool:
        return self.valid_count > 0 and self.invalid_count == 0

    def to_dict(self) -> dict:
        return {
            "rows": [row.to_dict() for row in self.rows],
            "delimiter": self.delimiter,
            "delimiter_label": DELIMITER_LABELS.get(self.delimiter, self.delimiter),
            "duplicate_policy": self.duplicate_policy,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "duplicate_count": self.duplicate_count,
            "header_count": self.header_count,
            "can_export": self.can_export,
        }


def _detect_delimiter(raw: str) -> str:
    sample_lines = [line for line in raw.splitlines() if line.strip()][:20]
    sample = "\n".join(sample_lines)
    if not sample:
        return ","

    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        counts = {delimiter: sample.count(delimiter) for delimiter in ("\t", ";", ",")}
        detected, count = max(counts.items(), key=lambda item: item[1])
        return detected if count else ","


def _duplicate_key(front: str, back: str) -> tuple[str, str]:
    normalize = lambda value: re.sub(r"\s+", " ", value).strip().casefold()
    return normalize(front), normalize(back)


def parse_cards(
    raw: str,
    *,
    delimiter: DelimiterOption = "auto",
    has_header: bool = False,
    duplicate_policy: DuplicatePolicy = "skip",
) -> ParseResult:
    if delimiter not in {"auto", *DELIMITERS}:
        raise ValueError("Separador inválido.")
    if duplicate_policy not in {"skip", "keep"}:
        raise ValueError("Política de duplicatas inválida.")

    resolved_delimiter = _detect_delimiter(raw) if delimiter == "auto" else DELIMITERS[delimiter]
    reader = csv.reader(io.StringIO(raw), delimiter=resolved_delimiter, strict=True)
    rows: list[ParsedRow] = []
    seen: dict[tuple[str, str], int] = {}
    header_pending = has_header

    try:
        for values in reader:
            line_number = max(reader.line_num, 1)
            if not values or not any(value.strip() for value in values):
                continue

            values[0] = values[0].lstrip("\ufeff")
            cleaned = [value.strip() for value in values]

            if header_pending:
                rows.append(
                    ParsedRow(
                        line_number=line_number,
                        front=cleaned[0] if cleaned else "",
                        back=cleaned[1] if len(cleaned) > 1 else "",
                        status="header",
                        message="Cabeçalho ignorado na exportação.",
                    )
                )
                header_pending = False
                continue

            if len(cleaned) < 2:
                rows.append(
                    ParsedRow(
                        line_number=line_number,
                        front=cleaned[0] if cleaned else "",
                        back="",
                        status="invalid",
                        message=f"Separador não encontrado. Detectado: {DELIMITER_LABELS[resolved_delimiter]}.",
                    )
                )
                continue

            if len(cleaned) > 2:
                rows.append(
                    ParsedRow(
                        line_number=line_number,
                        front=cleaned[0],
                        back=cleaned[1],
                        status="invalid",
                        message="Há mais de duas colunas. Use aspas quando o texto contiver o separador.",
                    )
                )
                continue

            front, back = cleaned
            if not front or not back:
                missing = "frente" if not front else "verso"
                rows.append(
                    ParsedRow(
                        line_number=line_number,
                        front=front,
                        back=back,
                        status="invalid",
                        message=f"A {missing} está vazia.",
                    )
                )
                continue

            key = _duplicate_key(front, back)
            if key in seen:
                keep = duplicate_policy == "keep"
                rows.append(
                    ParsedRow(
                        line_number=line_number,
                        front=front,
                        back=back,
                        status="duplicate",
                        message=(
                            f"Duplicata da linha {seen[key]}; será mantida."
                            if keep
                            else f"Duplicata da linha {seen[key]}; será ignorada."
                        ),
                        exportable=keep,
                        duplicate_of=seen[key],
                    )
                )
                continue

            seen[key] = line_number
            rows.append(
                ParsedRow(
                    line_number=line_number,
                    front=front,
                    back=back,
                    status="valid",
                    exportable=True,
                )
            )
    except csv.Error as exc:
        rows.append(
            ParsedRow(
                line_number=max(reader.line_num, 1),
                front="",
                back="",
                status="invalid",
                message=f"CSV malformado: {exc}.",
            )
        )

    return ParseResult(tuple(rows), resolved_delimiter, duplicate_policy)
