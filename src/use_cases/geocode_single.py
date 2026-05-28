from src.domain.entities import GeocodedAddress
from src.infrastructure.geocoding.mapbox import geocode


def run(search_text: str, country: str = None, proximity: str = "ip") -> GeocodedAddress:
    return geocode(search_text, country=country, proximity=proximity)
