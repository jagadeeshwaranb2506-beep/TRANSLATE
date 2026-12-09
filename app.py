"""Flask server for the CodeAlpha Language Translation Tool."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

from translator import (
    MAX_CHARS,
    TranslationError,
    get_available_providers,
    get_default_provider,
    get_languages_payload,
    translate_text,
)
from tts_service import TTSError, synthesize_speech

load_dotenv()


def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.json.ensure_ascii = False

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.get("/health")
    def health() -> tuple[Response, int]:
        return jsonify({"status": "ok"}), 200

    @app.get("/api/config")
    def api_config() -> tuple[Response, int]:
        return jsonify(
            {
                "languages": get_languages_payload(),
                "providers": get_available_providers(),
                "default_provider": get_default_provider(),
                "max_chars": MAX_CHARS,
            }
        ), 200

    @app.post("/api/translate")
    def api_translate() -> tuple[Response, int]:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON request body."}), 400

        text = payload.get("text", "")
        source_lang = payload.get("source_lang", "auto")
        target_lang = payload.get("target_lang", "es")
        provider = payload.get("provider")

        try:
            result = translate_text(
                text=text,
                source_lang=source_lang,
                target_lang=target_lang,
                provider=provider,
            )
        except TranslationError as exc:
            return jsonify({"error": exc.message}), exc.status_code

        return jsonify(result.to_dict()), 200

    @app.post("/api/tts")
    def api_tts() -> Response | tuple[Response, int]:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON request body."}), 400

        text = payload.get("text", "")
        lang = payload.get("lang", "")

        try:
            audio_bytes = synthesize_speech(text=text, lang_code=lang)
        except TTSError as exc:
            return jsonify({"error": exc.message}), exc.status_code

        return Response(
            audio_bytes,
            mimetype="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )

    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host=host, port=port, debug=debug)
