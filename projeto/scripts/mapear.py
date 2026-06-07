"""
Abre o mapa mais recente ou um arquivo específico com as configurações do projeto.

Uso:
    python scripts/mapear.py                          # abre o mais recente de data/output/
    python scripts/mapear.py data/output/arquivo.csv  # abre um arquivo específico
"""

import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT.parent))

# ── Configurações do projeto ──────────────────────────────────────────────────

ADDRESS_COLUMN = "Endereço"
TILES = "voyager"
HUE   = "teal"
BOUNDARIES   = "auto"
BBOX_PADDING = 0.05   # graus de margem (~5 km)

# Coluna que representa o desfecho de participação
OUTCOME_COLUMN = "De quantos encontros o homem participou do Projeto Ágora?"

# Hierarquia de engajamento: 1.0 = máximo, 0.0 = não participou
# "Foi encaminhado" e "Não informado" têm o mesmo peso na métrica,
# mas recebem cores distintas para identificação visual.
OUTCOME_SCORES = {
    "8 ou Mais":                           1.0,
    "Menos de 8":                          0.5,
    "Foi encaminhado, mas não participou": 0.0,
    "Não informado":                       0.0,
}

# Ordem dos valores na legenda (melhor → pior)
OUTCOME_ORDER = [
    "8 ou Mais",
    "Menos de 8",
    "Foi encaminhado, mas não participou",
    "Não informado",
]

# Cores explícitas dos marcadores — teal = engajado, laranja = encaminhado, cinza = desconhecido
OUTCOME_COLORS = {
    "8 ou Mais":                           "#1a7a5e",
    "Menos de 8":                          "#5bbfaa",
    "Foi encaminhado, mas não participou": "#e07a3a",
    "Não informado":                       "#aaaaaa",
}

# Peso bayesiano: com k=3, um bairro precisa de ~3 participantes
# para o score local começar a pesar mais que a média global.
BAYESIAN_K = 3

# ─────────────────────────────────────────────────────────────────────────────

OUTPUT_DIR = PROJECT_ROOT / "data" / "output"


def latest_output() -> Path:
    outputs = sorted(OUTPUT_DIR.glob("*.csv"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not outputs:
        print("Nenhum arquivo geocodificado encontrado em data/output/.")
        print("Execute primeiro: python scripts/geocodificar.py <arquivo>")
        sys.exit(1)
    return outputs[0]


def main():
    input_file = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_output()

    if not input_file.exists():
        print(f"Erro: arquivo '{input_file}' não encontrado.")
        sys.exit(1)

    timestamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_html = OUTPUT_DIR / f"{input_file.stem}_{timestamp}.html"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Abrindo mapa de: {input_file}")

    from table2map.use_cases.render_map import run

    run(
        input_path=str(input_file),
        output_path=str(output_html),
        address_col=ADDRESS_COLUMN,
        boundaries=BOUNDARIES,
        bbox_padding=BBOX_PADDING,
        tiles=TILES,
        hue=HUE,
        value_order={OUTCOME_COLUMN: OUTCOME_ORDER},
        value_colors={OUTCOME_COLUMN: OUTCOME_COLORS},
        choropleth_col=OUTCOME_COLUMN,
        choropleth_scores=OUTCOME_SCORES,
        choropleth_k=BAYESIAN_K,
    )


if __name__ == "__main__":
    main()
