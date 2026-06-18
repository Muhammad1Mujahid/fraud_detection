"""
PayShield - AI-Powered Fraud Detection System
Main Flask Application
"""
import os
import sys
import logging

# Load .env file manually (no python-dotenv dependency)
def load_env():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, val = line.partition("=")
                    os.environ.setdefault(key.strip(), val.strip())

load_env()

# Set tesseract path if specified in env (Windows)
tess_cmd = os.environ.get("TESSERACT_CMD")
if tess_cmd:
    try:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = tess_cmd
    except ImportError:
        pass

from flask import Flask
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.db import init_db
from routes.verify import verify_bp
from routes.admin import admin_bp, health_bp

logging.basicConfig(
    level=getattr(logging, os.environ.get("LOG_LEVEL", "INFO")),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.environ.get("LOG_FILE", "payshield.log"))
    ]
)
logger = logging.getLogger(__name__)


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_UPLOAD_MB", 10)) * 1024 * 1024
    app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(__file__), "uploads")
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "payshield-dev-key")

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    CORS(app, origins=["*"])
    init_db()

    app.register_blueprint(verify_bp, url_prefix="/api")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(health_bp, url_prefix="/api")

    logger.info("PayShield backend started on port %s", os.environ.get("PORT", 5000))
    return app


if __name__ == "__main__":
    app = create_app()
    app.run(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    )
