# projeto

Análise geoespacial de endereços em Florianópolis.

## Configuração

```bash
pip install table2map
cp .env.example .env
# adicione seu token do Mapbox no .env
```

## Uso

```bash
# Geocodificar um arquivo
python scripts/geocodificar.py data/raw/dataset.xlsx

# Abrir o mapa do arquivo mais recente
python scripts/mapear.py

# Ou de um arquivo específico
python scripts/mapear.py data/raw/dataset_geocodificado.csv
```

## Estrutura

```
data/
  raw/        ← arquivos de entrada (.csv ou .xlsx)
  output/     ← resultados geocodificados (gerados automaticamente)
scripts/
  geocodificar.py       ← geocodifica com configurações do projeto
  mapear.py             ← abre o mapa com bairros de Florianópolis
  download_boundaries.py ← baixa os limites dos bairros do OSM
bairros.geojson         ← limites dos bairros de Florianópolis
```

## Configurações do projeto

Edite os arquivos em `scripts/` para ajustar:
- `ADDRESS_COLUMN` — nome da coluna de endereços
- `COUNTRY` — código do país para geocodificação
- `TILES` — mapa base (`positron`, `dark`, `osm`, `satellite`)
