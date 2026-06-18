"""Admin dashboard and health check routes"""

from flask import Blueprint, jsonify
from database.db import get_all_logs, get_stats

admin_bp = Blueprint("admin", __name__)
health_bp = Blueprint("health", __name__)


@admin_bp.route("/logs", methods=["GET"])
def get_logs():
    logs = get_all_logs(100)
    return jsonify({"logs": logs, "count": len(logs)})


@admin_bp.route("/stats", methods=["GET"])
def get_statistics():
    stats = get_stats()
    return jsonify(stats)


@health_bp.route("/health", methods=["GET"])
def health_check():
    import sys
    checks = {}

    try:
        import pytesseract
        checks["tesseract"] = "ok"
    except Exception:
        checks["tesseract"] = "missing"

    try:
        import cv2
        checks["opencv"] = "ok"
    except Exception:
        checks["opencv"] = "missing"

    try:
        import sklearn
        checks["sklearn"] = "ok"
    except Exception:
        checks["sklearn"] = "missing"

    try:
        import imagehash
        checks["imagehash"] = "ok"
    except Exception:
        checks["imagehash"] = "missing"

    return jsonify({
        "status": "operational",
        "python": sys.version,
        "dependencies": checks
    })
