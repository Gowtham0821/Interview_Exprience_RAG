import logging
from threading import BoundedSemaphore
from time import perf_counter

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from backend.config import MAX_QUESTION, ROOT
from backend.pipeline import PipelineProviderError, answer_question


def create_app():
    app = Flask(__name__, static_folder=str(ROOT / "frontend"), static_url_path="")
    app.config.update(MAX_CONTENT_LENGTH=8192, TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"])
    active_request = BoundedSemaphore(1)

    def error(code, message, status):
        return jsonify(error={"code": code, "message": message}), status

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def http_error(exception):
        return error(exception.name.lower().replace(" ", "_"), exception.description, exception.code)

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/chat")
    def chat():
        if not request.is_json:
            return error("invalid_content_type", "Send an application/json request.", 415)
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or set(payload) - {"question", "cloud_consent"}:
            return error("invalid_request", "Send a question and cloud_consent.", 400)
        question = payload.get("question")
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= MAX_QUESTION:
            return error("invalid_question", f"Enter a question of 1 to {MAX_QUESTION} characters.", 400)
        if payload.get("cloud_consent") is not True:
            return error("consent_required", "Allow NVIDIA to process the current question.", 403)
        if not active_request.acquire(blocking=False):
            return error("busy", "Another question is processing. Try again when it finishes.", 429)
        started = perf_counter()
        try:
            return jsonify(answer_question(question.strip()))
        except PipelineProviderError as exception:
            app.logger.warning("inference_error stage=%s timed_out=%s", exception.stage, exception.timed_out)
            if exception.timed_out:
                return error("provider_timeout", "An inference request timed out. Please try again.", 504)
            return error("provider_error", "An inference provider could not complete the request.", 502)
        except Exception as exception:
            app.logger.error("pipeline_error type=%s", type(exception).__name__)
            return error("pipeline_error", "Check the local database and inference configuration.", 503)
        finally:
            app.logger.info("stage=total elapsed_ms=%.0f", (perf_counter() - started) * 1000)
            active_request.release()

    return app


app = create_app()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    app.run(host="127.0.0.1", port=5000, debug=False)
