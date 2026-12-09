"""Text-to-speech helper generating in-memory MP3 audio using gTTS."""

from __future__ import annotations

import io

from gtts import gTTS
from gtts.lang import tts_langs

MAX_TTS_CHARS = 2000


class TTSError(Exception):
    """Raised when text-to-speech synthesis fails or inputs are invalid."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _normalize_tts_lang(lang_code: str, available: dict[str, str]) -> str:
    """Resolve language code variants (e.g. zh-CN vs zh) against gTTS codes."""
    if lang_code in available:
        return lang_code

    lowered_map = {code.lower(): code for code in available}
    if lang_code.lower() in lowered_map:
        return lowered_map[lang_code.lower()]

    base = lang_code.split("-")[0].lower()
    if base in lowered_map:
        return lowered_map[base]

    raise TTSError(
        f"Text-to-speech is not available for language '{lang_code}'.",
        status_code=400,
    )


def synthesize_speech(text: str, lang_code: str) -> bytes:
    """Convert text to MP3 audio bytes for the given language code."""
    if not isinstance(text, str) or not text.strip():
        raise TTSError("No text provided for speech synthesis.", status_code=400)

    if not lang_code or lang_code == "auto":
        raise TTSError(
            "Select or detect a specific language before playing audio.",
            status_code=400,
        )

    trimmed = text.strip()[:MAX_TTS_CHARS]

    try:
        available = tts_langs()
        resolved_lang = _normalize_tts_lang(lang_code, available)
        buffer = io.BytesIO()
        tts = gTTS(text=trimmed, lang=resolved_lang)
        tts.write_to_fp(buffer)
        buffer.seek(0)
        return buffer.getvalue()
    except TTSError:
        raise
    except Exception as exc:
        raise TTSError(
            "Could not generate speech audio. Check your internet connection.",
            status_code=502,
        ) from exc
