# Andaaz Se — AI-Powered Regional Cooking Assistant

Andaaz Se transforms cooking videos and voice recordings into structured recipes using speech recognition and AI. It helps preserve traditional cooking knowledge and family recipes.

## Features

- Record cooking videos and voice instructions.
- Convert spoken instructions into text.
- Generate structured recipes using AI.
- Support for Hindi, English and Odia (subject to speech-recognition availability).
- Recipe Library, Recipe Detail and Favourites.
- Translator and AI Sous-chef interfaces.

## Technology Stack

- **Frontend:** React, Vite, JavaScript
- **Backend:** Python, Flask
- **Speech Recognition:** Browser Speech Recognition / Whisper
- **AI Recipe Generation:** Gemini API
- **Database and Storage:** Browser local storage and backend caching

## Run Locally

### 1. Backend

Open PowerShell:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create your `.env` file using `.env.example` and configure your Gemini API key.

Start the backend:

```powershell
python app.py
```

Backend URL: `http://127.0.0.1:5000`

### 2. Frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal, usually `http://localhost:5173`.

## Important Notes

- Never commit API keys or private recordings.
- Keep `.env`, virtual environments and `node_modules` out of Git.
- Speech recognition accuracy and language availability depend on the browser and recognition service.
- Recipe generation requires a valid configured AI API key.