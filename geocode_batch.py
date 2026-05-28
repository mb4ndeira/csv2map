"""
geocode_batch.py — Batch geocoder for statisticians
Reads a CSV with addresses, geocodes each row via Mapbox, writes enriched CSV.

Usage:
    python geocode_batch.py input.csv --column address
    python geocode_batch.py input.csv --column address --output results.csv --country br
    python geocode_batch.py input.csv --column address --delay 0.15 --country br
"""

import os
import sys
import csv
import json
import time
import argparse
import urllib.request
import urllib.parse


def load_dotenv(path=".env"):
    """Load KEY=VALUE pairs from a .env file into os.environ (no overwrite)."""
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except FileNotFoundError:
        pass


load_dotenv()

MAPBOX_TOKEN = os.environ.get("MAPBOX_ACCESS_TOKEN", "")

# Columns added to the output CSV
GEOCODE_COLUMNS = [
    "gc_name",
    "gc_full_address",
    "gc_street",
    "gc_neighborhood",
    "gc_postcode",
    "gc_city",
    "gc_state",
    "gc_country",
    "gc_latitude",
    "gc_longitude",
    "gc_type",
    "gc_confidence",
    "gc_error",
]


def extract_context(context: dict, key: str) -> str:
    """Pull a named segment (postcode, place, region, …) from context."""
    segment = context.get(key, {})
    return segment.get("name", "") if isinstance(segment, dict) else ""


def geocode_one(search_text: str, country: str = None, proximity: str = "ip") -> dict:
    """Return a flat dict of geocoding fields for a single address."""
    empty = {col: "" for col in GEOCODE_COLUMNS}

    if not search_text.strip():
        empty["gc_error"] = "empty input"
        return empty

    params = {
        "q": search_text,
        "access_token": MAPBOX_TOKEN,
        "limit": 1,
        "proximity": proximity,
    }
    if country:
        params["country"] = country

    url = (
        "https://api.mapbox.com/search/geocode/v6/forward?"
        + urllib.parse.urlencode(params)
    )

    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read())
    except Exception as exc:
        empty["gc_error"] = str(exc)
        return empty

    features = data.get("features", [])
    if not features:
        empty["gc_error"] = "no results"
        return empty

    feat = features[0]
    props = feat.get("properties", {})
    coords = feat.get("geometry", {}).get("coordinates", [None, None])
    context = props.get("context", {})

    # Confidence: Mapbox v6 exposes match_code at the top level
    match_code = props.get("match_code", {})
    confidence = match_code.get("confidence", "") if isinstance(match_code, dict) else ""

    return {
        "gc_name":         props.get("name", ""),
        "gc_full_address": props.get("full_address", ""),
        "gc_street":       extract_context(context, "street"),
        "gc_neighborhood": extract_context(context, "neighborhood"),
        "gc_postcode":     extract_context(context, "postcode"),
        "gc_city":         extract_context(context, "place"),
        "gc_state":        extract_context(context, "region"),
        "gc_country":      extract_context(context, "country"),
        "gc_latitude":     coords[1] if coords[1] is not None else "",
        "gc_longitude":    coords[0] if coords[0] is not None else "",
        "gc_type":         props.get("feature_type", ""),
        "gc_confidence":   confidence,
        "gc_error":        "",
    }


def batch_geocode(
    input_path: str,
    address_column: str,
    output_path: str,
    country: str = None,
    proximity: str = "ip",
    delay: float = 0.11,   # ~550 req/min — safely under the 600/min Mapbox limit
):
    if not MAPBOX_TOKEN:
        sys.exit("Error: MAPBOX_ACCESS_TOKEN environment variable is not set.")

    with open(input_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if address_column not in reader.fieldnames:
            sys.exit(
                f"Error: column '{address_column}' not found.\n"
                f"Available columns: {', '.join(reader.fieldnames)}"
            )
        rows = list(reader)
        original_fields = reader.fieldnames

    total = len(rows)
    print(f"Geocoding {total} rows from '{input_path}' …\n")

    out_fields = original_fields + GEOCODE_COLUMNS
    results = []
    errors = 0

    for i, row in enumerate(rows, 1):
        address = row.get(address_column, "")
        geo = geocode_one(address, country=country, proximity=proximity)

        if geo["gc_error"]:
            errors += 1

        results.append({**row, **geo})

        # Progress indicator
        status = "✗" if geo["gc_error"] else "✓"
        bar_filled = int(30 * i / total)
        bar = "█" * bar_filled + "░" * (30 - bar_filled)
        print(
            f"\r[{bar}] {i}/{total}  {status} {address[:50]:<50}",
            end="",
            flush=True,
        )

        if i < total:
            time.sleep(delay)

    print(f"\n\nDone. {total - errors}/{total} geocoded successfully, {errors} failed.")

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(results)

    print(f"Output written to '{output_path}'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Batch geocode a CSV of addresses using Mapbox."
    )
    parser.add_argument("input", help="Input CSV file path")
    parser.add_argument(
        "--column", "-col", required=True,
        help="Name of the column containing the address text"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output CSV path (default: input filename with _geocoded suffix)"
    )
    parser.add_argument("--country", "-c", help="Restrict to country (e.g. br, fr, us)")
    parser.add_argument("--lat", type=float, help="Proximity bias latitude")
    parser.add_argument("--lon", type=float, help="Proximity bias longitude")
    parser.add_argument(
        "--delay", "-d", type=float, default=0.11,
        help="Seconds between requests (default: 0.11 ≈ 550 req/min)"
    )
    args = parser.parse_args()

    if args.output:
        output_path = args.output
    else:
        base = args.input.rsplit(".", 1)
        output_path = f"{base[0]}_geocoded.{base[1]}" if len(base) == 2 else f"{args.input}_geocoded"

    proximity = f"{args.lon},{args.lat}" if (args.lat is not None and args.lon is not None) else "ip"

    batch_geocode(
        input_path=args.input,
        address_column=args.column,
        output_path=output_path,
        country=args.country,
        proximity=proximity,
        delay=args.delay,
    )
