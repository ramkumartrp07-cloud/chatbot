# SpeakSmart – English Speaking Practice Chatbot

SpeakSmart is a Flask + SQLite English tutoring platform with real Gemini or OpenAI integration,
grammar feedback, vocabulary learning, sentence improvement, role-play scenarios, daily challenges,
progress tracking, and browser speech recognition/text-to-speech.

## Setup

1. Open the `SpeakSmart` folder in VS Code.
2. Create a virtual environment:
   - Windows: `py -m venv .venv`
   - Activate: `.venv\Scripts\activate`
3. Install dependencies: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env`.
5. Set `AI_PROVIDER=gemini` and add `GEMINI_API_KEY`, or set `AI_PROVIDER=openai` and add `OPENAI_API_KEY`.
6. Run: `python app.py`
7. Open `http://127.0.0.1:5000`

The default provider is Gemini. `GEMINI_MODEL` and `OPENAI_MODEL` may be changed to models available
to your account. API keys are loaded from `.env` and never sent to frontend JavaScript.

## Voice

Speech recognition uses the browser Web Speech API and works best in Chromium browsers. Text-to-speech
uses browser SpeechSynthesis. If speech recognition is unavailable, the interface displays a fallback
message and typing remains available.

## Database

SQLite is created automatically at `database/database.db`. It stores settings, conversation history,
grammar feedback, saved vocabulary, challenges, and progress.
