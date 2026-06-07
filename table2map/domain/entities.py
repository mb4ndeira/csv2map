from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Annotated


GEOCODE_COLUMNS = [
    "gc_name", "gc_full_address", "gc_street", "gc_neighborhood",
    "gc_postcode", "gc_city", "gc_state", "gc_country",
    "gc_latitude", "gc_longitude", "gc_type", "gc_confidence", "gc_error",
]


class Address(BaseModel):
    value: str

    @model_validator(mode="after")
    def not_blank(self) -> Address:
        if not self.value.strip():
            raise ValueError("endereço não pode estar em branco")
        return self


class GeocodedAddress(BaseModel):
    model_config = {"extra": "allow"}

    gc_name: str = ""
    gc_full_address: str = ""
    gc_street: str = ""
    gc_neighborhood: str = ""
    gc_postcode: str = ""
    gc_city: str = ""
    gc_state: str = ""
    gc_country: str = ""
    gc_latitude: float | None = None
    gc_longitude: float | None = None
    gc_type: str = ""
    gc_confidence: str = ""
    gc_error: str = ""

    @field_validator("gc_latitude", "gc_longitude", mode="before")
    @classmethod
    def empty_to_none(cls, v):
        if v == "" or v is None:
            return None
        return v

    @property
    def has_coordinates(self) -> bool:
        return self.gc_latitude is not None and self.gc_longitude is not None

    def to_flat_dict(self) -> dict:
        return {
            "gc_name":         self.gc_name,
            "gc_full_address": self.gc_full_address,
            "gc_street":       self.gc_street,
            "gc_neighborhood": self.gc_neighborhood,
            "gc_postcode":     self.gc_postcode,
            "gc_city":         self.gc_city,
            "gc_state":        self.gc_state,
            "gc_country":      self.gc_country,
            "gc_latitude":     self.gc_latitude if self.gc_latitude is not None else "",
            "gc_longitude":    self.gc_longitude if self.gc_longitude is not None else "",
            "gc_type":         self.gc_type,
            "gc_confidence":   self.gc_confidence,
            "gc_error":        self.gc_error,
        }
