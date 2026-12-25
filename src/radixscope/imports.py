"""Bounded text/CSV imports, preserving physical source line numbers."""
import csv
import io
from dataclasses import dataclass
from pathlib import Path

MAX_IMPORT_BYTES = 4 * 1024 * 1024
MAX_IMPORT_ROWS = 10000


@dataclass(frozen=True)
class ImportData:
    rows: list[list[str]]
    lines: list[int]

    def column(self, index: int, header: bool = False) -> tuple[str, list[int]]:
        rows = self.rows[1:] if header else self.rows
        lines = self.lines[1:] if header else self.lines
        if index < 0 or any(index >= len(row) for row in rows):
            raise ValueError("Selected column is missing from one or more records")
        if any("\n" in row[index] or "\r" in row[index] for row in rows):
            raise ValueError("Numeric input cells must contain a single line")
        content = "\n".join(row[index] for row in rows)
        if len(content) > 100000:
            raise ValueError("Selected input exceeds 100000 characters; import a smaller file")
        return content, lines


def read_import(path: Path, encoding: str = "utf-8-sig", delimiter: str = ",") -> ImportData:
    if path.stat().st_size > MAX_IMPORT_BYTES:
        raise ValueError("Import exceeds 4 MiB; choose a smaller file")
    text = path.read_bytes().decode(encoding)
    rows, lines = [], []
    if path.suffix.lower() == ".txt":
        for line, value in enumerate(text.splitlines(), 1):
            rows.append([value]); lines.append(line)
    elif path.suffix.lower() == ".csv":
        if delimiter not in (",", ";", "\t", "|"):
            raise ValueError("Unsupported CSV delimiter")
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
        previous = 0
        try:
            records = list(reader)
        except csv.Error as error:
            raise ValueError("Invalid CSV structure") from error
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
        for row in reader:
            if len(row) > 256:
                raise ValueError("Import exceeds 256 columns")
            rows.append(row); lines.append(previous + 1)
            previous = reader.line_num
            if len(rows) > MAX_IMPORT_ROWS:
                raise ValueError("Import exceeds 10000 records")
    else:
        raise ValueError("Choose a TXT or CSV file")
    if len(rows) > MAX_IMPORT_ROWS:
        raise ValueError("Import exceeds 10000 records")
    if not rows:
        raise ValueError("The file is empty")
    return ImportData(rows, lines)
