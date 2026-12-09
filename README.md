# LinguaFlow — Language Translation Tool (`CodeAlpha_LanguageTranslationTool`)

Completed implementation for **CodeAlpha Artificial Intelligence Internship — Task 1: Language Translation Tool**.

## Features
- **Interactive Web UI:** Clean dual-pane interface with **Source** and **Target** language selectors, quick sample phrases, character counter (`5000` max), `Ctrl+Enter` shortcut, and light/dark theme toggle.
- **Multiple Translation API Engines:**
  - **Google Translate (No-Key Mode):** Ready out-of-the-box without needing paid credentials.
  - **Google Cloud Translation API v2:** Uses `GOOGLE_TRANSLATE_API_KEY` when configured in `.env`.
  - **Microsoft Translator (Azure AI) API v3.0:** Uses `AZURE_TRANSLATOR_KEY` and `AZURE_TRANSLATOR_REGION` when configured in `.env`.
- **Auto-Detect & Language Swap:** Detects source language automatically when set to `Auto-detect` and supports swapping languages and text.
- **Usability Extras:**
  - **One-Click Copy:** Copies translated output to the clipboard with confirmation feedback.
  - **Text-to-Speech (TTS):** Generates MP3 audio for both source and translated text via `/api/tts` (`gTTS`) with browser `speechSynthesis` fallback.
  - **Recent History:** Saves up to 5 recent translations locally in the browser.

## Project Structure
```text
CodeAlpha_LanguageTranslationTool/
├── app.py                  # Flask server & REST endpoints
├── translator.py           # Translation providers, validation & error handling
├── tts_service.py          # In-memory MP3 speech synthesis using gTTS
├── templates/
│   └── index.html          # Main translator web interface
├── static/
│   ├── styles.css          # Responsive light/dark UI styling
│   └── app.js              # Client logic (translate, swap, copy, TTS, history)
├── tests/
│   └── test_translator.py  # Pytest unit & Flask API tests
├── .env.example            # Optional API key configuration template
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup & Running Locally

### 1. Create and activate a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. (Optional) Configure official API keys
By default, the app works immediately using **Google Translate (No-Key Mode)**.  
To use **Google Cloud Translation API v2** or **Microsoft Translator API v3.0**, copy `.env.example` to `.env` and fill in your credentials:
```powershell
Copy-Item .env.example .env
```

### 3. Run the application
```powershell
python app.py
```
Open your browser at `http://127.0.0.1:5000`.

### 4. Run tests
```powershell
pytest -v
```
