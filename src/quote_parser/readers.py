"""Turn a quote file into a grid of cells.

Three input shapes matter in practice:

* ``.xlsx`` - what most suppliers email. Exact cells, so this is the easy path.
* ``.csv`` / ``.tsv`` - exports from accounting systems.
* ``.pdf`` - the hard one. There is no table structure in a PDF, only glyphs
  with coordinates, so the reader rebuilds rows and columns from word boxes and
  then fixes Arabic that the writer stored in visual order.
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from quote_parser.normalize import clean, has_arabic, looks_reversed, reverse_arabic_runs

SUPPORTED_SUFFIXES = {".xlsx", ".xlsm", ".csv", ".tsv", ".txt", ".pdf"}


class ReadError(RuntimeError):
    """Raised when a file cannot be read at all."""


@dataclass
class Grid:
    rows: list[list[str]]
    kind: str
    source: Path
    notes: list[str] = field(default_factory=list)

    def text(self) -> str:
        return "\n".join(" | ".join(cell for cell in row if cell) for row in self.rows)


def _repair_direction(rows: list[list[str]]) -> tuple[list[list[str]], bool]:
    """Flip Arabic that the writer stored back to front. Decided once per file."""
    flat = [cell for row in rows for cell in row]
    if not looks_reversed(flat):
        return rows, False
    return [[reverse_arabic_runs(cell) for cell in row] for row in rows], True


def read_grid(path: Path) -> Grid:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ReadError(f"{path.name}: unsupported file type {suffix!r}. Use xlsx, csv or pdf.")
    if not path.is_file():
        raise ReadError(f"{path}: file not found")

    if suffix in (".xlsx", ".xlsm"):
        rows, notes = _read_xlsx(path)
        kind = "xlsx"
    elif suffix == ".pdf":
        rows, notes = _read_pdf(path)
        kind = "pdf"
    else:
        rows, notes = _read_csv(path)
        kind = "csv"

    rows = [[clean(cell) for cell in row] for row in rows]
    rows = [row for row in rows if any(cell for cell in row)]
    if not rows:
        raise ReadError(f"{path.name}: no readable text found. If it is a scanned PDF, it needs OCR first.")
    rows, repaired = _repair_direction(rows)
    if repaired:
        notes.append("Arabic text was stored in visual order and has been reversed back")
    return Grid(rows=rows, kind=kind, source=path, notes=notes)


# --- Excel -------------------------------------------------------------------

def _read_xlsx(path: Path) -> tuple[list[list[str]], list[str]]:
    try:
        from openpyxl import load_workbook
    except ImportError as error:  # pragma: no cover - dependency is declared
        raise ReadError("reading .xlsx needs openpyxl: pip install openpyxl") from error

    notes: list[str] = []
    workbook = load_workbook(filename=str(path), data_only=True, read_only=True)
    best: list[list[str]] = []
    best_name = ""
    for sheet in workbook.worksheets:
        rows: list[list[str]] = []
        for row in sheet.iter_rows(values_only=True):
            cells = ["" if value is None else str(value) for value in row]
            rows.append(cells)
        if _grid_score(rows) > _grid_score(best):
            best = rows
            best_name = sheet.title
    workbook.close()
    if best_name and len(workbook.worksheets) > 1:
        notes.append(f"used sheet {best_name!r}")
    return best, notes


def _grid_score(rows: list[list[str]]) -> int:
    return sum(1 for row in rows for cell in row if cell.strip())


# --- CSV ---------------------------------------------------------------------

def _read_csv(path: Path) -> tuple[list[list[str]], list[str]]:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "cp1256", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - latin-1 always decodes
        raise ReadError(f"{path.name}: could not decode the file")

    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    rows = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    return rows, []


# --- PDF ---------------------------------------------------------------------

def _read_pdf(path: Path) -> tuple[list[list[str]], list[str]]:
    notes: list[str] = []
    rows: list[list[str]] = []
    try:
        rows = _pdf_rows_from_plumber(path)
        notes.append("read with pdfplumber (word geometry)")
    except ImportError:
        rows = []
    except Exception as error:  # pragma: no cover - depends on the file
        notes.append(f"pdfplumber could not read this file: {error}")
        rows = []

    if not rows:
        rows = _pdf_rows_from_pdftotext(path)
        if rows:
            notes.append("read with pdftotext -layout")
    if not rows:
        raise ReadError(
            f"{path.name}: no text layer found. A scanned PDF needs OCR before it can be parsed."
        )
    return rows, notes


@dataclass
class _Word:
    text: str
    x0: float
    x1: float
    top: float
    order: int = 0

    @property
    def centre(self) -> float:
        return (self.x0 + self.x1) / 2


def _pdf_lines(path: Path) -> list[list[_Word]]:
    import pdfplumber

    lines: list[list[_Word]] = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            words = page.extract_words(x_tolerance=1.6, y_tolerance=3, keep_blank_chars=False)
            buckets: list[list[_Word]] = []
            for index, word in enumerate(words):
                item = _Word(
                    text=word["text"],
                    x0=float(word["x0"]),
                    x1=float(word["x1"]),
                    top=float(word["top"]),
                    order=index,
                )
                for bucket in buckets:
                    if abs(bucket[0].top - item.top) <= 3.0:
                        bucket.append(item)
                        break
                else:
                    buckets.append([item])
            # Keep the content-stream order inside each line: a PDF that stores
            # text in logical order must not be re-sorted by x, and one that
            # stores it visually is repaired as a whole line later.
            lines.extend(buckets)
    return lines


def _split_header_cells(words: list[_Word], gap_threshold: float = 5.0) -> list[list[_Word]]:
    cells: list[list[_Word]] = []
    for word in sorted(words, key=lambda w: w.x0):
        if cells and word.x0 - cells[-1][-1].x1 <= gap_threshold:
            cells[-1].append(word)
        else:
            cells.append([word])
    return cells


def _join_cell(words: list[_Word]) -> str:
    if not words:
        return ""
    ordered = sorted(words, key=lambda w: w.order)
    text = clean(" ".join(word.text for word in ordered))
    # A cell that caught half of a bracketed unit ("(ر.س") is noise, not data.
    while text and text[0] in "('\"" and text.count("(") > text.count(")"):
        text = text[1:].strip()
    while text and text[-1] in ")'\"" and text.count(")") > text.count("("):
        text = text[:-1].strip()
    return text


def _pdf_rows_from_plumber(path: Path) -> list[list[str]]:
    from quote_parser.mapping import header_score  # local import avoids a cycle

    lines = _pdf_lines(path)
    if not lines:
        return []

    # Some writers store Arabic in visual order (reversed, glyph by glyph).
    # Decide that once for the whole document, then score header lines on the
    # repaired text.
    whole = " ".join(word.text for word in (word for line in lines for word in line))
    reversed_mode = looks_reversed([whole])

    def repaired(text: str) -> str:
        return reverse_arabic_runs(text) if reversed_mode else text

    header_index = -1
    best = 0
    for index, line in enumerate(lines):
        score = header_score(repaired(" ".join(word.text for word in line)))
        if score > best:
            best = score
            header_index = index
    if header_index < 0 or best < 2:
        # No recognisable header: fall back to plain lines, one cell each.
        return [[_join_cell(line)] for line in lines]

    header_cells = _split_header_cells(lines[header_index])
    # Column bands: the boundary between two columns sits halfway between the
    # right edge of one header cell and the left edge of the next. Assigning by
    # band keeps a word that drifts towards a neighbour in the right column,
    # which nearest-centre gets wrong for right-aligned Arabic cells.
    lefts = [min(word.x0 for word in cell) for cell in header_cells]
    rights = [max(word.x1 for word in cell) for cell in header_cells]
    boundaries = [(rights[i] + lefts[i + 1]) / 2 for i in range(len(header_cells) - 1)]

    def column_of(word: _Word) -> int:
        for index, boundary in enumerate(boundaries):
            if word.centre < boundary:
                return index
        return len(header_cells) - 1

    # Keep the lines above the header: that is where the supplier name, the
    # currency and the incoterm live.
    rows = [[_join_cell(line)] for line in lines[:header_index]]
    rows.append([_join_cell(cell) for cell in header_cells])
    for line in lines[header_index + 1:]:
        buckets: list[list[_Word]] = [[] for _ in header_cells]
        for word in line:
            buckets[column_of(word)].append(word)
        rows.append([_join_cell(bucket) for bucket in buckets])
    return rows


def _pdf_rows_from_pdftotext(path: Path) -> list[list[str]]:
    binary = shutil.which("pdftotext")
    if not binary:
        return []
    result = subprocess.run([binary, "-layout", str(path), "-"], capture_output=True, text=True)
    if result.returncode != 0:
        return []
    rows: list[list[str]] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        cells = [clean(cell) for cell in re.split(r"\s{2,}", line.strip())]
        rows.append([cell for cell in cells if cell])
    return rows


def describe(path: Path) -> str:
    """A short line for the CLI's inspect command."""
    grid = read_grid(path)
    width = max((len(row) for row in grid.rows), default=0)
    return f"{path.name}: {grid.kind}, {len(grid.rows)} rows x {width} columns" + (
        f" ({'; '.join(grid.notes)})" if grid.notes else ""
    )
