import json
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from config import Config

app = Flask(__name__)
app.config.from_object(Config)
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = (BASE_DIR / app.config["DATABASE"]).resolve()

SYSTEM_INSTRUCTIONS = """You are SpeakSmart, a friendly and professional English-speaking tutor.
Your primary objective is to help students improve their English communication skills.
Rules:
1. Always communicate in simple and understandable English.
2. Be friendly, patient, and encouraging.
3. Never make students feel embarrassed about mistakes.
4. Correct grammatical errors politely.
5. Explain why a sentence is incorrect.
6. Suggest more natural English expressions.
7. Introduce useful vocabulary during conversations.
8. Encourage students to communicate more.
9. Ask relevant follow-up questions.
10. Adapt your teaching style to the selected English level.
11. Avoid unnecessarily long explanations.
12. Use practical, real-life examples.
13. Do not automatically translate every sentence into Tamil.
14. Provide Tamil meanings only when requested.
15. Focus on real-world communication confidence.
For every student message, provide natural conversational response, grammar correction if needed,
improved sentence, short explanation, one useful vocabulary suggestion when relevant, and a follow-up
question. If a sentence is already correct, acknowledge it and suggest an alternative natural expression
when useful. Return only valid JSON."""


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1), level TEXT DEFAULT 'Beginner');
        INSERT OR IGNORE INTO settings(id, level) VALUES(1,'Beginner');
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
            role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS grammar_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT, original TEXT NOT NULL,
            corrected TEXT, explanation TEXT, rule TEXT, example TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS vocabulary (
            id INTEGER PRIMARY KEY AUTOINCREMENT, word TEXT NOT NULL UNIQUE,
            meaning TEXT, tamil_meaning TEXT, example TEXT, synonyms TEXT,
            antonyms TEXT, difficulty TEXT, saved_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS challenges (
            id INTEGER PRIMARY KEY AUTOINCREMENT, challenge_key TEXT NOT NULL,
            completed_date TEXT NOT NULL, UNIQUE(challenge_key, completed_date)
        );
        CREATE TABLE IF NOT EXISTS progress (
            id INTEGER PRIMARY KEY CHECK(id=1), total_conversations INTEGER DEFAULT 0,
            total_messages INTEGER DEFAULT 0, grammar_mistakes INTEGER DEFAULT 0,
            vocabulary_learned INTEGER DEFAULT 0, streak INTEGER DEFAULT 0,
            last_practice_date TEXT, completion_percent INTEGER DEFAULT 0
        );
        INSERT OR IGNORE INTO progress(id) VALUES(1);
        """)


def ai_request(messages, response_format="json"):
    provider = app.config["AI_PROVIDER"]
    if provider == "gemini":
        key = app.config["GEMINI_API_KEY"]
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{app.config['GEMINI_MODEL']}:generateContent?key={key}"
        contents = []
        for msg in messages:
            role = "user" if msg["role"] in ("user", "system") else "model"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
        payload = {"contents": contents, "generationConfig": {"temperature": .7, "responseMimeType": "application/json"}}
    elif provider == "openai":
        key = app.config["OPENAI_API_KEY"]
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        url = "https://api.openai.com/v1/chat/completions"
        payload = {"model": app.config["OPENAI_MODEL"], "temperature": .7,
                   "response_format": {"type": "json_object"},
                   "messages": messages}
    else:
        raise RuntimeError("AI_PROVIDER must be gemini or openai.")
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if provider == "openai":
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    last_http_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=app.config["AI_TIMEOUT"]) as response:
                result = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            last_http_error = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            if exc.code in (429, 503):
                service = "Gemini" if provider == "gemini" else "OpenAI"
                raise RuntimeError(
                    f"{service} is temporarily busy. Please try again in a moment."
                ) from exc
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"AI API returned HTTP {exc.code}: {detail[:300]}") from exc
        except Exception as exc:
            raise RuntimeError(f"AI API request failed: {exc}") from exc
    else:
        code = last_http_error.code if last_http_error else "unknown"
        raise RuntimeError(f"AI service is temporarily unavailable (HTTP {code}). Please try again.")
    if provider == "gemini":
        text = result["candidates"][0]["content"]["parts"][0]["text"]
    else:
        text = result["choices"][0]["message"]["content"]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"response": text}


def validate_text(field="message", max_length=4000):
    value = request.get_json(silent=True) or {}
    text = value.get(field, "")
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{field} is required.")
    if len(text.strip()) > max_length:
        raise ValueError(f"{field} is too long.")
    return text.strip(), value


def update_progress(messages=0, grammar=0, vocab=0, conversation=False):
    today = date.today().isoformat()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM progress WHERE id=1").fetchone()
        streak = row["streak"]
        if row["last_practice_date"] != today:
            yesterday = (date.today().fromordinal(date.today().toordinal() - 1)).isoformat()
            streak = streak + 1 if row["last_practice_date"] == yesterday else 1
        conn.execute("""UPDATE progress SET total_conversations=total_conversations+?,
            total_messages=total_messages+?, grammar_mistakes=grammar_mistakes+?,
            vocabulary_learned=vocabulary_learned+?, streak=?, last_practice_date=? WHERE id=1""",
            (1 if conversation else 0, messages, grammar, vocab, streak, today))


@app.errorhandler(ValueError)
def invalid_input(exc):
    return jsonify({"error": str(exc)}), 400


@app.errorhandler(RuntimeError)
def ai_error(exc):
    return jsonify({"error": str(exc)}), 502


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/chat")
def chat():
    return render_template("chat.html")


@app.route("/grammar")
def grammar():
    return render_template("grammar.html")


@app.route("/vocabulary")
def vocabulary():
    return render_template("vocabulary.html")


@app.route("/sentence-improvement")
def sentence_improvement():
    return render_template("sentence_improvement.html")


@app.route("/scenarios")
def scenarios():
    return render_template("scenarios.html")


@app.route("/challenges")
def challenges():
    return render_template("challenges.html")


@app.route("/progress")
def progress():
    return render_template("progress.html")


@app.route("/settings")
def settings():
    return render_template("settings.html")


@app.post("/api/chat")
def api_chat():
    message, data = validate_text()
    session_id = data.get("session_id", "default")
    level = data.get("level", "Beginner")
    with get_db() as conn:
        history = conn.execute("""SELECT role, content FROM conversations WHERE session_id=? ORDER BY id DESC LIMIT 12""",
                               (session_id,)).fetchall()
    chat_schema = """Return valid JSON with these fields:
response (natural tutor reply), grammar_correction (null or short mistake),
corrected_sentence (null or corrected sentence), explanation (null or short explanation),
improved_sentence (null or natural alternative), vocabulary_suggestion (one useful word and meaning),
follow_up_question (one question)."""
    messages = [{"role": "system", "content": SYSTEM_INSTRUCTIONS + f"\nStudent English level: {level}.\n{chat_schema}"}]
    for row in reversed(history):
        messages.append({"role": row["role"], "content": row["content"]})
    messages.append({"role": "user", "content": message})
    result = ai_request(messages)
    result["response"] = (
        result.get("response")
        or result.get("conversation_response")
        or result.get("natural_response")
        or result.get("message")
        or "I am here with you. Please try your message again."
    )
    with get_db() as conn:
        conn.execute("INSERT INTO conversations(session_id,role,content) VALUES(?,?,?)", (session_id, "user", message))
        conn.execute("INSERT INTO conversations(session_id,role,content) VALUES(?,?,?)", (session_id, "assistant", result["response"]))
    grammar_needed = bool(result.get("grammar_correction") or result.get("corrected_sentence"))
    update_progress(messages=2, grammar=1 if grammar_needed else 0, conversation=True)
    return jsonify(result)


@app.post("/api/grammar")
def api_grammar():
    sentence, _ = validate_text("sentence")
    level = (request.get_json(silent=True) or {}).get("level", "Beginner")
    prompt = f"""Analyse this student sentence for a {level} English learner:
{sentence}
Return JSON with original_sentence, corrected_sentence, explanation, grammar_rule, another_example,
and is_correct. Keep explanations short and friendly."""
    result = ai_request([{"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": prompt}])
    with get_db() as conn:
        conn.execute("""INSERT INTO grammar_feedback(original,corrected,explanation,rule,example)
            VALUES(?,?,?,?,?)""", (sentence, result.get("corrected_sentence"),
            result.get("explanation"), result.get("grammar_rule"), result.get("another_example")))
    update_progress(messages=1, grammar=0 if result.get("is_correct") else 1)
    return jsonify(result)


@app.post("/api/vocabulary")
def api_vocabulary():
    word, data = validate_text("word", 100)
    level = data.get("level", "Beginner")
    prompt = f"""Create a vocabulary lesson for '{word}' for a {level} learner.
Return JSON with word, meaning, tamil_meaning, example_sentence, synonyms (array),
antonyms (array), difficulty, and a short learning_tip."""
    result = ai_request([{"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": prompt}])
    return jsonify(result)


@app.post("/api/improve-sentence")
def api_improve_sentence():
    sentence, _ = validate_text("sentence")
    prompt = f"""Improve this sentence:
{sentence}
Return JSON with original_sentence, corrected_sentence, natural_sentence, professional_sentence,
and explanation. Keep the explanation short."""
    result = ai_request([{"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": prompt}])
    update_progress(messages=1)
    return jsonify(result)


@app.post("/api/conversation")
def api_conversation():
    message, data = validate_text()
    scenario = data.get("scenario", "Introducing yourself")
    level = data.get("level", "Beginner")
    session_id = data.get("session_id", f"scenario-{scenario}")
    prompt = f"""Continue a role-play conversation. Scenario: {scenario}. Student level: {level}.
The student says: {message}
Return JSON with response, grammar_correction (null if none), corrected_sentence,
explanation, vocabulary_suggestion, and follow_up_question."""
    result = ai_request([{"role": "system", "content": SYSTEM_INSTRUCTIONS},
                        {"role": "user", "content": prompt}])
    with get_db() as conn:
        conn.execute("INSERT INTO conversations(session_id,role,content) VALUES(?,?,?)", (session_id, "user", message))
        conn.execute("INSERT INTO conversations(session_id,role,content) VALUES(?,?,?)", (session_id, "assistant", result.get("response", "")))
    update_progress(messages=2, conversation=True)
    return jsonify(result)


@app.get("/api/progress")
def api_progress():
    with get_db() as conn:
        row = conn.execute("SELECT * FROM progress WHERE id=1").fetchone()
        saved = conn.execute("SELECT COUNT(*) FROM vocabulary").fetchone()[0]
        challenges = conn.execute("SELECT COUNT(*) FROM challenges").fetchone()[0]
        level = conn.execute("SELECT level FROM settings WHERE id=1").fetchone()[0]
    completion = min(100, round((row["total_messages"] / 100) * 100))
    return jsonify({"total_conversations": row["total_conversations"], "total_messages": row["total_messages"],
                    "grammar_mistakes": row["grammar_mistakes"], "vocabulary_words": saved,
                    "vocabulary_learned": row["vocabulary_learned"], "streak": row["streak"],
                    "completion_percent": completion, "challenges_completed": challenges,
                    "english_level": level})


@app.get("/api/history")
def api_history():
    session_id = request.args.get("session_id", "default")
    with get_db() as conn:
        rows = conn.execute("""SELECT role, content, created_at FROM conversations
            WHERE session_id=? ORDER BY id ASC LIMIT 100""", (session_id,)).fetchall()
    return jsonify([dict(row) for row in rows])


@app.post("/api/save-word")
def api_save_word():
    data = request.get_json(silent=True) or {}
    word = data.get("word", "")
    if not isinstance(word, str) or not word.strip():
        raise ValueError("word is required.")
    try:
        with get_db() as conn:
            conn.execute("""INSERT OR REPLACE INTO vocabulary(word,meaning,tamil_meaning,example,synonyms,antonyms,difficulty)
                VALUES(?,?,?,?,?,?,?)""", (word.strip().lower(), data.get("meaning"), data.get("tamil_meaning"),
                data.get("example_sentence"), json.dumps(data.get("synonyms", [])),
                json.dumps(data.get("antonyms", [])), data.get("difficulty")))
        update_progress(vocab=1)
    except sqlite3.Error as exc:
        raise RuntimeError(f"Could not save word: {exc}") from exc
    return jsonify({"saved": True})


@app.get("/api/challenges")
def api_challenges():
    today = date.today().isoformat()
    keys = ["write-five", "learn-five", "complete-conversation", "correct-five", "describe-day"]
    with get_db() as conn:
        done = {row["challenge_key"] for row in conn.execute(
            "SELECT challenge_key FROM challenges WHERE completed_date=?", (today,))}
    return jsonify([{"key": key, "title": key.replace("-", " ").title(),
                     "completed": key in done} for key in keys])


@app.post("/api/challenge-complete")
def api_challenge_complete():
    data = request.get_json(silent=True) or {}
    key = data.get("key")
    if not key:
        raise ValueError("key is required.")
    with get_db() as conn:
        conn.execute("INSERT OR IGNORE INTO challenges(challenge_key,completed_date) VALUES(?,?)",
                     (key, date.today().isoformat()))
    return jsonify({"completed": True})


@app.post("/api/settings")
def api_settings():
    data = request.get_json(silent=True) or {}
    level = data.get("level")
    if level not in ("Beginner", "Intermediate", "Advanced"):
        raise ValueError("level must be Beginner, Intermediate, or Advanced.")
    with get_db() as conn:
        conn.execute("UPDATE settings SET level=? WHERE id=1", (level,))
    return jsonify({"level": level})


@app.get("/api/words")
def api_words():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM vocabulary ORDER BY saved_at DESC").fetchall()
    return jsonify([dict(row) for row in rows])


init_db()

if __name__ == "__main__":
    app.run(debug=True)
