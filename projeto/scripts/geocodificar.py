"""
Geocodifica um arquivo de endereços com as configurações do projeto.

Uso:
    python scripts/geocodificar.py data/raw/arquivo.xlsx
    python scripts/geocodificar.py data/secret/arquivo.xlsx
    python scripts/geocodificar.py arquivo.xlsx   ← busca em raw/ e secret/ automaticamente
"""

import sys
import subprocess
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

ADDRESS_COLUMN = "Endereço"
COUNTRY = "br"

# Proximity bias: Florianópolis city centre. Mapbox ranks results closer to
# this point higher, which dramatically reduces wrong-city matches.
PROXIMITY_LAT = "-27.595"
PROXIMITY_LON = "-48.548"


def main():
    if len(sys.argv) < 2:
        print("Uso: python scripts/geocodificar.py <arquivo>")
        print("Exemplo: python scripts/geocodificar.py data/raw/dataset.xlsx")
        sys.exit(1)

    input_file = Path(sys.argv[1])

    # If the path doesn't exist as-is, search raw/ and secret/ automatically
    if not input_file.exists():
        for folder in ["data/raw", "data/secret"]:
            candidate = PROJECT_ROOT / folder / input_file
            if candidate.exists():
                input_file = candidate
                break
        else:
            print(f"Erro: '{input_file}' não encontrado em data/raw/ nem em data/secret/.")
            sys.exit(1)

    subprocess.run([
        "table2map", "batch",
        str(input_file),
        "--column", ADDRESS_COLUMN,
        "--country", COUNTRY,
        "--lat", PROXIMITY_LAT,
        "--lon", PROXIMITY_LON,
        "--skip-empty",
        "--output", str(PROJECT_ROOT / "data" / "output" / f"{input_file.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"),
    ], check=True)


if __name__ == "__main__":
    main()
