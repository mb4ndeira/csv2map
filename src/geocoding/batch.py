import csv
import sys
import time

from pydantic import BaseModel, ValidationError

from src.geocoding.api import geocode_one, GEOCODE_COLUMNS


class AddressRow(BaseModel):
    model_config = {"extra": "allow"}

    address: str

    @classmethod
    def from_row(cls, row: dict, column: str) -> "AddressRow":
        value = row.get(column, "").strip()
        if not value:
            raise ValueError("endereço não pode estar em branco")
        return cls(address=value)


def _resolve_column(fieldnames: list[str], column: str | None) -> str:
    if column:
        if column not in fieldnames:
            sys.exit(
                f"Erro: coluna '{column}' não encontrada.\n"
                f"Colunas disponíveis: {', '.join(fieldnames)}"
            )
        return column

    first = fieldnames[0]
    print(f"Coluna não especificada — usando a primeira coluna: '{first}'")
    return first


def batch_geocode(
    input_path: str,
    output_path: str,
    address_column: str | None = None,
    country: str = None,
    proximity: str = "ip",
    delay: float = 0.11,
):
    with open(input_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = list(reader)

    address_column = _resolve_column(fieldnames, address_column)

    # Validate all rows before hitting the API
    invalid = []
    for i, row in enumerate(rows, 1):
        value = row.get(address_column, "").strip()
        if not value:
            invalid.append(f"  Linha {i}: endereço não pode estar em branco")

    if invalid:
        sys.exit("Validação falhou — corrija as linhas abaixo antes de geocodificar:\n" + "\n".join(invalid))

    total = len(rows)
    print(f"Geocodificando {total} linhas de '{input_path}' …\n")

    out_fields = fieldnames + GEOCODE_COLUMNS
    results = []
    errors = 0

    for i, row in enumerate(rows, 1):
        address = row.get(address_column, "")
        geo = geocode_one(address, country=country, proximity=proximity)

        if geo["gc_error"]:
            errors += 1

        results.append({**row, **geo})

        status = "✗" if geo["gc_error"] else "✓"
        bar_filled = int(30 * i / total)
        bar = "█" * bar_filled + "░" * (30 - bar_filled)
        print(f"\r[{bar}] {i}/{total}  {status} {address[:50]:<50}", end="", flush=True)

        if i < total:
            time.sleep(delay)

    print(f"\n\nConcluído. {total - errors}/{total} geocodificados, {errors} com erro.")

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(results)

    print(f"Resultado salvo em '{output_path}'.")
