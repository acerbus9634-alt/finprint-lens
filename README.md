# FinePrint Lens — Hackathon MVP
Understand the fine print before you sign.

## What works in this MVP
- Flask web application with a responsive dashboard.
- PDF and image upload with extension and size validation.
- Page-by-page PDF text extraction; OCR fallback for scanned pages/images (requires system Tesseract).
- SQLite persistence for documents, pages, analyses, clauses, chat, and email drafts.
- Optional Gemini structured JSON clause analysis with source-quote verification.
- Clearly labelled local rule-based demo mode if Gemini is not configured or fails.
- Document-text keyword Q&A with source quotation/page and an explicit "Not mentioned in document." fallback.
- Editable clarification/negotiation email draft and copy action.
- Browser speech-to-text where supported.
- Document deletion removes database records and uploaded file.
- Fictional three-page rental agreement PDF included.

## Important limitations
This is an educational informational prototype, not legal advice. Demo mode is keyword-based and is not AI analysis. Q&A uses simple keyword retrieval, not semantic embeddings. Production authentication, per-user isolation, malware scanning, encrypted file storage, audit logs, rate limiting, and deployment hardening are not included. Do not expose this development server publicly or upload sensitive real-world documents.

## Requirements
Python 3.10+. Tesseract OCR must be installed separately for scanned PDFs and images. Gemini API key is optional.

## Windows PowerShell install
```powershell
cd FinePrint-Lens
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
If activation is blocked:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## macOS/Linux install
```bash
cd FinePrint-Lens
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Optional Gemini configuration
Edit `.env` and set `GEMINI_API_KEY` to your own key. Never commit `.env`. Default model is configured in `GEMINI_MODEL`; use a model available to your API account.

## Run
```bash
python app.py
```
Open http://127.0.0.1:5000. Visit `/health` for a health check.

## Demo
Upload `demo/sample_rental_agreement.pdf`. It contains exactly two intentionally ambiguous penalty/deduction conditions and ordinary rental conditions. Verify page 2 and page 3 references.

## Test
```bash
pytest -q
```

## Project structure
- `app.py`: Flask routes/app factory
- `models.py`: SQLAlchemy schema
- `services/document_processor.py`: PDF extraction and OCR
- `services/ai_service.py`: Gemini, demo heuristics, Q&A, email draft
- `templates/`: pages
- `static/`: CSS and browser JavaScript
- `demo/`: fictional agreement
- `tests/`: smoke test

## Suggested next engineering milestones
1. Add secure authentication and per-user document authorization.
2. Improve OCR quality detection and progress reporting.
3. Add chunk-based retrieval and semantic ranking.
4. Add schema validation/retry and provider observability.
5. Add richer source previews, upload scanning, and production security controls.
