"""HTTP endpoints: scan by barcode, add sample, print label.

Thin by design - every handler just parses the request, calls into
services/, and shapes the response. No business logic lives here.
"""

from __future__ import annotations

import os

from flask import Flask, jsonify, request, send_from_directory

from app.config import AppConfig
from app.db.mapping_repo import CSVMappingRepository
from app.services import label_service
from app.services.scan_service import (
    ArticleNotFoundError,
    NoMappingError,
    PTNotFoundError,
    SampleLimitReachedError,
    ScanService,
)

_STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


def create_app(config: AppConfig) -> Flask:
    app = Flask(__name__, static_folder=_STATIC_DIR, static_url_path="")

    mapping_repo = CSVMappingRepository(config.mapping.csv_path)
    scan_service = ScanService(config, mapping_repo)

    @app.get("/")
    def index():
        return send_from_directory(_STATIC_DIR, "index.html")

    @app.get("/api/scan/<barcode>")
    def scan(barcode: str):
        try:
            result = scan_service.scan(barcode)
        except ArticleNotFoundError:
            return jsonify({"status": "article_not_found", "barcode": barcode}), 404
        except NoMappingError as exc:
            return (
                jsonify(
                    {
                        "status": "no_mapping",
                        "barcode": barcode,
                        "article": str(exc),
                    }
                ),
                200,
            )

        return jsonify(
            {
                "status": "found",
                "barcode": result.barcode,
                "article": result.article,
                "pts": [pt.to_dict() for pt in result.pts],
            }
        )

    @app.post("/api/samples")
    def add_sample():
        body = request.get_json(force=True, silent=True) or {}
        article = body.get("article")
        pt = body.get("pt")
        if not article or not pt:
            return jsonify({"error": "article and pt are required"}), 400

        try:
            updated = scan_service.add_sample(article, pt)
        except PTNotFoundError:
            return jsonify({"error": f"no mapping for article={article} pt={pt}"}), 404
        except SampleLimitReachedError:
            return jsonify({"error": f"PT {pt} has reached its sample limit"}), 409

        return jsonify(updated.to_dict())

    @app.post("/api/labels")
    def print_label():
        body = request.get_json(force=True, silent=True) or {}
        article = body.get("article")
        pt = body.get("pt")
        if not article or not pt:
            return jsonify({"error": "article and pt are required"}), 400

        pts = mapping_repo.get_pts_for_article(article)
        match = next((r for r in pts if r.pt == pt), None)
        if match is None:
            return jsonify({"error": f"no mapping for article={article} pt={pt}"}), 404

        label = label_service.build_label(match)

        try:
            label_service.print_label(label)
        except NotImplementedError:
            return (
                jsonify(
                    {
                        "label": label.to_dict(),
                        "warning": "print integration not implemented yet",
                    }
                ),
                501,
            )

        return jsonify({"label": label.to_dict()})

    return app
