import sys
import time

from pydantic import ValidationError

from src.domain.entities import Address, GeocodedAddress, GEOCODE_COLUMNS
from src.infrastructure.geocoding.mapbox import geocode
from src.infrastructure.io.reader import read_table
from src.infrastructure.io.writer import write_table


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


def run(
    input_path: str,
    output_path: str,
    address_column: str | None = None,
    country: str = None,
    proximity: str = "ip",
    delay: float = 0.11,
    skip_empty: bool = False,
) -> None:
    fieldnames, rows = read_table(input_path)

    if not rows:
        sys.exit("Erro: arquivo de entrada está vazio.")

    address_column = _resolve_column(fieldnames, address_column)

    invalid = []
    for i, row in enumerate(rows, 1):
        try:
            Address(value=row.get(address_column, ""))
        except ValidationError as e:
            invalid.append((i, row, e.errors()[0]['msg']))

    if invalid:
        if not skip_empty:
            lines = [f"  Linha {i}: {msg}" for i, _, msg in invalid]
            sys.exit("Validação falhou — corrija as linhas abaixo ou use --skip-empty:\n" + "\n".join(lines))
        print(f"Aviso: {len(invalid)} linha(s) com endereço vazio serão ignoradas.")
        invalid_indices = {i for i, _, _ in invalid}
        rows = [row for i, row in enumerate(rows, 1) if i not in invalid_indices]
        if not rows:
            sys.exit("Erro: todas as linhas estão vazias, nada a geocodificar.")

    total = len(rows)
    print(f"Geocodificando {total} linhas de '{input_path}' …\n")

    out_fields = fieldnames + GEOCODE_COLUMNS
    results = []
    errors = 0

    for i, row in enumerate(rows, 1):
        address = row.get(address_column, "")
        result: GeocodedAddress = geocode(address, country=country, proximity=proximity)

        if result.gc_error:
            errors += 1

        results.append({**row, **result.to_flat_dict()})

        status = "✗" if result.gc_error else "✓"
        bar_filled = int(30 * i / total)
        bar = "█" * bar_filled + "░" * (30 - bar_filled)
        print(f"\r[{bar}] {i}/{total}  {status} {address[:50]:<50}", end="", flush=True)

        if i < total:
            time.sleep(delay)

    print(f"\n\nConcluído. {total - errors}/{total} geocodificados, {errors} com erro.")

    write_table(output_path, out_fields, results)
    print(f"Resultado salvo em '{output_path}'.")
