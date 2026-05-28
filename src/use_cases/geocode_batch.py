import os
import sys
import time
import threading
from queue import Queue
from concurrent.futures import ThreadPoolExecutor

_FALLBACK_WORKERS = 5


def _resolve_workers(workers: int | None) -> int:
    if workers is not None:
        return workers
    cpu = os.cpu_count()
    return min((cpu or _FALLBACK_WORKERS) * 2, 10)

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
    workers: int | None = None,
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
    resolved_workers = _resolve_workers(workers)
    print(f"Geocodificando {total} linhas com {resolved_workers} workers de '{input_path}' …\n")

    out_fields = fieldnames + GEOCODE_COLUMNS

    # Submission runs in a background thread (rate-limited by delay).
    # Each future posts to completed_queue when done, so the main thread
    # can update the progress bar as results arrive instead of waiting for
    # all submissions to finish first.
    completed_queue: Queue = Queue()

    def _submit_all(executor):
        for i, row in enumerate(rows):
            address = row.get(address_column, "")

            def _on_done(fut, idx=i, r=row, addr=address):
                try:
                    result = fut.result()
                except Exception as exc:
                    result = GeocodedAddress(gc_error=str(exc))
                completed_queue.put((idx, r, addr, result))

            fut = executor.submit(geocode, address, country=country, proximity=proximity)
            fut.add_done_callback(_on_done)
            if i < total - 1:
                time.sleep(delay)

    executor = ThreadPoolExecutor(max_workers=resolved_workers)
    try:
        submit_thread = threading.Thread(target=_submit_all, args=(executor,), daemon=True)
        submit_thread.start()

        results_map: dict[int, dict] = {}
        errors = 0
        completed = 0

        while completed < total:
            idx, row, address, result = completed_queue.get()

            if result.gc_error:
                errors += 1

            results_map[idx] = {**row, **result.to_flat_dict()}
            completed += 1

            status = "✗" if result.gc_error else "✓"
            bar_filled = int(30 * completed / total)
            bar = "█" * bar_filled + "░" * (30 - bar_filled)
            print(f"\r[{bar}] {completed}/{total}  {status} {address[:50]:<50}", end="", flush=True)

        submit_thread.join()
    finally:
        executor.shutdown(wait=True)

    results = [results_map[i] for i in range(total)]

    print(f"\n\nConcluído. {total - errors}/{total} geocodificados, {errors} com erro.")

    write_table(output_path, out_fields, results)
    print(f"Resultado salvo em '{output_path}'.")
