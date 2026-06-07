import csv
from pathlib import Path


def write_table(path: str, fieldnames: list[str], rows: list[dict]) -> None:
    ext = Path(path).suffix.lower()
    if ext == ".xlsx":
        _write_xlsx(path, fieldnames, rows)
    else:
        _write_csv(path, fieldnames, rows)


def _write_csv(path: str, fieldnames: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_xlsx(path: str, fieldnames: list[str], rows: list[dict]) -> None:
    try:
        import openpyxl
    except ImportError:
        raise RuntimeError("openpyxl não está instalado. Execute: pip install openpyxl")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(fieldnames)
    for row in rows:
        ws.append([row.get(f, "") for f in fieldnames])
    wb.save(path)
