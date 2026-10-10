"""Bounded in-memory CSV validation; no paths, URLs, spreadsheet execution or PII logs."""

import csv
import io

from pydantic import ValidationError

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.directory.models import PersonCreate

HEADER = ["external_subject", "kind", "display_name", "reference"]


def parse_people_csv(data: str) -> list[PersonCreate]:
    try:
        if len(data.encode("utf-8")) > 48000:
            raise ValueError("CSV byte limit exceeded")
        reader = csv.reader(io.StringIO(data, newline=""), strict=True)
        if next(reader, None) != HEADER:
            raise ValueError("Unexpected CSV header")
        people: list[PersonCreate] = []
        subjects: set[str] = set()
        references: set[str] = set()
        for row in reader:
            if len(row) != 4 or len(people) >= 50:
                raise ValueError("Invalid CSV row count or shape")
            if any(cell.lstrip().startswith(("=", "+", "-", "@")) for cell in row):
                raise ValueError("CSV formula prefixes are not allowed")
            person = PersonCreate.model_validate(dict(zip(HEADER, row, strict=True)))
            if person.external_subject in subjects or person.reference in references:
                raise ValueError("Duplicate CSV row")
            subjects.add(person.external_subject)
            references.add(person.reference)
            people.append(person)
        if not people:
            raise ValueError("Empty CSV import")
        return people
    except (csv.Error, UnicodeError, ValueError, ValidationError):
        # Never expose CSV cells or validation input to the response/logs.
        raise ApiError(
            "CSV_INVALID", "CSV does not match the bounded import contract", 422
        ) from None
