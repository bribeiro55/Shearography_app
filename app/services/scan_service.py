"""Orchestrates the barcode -> article -> PT list flow, and the
"add sample" action. Route handlers call into this, not into db/
directly - business logic lives here, not in web/routes.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from app.config import AppConfig
from app.db import mcat_client
from app.db.mapping_repo import MappingRepository
from app.models import PTRecord


class ArticleNotFoundError(Exception):
    """Raised when the barcode has no matching row in BD MCAT."""


class NoMappingError(Exception):
    """Raised when the article was found but has no PT mapped yet."""


class PTNotFoundError(Exception):
    """Raised when an add-sample action targets an unknown article/PT pair."""


class SampleLimitReachedError(Exception):
    """Raised when a PT is already at its sample cap (see AppConfig.max_samples_per_pt)."""


@dataclass(frozen=True)
class ScanResult:
    barcode: str
    article: str
    pts: List[PTRecord]


class ScanService:
    def __init__(self, config: AppConfig, mapping_repo: MappingRepository):
        self._config = config
        self._mapping_repo = mapping_repo

    def scan(self, barcode: str) -> ScanResult:
        """Look up a barcode end to end: MCAT for the article, then the
        mapping store for candidate PTs.

        Raises ArticleNotFoundError if the barcode isn't in MCAT (F7),
        or NoMappingError if the article has no PT mapped yet (F8).
        """
        article = mcat_client.get_article_for_barcode(self._config.mcat, barcode)
        if article is None:
            raise ArticleNotFoundError(barcode)

        pts = self._mapping_repo.get_pts_for_article(article)
        if not pts:
            raise NoMappingError(article)

        return ScanResult(barcode=barcode, article=article, pts=pts)

    def add_sample(self, article: str, pt: str) -> PTRecord:
        """Increment the sample count for the operator-selected PT (F5)."""
        existing = self._mapping_repo.get_pts_for_article(article)
        match = next((r for r in existing if r.pt == pt), None)
        if match is None:
            raise PTNotFoundError(f"article={article!r} pt={pt!r}")

        if match.sample_count >= self._config.max_samples_per_pt:
            raise SampleLimitReachedError(pt)

        return self._mapping_repo.increment_sample_count(article, pt)
