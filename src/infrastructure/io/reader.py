import csv
from pathlib import Path


def read_table(path: str) -> tuple[list[str], list[dict]]:
    ext = Path(path).suffix.lower()
    if ext == ".xlsx":
        return _read_xlsx(path)
    return _read_csv(path)


def _read_csv(path: str) -> tuple[list[str], list[dict]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)
    return fieldnames, rows


def _read_xlsx(path: str) -> tuple[list[str], list[dict]]:
    try:
        import openpyxl
    except ImportError:
        raise RuntimeError("openpyxl não está instalado. Execute: pip install openpyxl")

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    all_rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if not all_rows:
        return [], []

    fieldnames = [str(h) if h is not None else "" for h in all_rows[0]]
    rows = [
        {k: (str(v) if v is not None else "") for k, v in zip(fieldnames, row)}
        for row in all_rows[1:]
    ]
    return fieldnames, rows
