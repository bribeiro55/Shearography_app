"""Article -> PT -> sample count store, behind an abstract interface
(NF3). The concrete backend is very likely to change (see Open Question
#3 in the brief - concurrency across multiple scan stations), so nothing
outside this file should know it's a CSV today.
"""

from __future__ import annotations

import csv
import os
import threading
from abc import ABC, abstractmethod
from typing import List

from app.models import PTRecord

_FIELDNAMES = ["Article10", "PT", "SampleCount"]


class MappingRepository(ABC):
    """Storage-agnostic interface for the Article -> PT mapping store."""

    @abstractmethod
    def get_pts_for_article(self, article: str) -> List[PTRecord]:
        """Return all PT records mapped to the given article (empty list
        if the article has no mapping yet)."""

    @abstractmethod
    def increment_sample_count(self, article: str, pt: str) -> PTRecord:
        """Increment the sample count for the given article/PT pair by 1
        and return the updated record."""


class CSVMappingRepository(MappingRepository):
    """CSV-backed implementation (NF3's stated starting point).

    Not safe for concurrent writers across multiple processes/stations -
    a single in-process lock only protects against races within this one
    running app instance. See brief section 8, Open Question #3.
    """

    def __init__(self, csv_path: str):
        self._csv_path = csv_path
        self._lock = threading.Lock()
        self._ensure_file_exists()

    def _ensure_file_exists(self) -> None:
        if not os.path.exists(self._csv_path):
            os.makedirs(os.path.dirname(self._csv_path) or ".", exist_ok=True)
            with open(self._csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=_FIELDNAMES)
                writer.writeheader()

    def _read_all(self) -> List[dict]:
        with open(self._csv_path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def _write_all(self, rows: List[dict]) -> None:
        with open(self._csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=_FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def _row_to_record(row: dict) -> PTRecord:
        return PTRecord(
            article=row["Article10"],
            pt=row["PT"],
            sample_count=int(row["SampleCount"]),
        )

    def get_pts_for_article(self, article: str) -> List[PTRecord]:
        with self._lock:
            rows = self._read_all()
        return [
            self._row_to_record(row) for row in rows if row["Article10"] == article
        ]

    def increment_sample_count(self, article: str, pt: str) -> PTRecord:
        with self._lock:
            rows = self._read_all()
            updated = None
            for row in rows:
                if row["Article10"] == article and row["PT"] == pt:
                    row["SampleCount"] = str(int(row["SampleCount"]) + 1)
                    updated = row
                    break

            if updated is None:
                raise KeyError(
                    f"No mapping found for article={article!r} pt={pt!r}"
                )

            self._write_all(rows)
            return self._row_to_record(updated)
