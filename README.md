# Andaaz Se — Recipe storytelling platform

## Run locally

### Run modes (set in `backend/.env`, see `.env.example`)
1. **No AWS, fully local (default):** Whisper (speech-to-text) + Ollama (`ollama pull gemma3:4b`) through Strands Agents.
   `pip install -r requirements.txt`, install Ollama from ollama.com, then `python app.py`. Install ffmpeg too so video frames can be analysed.
2. **No AWS, free Gemini key:** `LLM_PROVIDER=gemini` + `GEMINI_API_KEY`.
3. **Full AWS:** `TRANSCRIBER=aws`, `LLM_PROVIDER=bedrock` (+ `S3_BUCKET`, `AWS_REGION`, `LLM_MODEL`); `pip install boto3`.
4. **Demo mode:** `DEMO_MODE=1` returns a labelled sample recipe, nothing else needed.

### Backend (Flask + AWS: S3, Transcribe, Bedrock via Strands Agents)
```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # fill S3_BUCKET, AWS_REGION, BEDROCK_MODEL_ID
# AWS credentials: `aws configure` (or env vars). ffmpeg must be installed.
python app.py
```
Pipeline: browser records video+audio -> `POST /api/process` -> ffmpeg to mp4 -> S3 -> Transcribe (word timestamps)
-> Strands agent looks at video frames around vague phrases ("thoda sa") -> recipe JSON. Poll `GET /api/result/<job_id>`.
Finished results are cached in `backend/cache/` (demo fallback).

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open the Vite URL printed in the terminal. The frontend expects Flask at `http://127.0.0.1:5000`.

## What's included
- Separate Home, Voice Studio, Recipe Library, Recipe Detail, Favourites, Translator and AI Sous-chef screens.
- Existing `/api/health`, `/api/upload-audio` and `/api/transcribe` Flask endpoints and recorder workflow are retained.
- Recipe favourites are saved in browser local storage.
- Translator uses the MyMemory online translation endpoint; internet access is required and translations should be reviewed.
- The sous-chef currently provides curated, rule-based cooking guidance. It is a UI-ready prototype, **not a connected generative AI model**. To make it genuinely AI-powered, connect a model/provider endpoint and protect its credentials on the Flask server.

## Notes
- Whisper currently auto-detects spoken language. The language selector is retained as a user preference but does not force Whisper's transcription language.
- Sample recipes and external food photography are demonstration content. Replace them with verified recipes and licensed/owned imagery before production.
- Do not commit private recordings, real user recipe data, API keys, virtual environments or `node_modules`.
