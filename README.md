# csv2map

Geocodifique um CSV de endereços em coordenadas e CEP, e visualize-os em um mapa interativo.

**Pipeline:** CSV ou XLSX de endereços → `csv2map batch` → CSV/XLSX enriquecido → `csv2map map` → mapa HTML

---

## Configuração

```bash
# Instalar o pacote e suas dependências
pip install -e .

# Adicionar o token do Mapbox ao .env (obtenha em account.mapbox.com/tokens)
cp .env.example .env
# edite o .env e cole seu token
```

---

## Uso

### 1. Prepare o arquivo de entrada

Basta uma única coluna com o texto do endereço. Aceita `.csv` ou `.xlsx`:

```
address
"Rua Lauro Linhares, 2123, Trindade, Florianópolis"
"Av. Beira-Mar Norte, 500, Florianópolis"
```

### 2. Geocodificar

```bash
csv2map batch input.csv --country br
csv2map batch input.xlsx --country br
```

O resultado é salvo em `output/` com o mesmo formato do arquivo de entrada. Para forçar outro formato use `--output result.xlsx`.

| Opção | Descrição |
|---|---|
| `--column` | Nome da coluna de endereços (padrão: primeira coluna) |
| `--country` | Restringir resultados a um país, ex: `br`, `fr`, `us` |
| `--lat` / `--lon` | Viesar resultados para uma coordenada específica |
| `--workers` | Requisições paralelas (padrão: inferido pelo número de CPUs, máximo 10) |
| `--delay` | Segundos entre envios (padrão: `0.11` ≈ 540 req/min) |
| `--skip-empty` | Ignorar linhas com endereço vazio em vez de interromper |
| `--output` | Caminho de saída (`.csv` ou `.xlsx`) |
| `--dry-run` | Validar entrada, coluna e token sem geocodificar nem escrever saída |

### 3. Visualizar

```bash
csv2map map output/input_YYYYMMDD_HHMMSS.csv
```

Abre um mapa HTML interativo no navegador. Também salvo em `output/`.

| Opção | Descrição |
|---|---|
| `--no-cluster` | Desativar agrupamento de marcadores |
| `--no-browser` | Salvar o HTML sem abrir no navegador |
| `--output` | Caminho de saída personalizado |

---

## Geocodificar um único endereço

```bash
csv2map geocode "Rua Felipe Schmidt, 1, Florianópolis" --country br
```

---

## Colunas de saída

O CSV geocodificado mantém todas as colunas originais e adiciona:

| Coluna | Descrição |
|---|---|
| `gc_full_address` | Endereço completo normalizado |
| `gc_street` | Logradouro |
| `gc_neighborhood` | Bairro |
| `gc_postcode` | CEP |
| `gc_city` | Município |
| `gc_state` | Estado |
| `gc_country` | País |
| `gc_latitude` / `gc_longitude` | Coordenadas |
| `gc_type` | Tipo do resultado (`address`, `street`, `poi`, …) |
| `gc_confidence` | Confiança do match do Mapbox |
| `gc_error` | Vazio se bem-sucedido; mensagem de erro caso contrário |

---

## Observações

- O plano gratuito do Mapbox permite **100.000 requisições/mês**. Acompanhe o uso em `account.mapbox.com`.
- Linhas que falham na geocodificação são mantidas no CSV de saída com `gc_error` preenchido — aparecem como marcadores vermelhos no mapa.
- Para arquivos grandes, aumente o `--delay` para respeitar os limites de taxa da API.
