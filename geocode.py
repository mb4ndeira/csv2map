import os
import sys
import json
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

def geocode(
    search_text: str,
    country: str = None,
    limit: int = 1,
    proximity: str = "ip",  
    bbox: str = None,      
) -> list[dict]:
    if not MAPBOX_TOKEN:
        raise ValueError("MAPBOX_ACCESS_TOKEN environment variable is not set")

    params = {
        "q": search_text,
        "access_token": MAPBOX_TOKEN,
        "limit": limit,
        "proximity": proximity,
    }
    if country:
        params["country"] = country
    if bbox:
        params["bbox"] = bbox

    query_string = urllib.parse.urlencode(params)
    url = f"https://api.mapbox.com/search/geocode/v6/forward?{query_string}"

    with urllib.request.urlopen(url) as response:
        data = json.loads(response.read())

    results = []
    for feature in data.get("features", []):
        coords = feature["geometry"]["coordinates"]
        props = feature["properties"]
        results.append({
            "name": props.get("name", ""),
            "full_address": props.get("full_address", ""),
            "longitude": coords[0],
            "latitude": coords[1],
            "place_type": props.get("feature_type", ""),
        })
    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Geocode a location using Mapbox")
    parser.add_argument("query", nargs="+", help="Search text")
    parser.add_argument("--country", "-c", help="Restrict to country (e.g. br, fr, us)")
    parser.add_argument("--limit", "-n", type=int, default=1, help="Number of results (default: 1)")
    parser.add_argument("--lat", type=float, help="Bias latitude (e.g. -27.595)")
    parser.add_argument("--lon", type=float, help="Bias longitude (e.g. -48.548)")
    parser.add_argument(
        "--bbox", "-b",
        help='Bounding box as "min_lon,min_lat,max_lon,max_lat". Example: -48.7,-27.8,-48.3,-27.4',
    )
    args = parser.parse_args()

    query = " ".join(args.query)
    print(f"Searching for: {query}\n")

    if args.lat is not None and args.lon is not None:
        proximity = f"{args.lon},{args.lat}"
    else:
        proximity = "ip"

    results = geocode(
        query,
        country=args.country,
        limit=args.limit,
        proximity=proximity,
        bbox=args.bbox,
    )

    if not results:
        print("No results found.")
        sys.exit(1)

    for i, r in enumerate(results, 1):
        if len(results) > 1:
            print(f"--- Result {i} ---")
        print(f"Name:         {r['name']}")
        print(f"Full address: {r['full_address']}")
        print(f"Latitude:     {r['latitude']}")
        print(f"Longitude:    {r['longitude']}")
        print(f"Type:         {r['place_type']}")
        if len(results) > 1:
            print()
