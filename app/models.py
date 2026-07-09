"""Small, framework-agnostic data shapes shared across layers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PTRecord:
    """A single Article -> PT mapping row, with its current sample count."""

    article: str
    pt: str
    sample_count: int

    def to_dict(self) -> dict:
        return {
            "article": self.article,
            "pt": self.pt,
            "sample_count": self.sample_count,
        }


@dataclass(frozen=True)
class Label:
    """A generated label, ready to be handed to the print mechanism."""

    pt: str
    sample: int
    barcode: str

    @classmethod
    def build(cls, pt: str, sample: int) -> "Label":
        barcode = f"{pt}-{sample:04d}"
        return cls(pt=pt, sample=sample, barcode=barcode)

    def to_dict(self) -> dict:
        return {"pt": self.pt, "sample": self.sample, "barcode": self.barcode}
