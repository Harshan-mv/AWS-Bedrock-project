"""Flask routes for the CI Log Analyzer web app."""

import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

# Load local .env variables before importing/using analyzer config
load_dotenv()

from analyzer import AnalyzerError, analyze_log  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)


@app.route("/", methods=["GET"])
def index():
    """Serve the single-page UI."""
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    """Lightweight health check for containers and load balancers."""
    return jsonify({"status": "ok"}), 200


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    """Analyze a CI/CD log posted as JSON: {"log": "..."}."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "log" not in data:
        return jsonify({"error": "Request body must be JSON with a 'log' field."}), 400

    try:
        result = analyze_log(data["log"])
        return jsonify(result), 200
    except AnalyzerError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except Exception:
        # Never expose stack traces or internal details to callers
        logger.exception("Unexpected error in /api/analyze")
        return jsonify({"error": "An unexpected server error occurred."}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
