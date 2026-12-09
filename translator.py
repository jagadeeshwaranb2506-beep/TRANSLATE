"""Translation service supporting Google Translate and Microsoft Translator APIs."""

from __future__ import annotations

import html
import os
import uuid
from dataclasses import dataclass
from typing import Any

import requests

MAX_CHARS = 5000
DEFAULT_TIMEOUT_SECONDS = 10

SUPPORTED_LANGUAGES: dict[str, str] = {
    "auto": "Auto-detect",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "hi": "Hindi",
    "zh-CN": "Chinese (Simplified)",
    "ja": "Japanese",
    "ko": "Korean",
    "ar": "Arabic",
    "pt": "Portuguese",
    "ru": "Russian",
    "it": "Italian",
    "nl": "Dutch",
    "tr": "Turkish",
    "bn": "Bengali",
    "ta": "Tamil",
    "te": "Telugu",
    "ur": "Urdu",
}

MICROSOFT_LANG_OVERRIDES: dict[str, str] = {
    "zh-CN": "zh-Hans",
}

MICROSOFT_REVERSE_OVERRIDES: dict[str, str] = {
    "zh-Hans": "zh-CN",
    "zh-Hant": "zh-CN",
}

PROVIDER_METADATA: dict[str, dict[str, Any]] = {
    "google_free": {
        "id": "google_free",
        "name": "Google Translate (No-Key Mode)",
        "requires_key": False,
        "description": "Ready immediately without API credentials.",
    },
    "google_cloud": {
        "id": "google_cloud",
        "name": "Google Cloud Translation API v2",
        "requires_key": True,
        "description": "Uses GOOGLE_TRANSLATE_API_KEY from .env.",
    },
    "microsoft": {
        "id": "microsoft",
        "name": "Microsoft Translator API v3",
        "requires_key": True,
        "description": "Uses AZURE_TRANSLATOR_KEY and AZURE_TRANSLATOR_REGION from .env.",
    },
}


class TranslationError(Exception):
    """Raised when input validation fails or a translation provider errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class TranslationResult:
    """Structured translation output returned to the API layer."""

    translated_text: str
    source_lang: str
    detected_source: str
    target_lang: str
    provider: str

    def to_dict(self) -> dict[str, str]:
        return {
            "translated_text": self.translated_text,
            "source_lang": self.source_lang,
            "detected_source": self.detected_source,
            "target_lang": self.target_lang,
            "provider": self.provider,
        }


def is_provider_configured(provider_id: str) -> bool:
    """Return True if the selected translation provider has required credentials."""
    if provider_id == "google_free":
        return True
    if provider_id == "google_cloud":
        return bool(os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip())
    if provider_id == "microsoft":
        return bool(os.getenv("AZURE_TRANSLATOR_KEY", "").strip())
    return False


def get_default_provider() -> str:
    """Pick the highest-priority configured provider."""
    for candidate in ("google_cloud", "microsoft", "google_free"):
        if is_provider_configured(candidate):
            return candidate
    return "google_free"


def get_available_providers() -> list[dict[str, Any]]:
    """Return provider metadata annotated with live configuration status."""
    return [
        {**meta, "configured": is_provider_configured(provider_id)}
        for provider_id, meta in PROVIDER_METADATA.items()
    ]


def get_languages_payload() -> list[dict[str, str]]:
    """Return supported languages as an ordered list for frontend dropdowns."""
    return [
        {"code": code, "name": name}
        for code, name in SUPPORTED_LANGUAGES.items()
    ]


def _perform_request(
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    json_body: Any = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> Any:
    """Execute an HTTP request and normalize network/upstream API failures."""
    try:
        response = requests.request(
            method=method,
            url=url,
            params=params,
            headers=headers,
            json=json_body,
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise TranslationError(
            "Translation API request timed out. Please try again.",
            status_code=504,
        ) from exc
    except requests.RequestException as exc:
        raise TranslationError(
            "Could not reach the translation service. Check your internet connection.",
            status_code=502,
        ) from exc

    if response.status_code in (401, 403):
        raise TranslationError(
            "Translation API authentication failed. Verify your API key in .env.",
            status_code=401,
        )
    if response.status_code == 429:
        raise TranslationError(
            "Translation API rate limit reached. Please wait a moment and try again.",
            status_code=429,
        )
    if response.status_code >= 400:
        detail = _extract_error_detail(response)
        raise TranslationError(
            f"Translation API error ({response.status_code}): {detail}",
            status_code=502,
        )

    try:
        return response.json()
    except ValueError as exc:
        raise TranslationError(
            "Received an unexpected response format from the translation API.",
            status_code=502,
        ) from exc


def _extract_error_detail(response: requests.Response) -> str:
    """Best-effort extraction of an upstream JSON error message."""
    try:
        payload = response.json()
    except ValueError:
        return response.text.strip()[:200] or "Upstream request failed."

    if isinstance(payload, dict):
        error_obj = payload.get("error")
        if isinstance(error_obj, dict) and error_obj.get("message"):
            return str(error_obj["message"])
        if payload.get("message"):
            return str(payload["message"])
    return "Upstream request failed."


def _translate_google_free(
    text: str, source_lang: str, target_lang: str
) -> tuple[str, str]:
    """Translate using the public Google Translate web endpoint (no key required)."""
    data = _perform_request(
        "GET",
        "https://translate.googleapis.com/translate_a/single",
        params={
            "client": "gtx",
            "sl": source_lang,
            "tl": target_lang,
            "dt": "t",
            "q": text,
        },
    )

    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        raise TranslationError(
            "Unexpected response structure from Google Translate.",
            status_code=502,
        )

    translated_parts = [
        segment[0]
        for segment in data[0]
        if isinstance(segment, list) and segment and isinstance(segment[0], str)
    ]
    translated_text = "".join(translated_parts)
    detected_source = (
        data[2]
        if len(data) > 2 and isinstance(data[2], str) and data[2]
        else source_lang
    )
    return translated_text, detected_source


def _translate_google_cloud(
    text: str, source_lang: str, target_lang: str
) -> tuple[str, str]:
    """Translate using the official Google Cloud Translation API v2."""
    api_key = os.getenv("GOOGLE_TRANSLATE_API_KEY", "").strip()
    if not api_key:
        raise TranslationError(
            "GOOGLE_TRANSLATE_API_KEY is not set in .env. Add it or switch to Google Translate (No-Key Mode).",
            status_code=400,
        )

    body: dict[str, Any] = {
        "q": text,
        "target": target_lang,
        "format": "text",
    }
    if source_lang != "auto":
        body["source"] = source_lang

    data = _perform_request(
        "POST",
        "https://translation.googleapis.com/language/translate/v2",
        params={"key": api_key},
        json_body=body,
    )

    translations = data.get("data", {}).get("translations", [])
    if not translations:
        raise TranslationError(
            "Google Cloud Translation returned no translations.",
            status_code=502,
        )

    item = translations[0]
    translated_text = html.unescape(str(item.get("translatedText", "")))
    detected_source = str(item.get("detectedSourceLanguage") or source_lang)
    return translated_text, detected_source


def _translate_microsoft(
    text: str, source_lang: str, target_lang: str
) -> tuple[str, str]:
    """Translate using the official Microsoft Translator (Azure AI) REST API v3.0."""
    api_key = os.getenv("AZURE_TRANSLATOR_KEY", "").strip()
    if not api_key:
        raise TranslationError(
            "AZURE_TRANSLATOR_KEY is not set in .env. Add it or switch to Google Translate (No-Key Mode).",
            status_code=400,
        )

    endpoint = os.getenv(
        "AZURE_TRANSLATOR_ENDPOINT",
        "https://api.cognitive.microsofttranslator.com",
    ).rstrip("/")
    region = os.getenv("AZURE_TRANSLATOR_REGION", "global").strip()

    params: dict[str, str] = {
        "api-version": "3.0",
        "to": MICROSOFT_LANG_OVERRIDES.get(target_lang, target_lang),
    }
    if source_lang != "auto":
        params["from"] = MICROSOFT_LANG_OVERRIDES.get(source_lang, source_lang)

    headers: dict[str, str] = {
        "Ocp-Apim-Subscription-Key": api_key,
        "Content-Type": "application/json",
        "X-ClientTraceId": str(uuid.uuid4()),
    }
    if region:
        headers["Ocp-Apim-Subscription-Region"] = region

    data = _perform_request(
        "POST",
        f"{endpoint}/translate",
        params=params,
        headers=headers,
        json_body=[{"text": text}],
    )

    if not isinstance(data, list) or not data:
        raise TranslationError(
            "Microsoft Translator returned an empty response.",
            status_code=502,
        )

    first_entry = data[0]
    translations = first_entry.get("translations", [])
    if not translations:
        raise TranslationError(
            "Microsoft Translator returned no translations.",
            status_code=502,
        )

    translated_text = str(translations[0].get("text", ""))
    raw_detected = (
        first_entry.get("detectedLanguage", {}).get("language") or source_lang
    )
    detected_source = MICROSOFT_REVERSE_OVERRIDES.get(raw_detected, raw_detected)
    return translated_text, detected_source


PROVIDER_DISPATCH = {
    "google_free": _translate_google_free,
    "google_cloud": _translate_google_cloud,
    "microsoft": _translate_microsoft,
}


def translate_text(
    text: str,
    source_lang: str,
    target_lang: str,
    provider: str | None = None,
) -> TranslationResult:
    """Validate inputs and translate text using the requested provider."""
    if not isinstance(text, str) or not text.strip():
        raise TranslationError("Please enter text to translate.", status_code=400)

    if len(text) > MAX_CHARS:
        raise TranslationError(
            f"Text exceeds the maximum limit of {MAX_CHARS} characters.",
            status_code=400,
        )

    if source_lang not in SUPPORTED_LANGUAGES:
        raise TranslationError(
            f"Unsupported source language: {source_lang}",
            status_code=400,
        )

    if target_lang not in SUPPORTED_LANGUAGES or target_lang == "auto":
        raise TranslationError(
            "Please select a valid target language.",
            status_code=400,
        )

    resolved_provider = (provider or "").strip() or get_default_provider()
    if resolved_provider not in PROVIDER_DISPATCH:
        raise TranslationError(
            f"Unsupported translation provider: {resolved_provider}",
            status_code=400,
        )

    if source_lang != "auto" and source_lang == target_lang:
        return TranslationResult(
            translated_text=text,
            source_lang=source_lang,
            detected_source=source_lang,
            target_lang=target_lang,
            provider=resolved_provider,
        )

    translated_text, detected_source = PROVIDER_DISPATCH[resolved_provider](
        text, source_lang, target_lang
    )
    return TranslationResult(
        translated_text=translated_text,
        source_lang=source_lang,
        detected_source=detected_source,
        target_lang=target_lang,
        provider=resolved_provider,
    )
