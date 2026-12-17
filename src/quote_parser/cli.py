"""Command line entry point.

    python -m quote_parser demo
    python -m quote_parser parse --quotes examples/quotes --assumptions examples/assumptions.json
    python -m quote_parser inspect --file examples/quotes/supplier_d_riyadh.pdf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from quote_parser import __version__, compare, output
from quote_parser.config import load_assumptions, load_catalog
from quote_parser.extract import ExtractError, extract_file
from quote_parser.readers import SUPPORTED_SUFFIXES, ReadError, read_grid

EXAMPLES = Path(__file__).resolve().parent.parent.parent / "examples"


def collect_quote_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    if not target.is_dir():
        raise FileNotFoundError(f"{target} is not a file or a directory")
    files = sorted(
        path for path in target.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES and not path.name.startswith(".")
    )
    if not files:
        raise FileNotFoundError(f"no xlsx, csv or pdf files in {target}")
    return files


def run(quotes_target: Path, assumptions_path: Path | None, catalog_path: Path | None, out_dir: Path, log=print) -> dict:
    assumptions = load_assumptions(assumptions_path)
    catalog = load_catalog(catalog_path)
    quotes = []
    for path in collect_quote_files(quotes_target):
        log(f"reading {path.name}")
        try:
            quote = extract_file(path, assumptions_currency=assumptions.base_currency)
        except (ReadError, ExtractError) as error:
            log(f"  skipped: {error}")
            continue
        log(f"  {quote.supplier}: {len(quote.items)} items, {quote.currency}, {quote.incoterm or 'incoterm not stated'}")
        quotes.append(quote)

    if not quotes:
        raise ExtractError("no quote could be read. Run 'inspect' on one file to see what the reader got.")

    groups = compare.build_groups(quotes, assumptions, catalog)
    summary = compare.Summary(groups=groups)

    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "csv": output.write_csv(out_dir / "comparison.csv", groups, assumptions),
        "xlsx": output.write_xlsx(out_dir / "comparison.xlsx", groups, assumptions, quotes),
        "html": output.write_html(out_dir / "comparison.html", groups, assumptions),
        "report": output.write_report(out_dir / "report.md", groups, quotes, assumptions),
    }

    best_total = summary.best_total(assumptions.order_kg)
    worst_total = summary.worst_total(assumptions.order_kg)
    log("")
    log(f"{len(quotes)} quotes, {len(groups)} products, {sum(len(group.offers) for group in groups)} offers")
    log(
        f"best basket {best_total:,.0f} {assumptions.base_currency} vs worst {worst_total:,.0f} "
        f"-> {worst_total - best_total:,.0f} {assumptions.base_currency} on this order"
    )
    for group in groups:
        if group.best:
            log(f"  {group.name:<32} {group.best.quote.supplier:<28} {group.best.landed_per_kg:>10,.2f} {assumptions.base_currency}/kg")
    log("")
    for label, path in files.items():
        log(f"wrote {path}")
    return {"quotes": quotes, "groups": groups, "summary": summary, "files": files}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quote-parser",
        description="Read Arabic and English supplier quotes and compare landed cost per unit.",
    )
    parser.add_argument("--version", action="version", version=f"supplier-quote-parser {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    demo_parser = subparsers.add_parser("demo", help="parse the bundled sample quotes (no keys, no setup)")
    demo_parser.add_argument("--out", default="out", help="output directory (default: out)")

    parse_parser = subparsers.add_parser("parse", help="parse your own quotes")
    parse_parser.add_argument("--quotes", required=True, help="a file or a directory of xlsx/csv/pdf quotes")
    parse_parser.add_argument("--assumptions", help="JSON file with FX rates, freight and duty")
    parse_parser.add_argument("--catalog", help="JSON file mapping product names across languages")
    parse_parser.add_argument("--out", default="out", help="output directory (default: out)")

    inspect_parser = subparsers.add_parser("inspect", help="show the grid a reader extracted from one file")
    inspect_parser.add_argument("--file", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "inspect":
            grid = read_grid(Path(args.file))
            print(f"{grid.source.name}: {grid.kind}, {len(grid.rows)} rows")
            for note in grid.notes:
                print(f"  note: {note}")
            for index, row in enumerate(grid.rows[:25]):
                print(f"{index:>3} | " + " | ".join(row))
            return 0

        if args.command == "demo":
            out = Path(args.out)
            run(
                quotes_target=EXAMPLES / "quotes",
                assumptions_path=EXAMPLES / "assumptions.json",
                catalog_path=EXAMPLES / "products.json",
                out_dir=out,
            )
            print()
            print(f"open {out / 'report.md'} or {out / 'comparison.xlsx'}")
            return 0

        if args.command == "parse":
            run(
                quotes_target=Path(args.quotes),
                assumptions_path=Path(args.assumptions) if args.assumptions else None,
                catalog_path=Path(args.catalog) if args.catalog else None,
                out_dir=Path(args.out),
            )
            return 0
    except (ReadError, ExtractError, FileNotFoundError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
