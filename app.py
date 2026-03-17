"""
AI Image Processing Tool - Flask Backend
100% Free & Open Source
"""

import os
import uuid
import sqlite3
import base64
from datetime import datetime
from flask import Flask, request, jsonify, send_file, g
from flask_cors import CORS
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import io

from utils.image_processor import (
    remove_background,
    remove_text,
    convert_to_bw,
    colorize_image,
    get_image_info,
)

app = Flask(__name__)
CORS(app, origins=["*"])

# ─── Configuration ───────────────────────────────────────────────────────────
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
app.config["UPLOAD_FOLDER"] = os.path.join(os.path.dirname(__file__), "uploads")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB max
app.config["DATABASE"] = os.path.join(os.path.dirname(__file__), "..", "database", "db.sqlite")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp", "gif"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)


# ─── Database ─────────────────────────────────────────────────────────────────
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(app.config["DATABASE"])
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT    UNIQUE NOT NULL,
            email    TEXT    UNIQUE NOT NULL,
            password TEXT    NOT NULL,
            created  TEXT    NOT NULL
        );

        CREATE TABLE IF NOT EXISTS image_history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER,
            session_id   TEXT    NOT NULL,
            original_name TEXT   NOT NULL,
            tool_used    TEXT    NOT NULL,
            file_size    INTEGER,
            processed_at TEXT    NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
    """)
    db.commit()
    db.close()


# ─── Helpers ──────────────────────────────────────────────────────────────────
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def image_to_base64(image_bytes: bytes, fmt: str = "PNG") -> str:
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    mime = f"image/{fmt.lower()}"
    return f"data:{mime};base64,{encoded}"


def save_history(session_id: str, original_name: str, tool: str, size: int, user_id=None):
    try:
        db = get_db()
        db.execute(
            "INSERT INTO image_history (user_id, session_id, original_name, tool_used, file_size, processed_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, session_id, original_name, tool, size, datetime.utcnow().isoformat()),
        )
        db.commit()
    except Exception as e:
        print(f"[DB] History save failed: {e}")


# ─── Auth Routes ──────────────────────────────────────────────────────────────
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    email    = data.get("email", "").strip()
    password = data.get("password", "")

    if not all([username, email, password]):
        return jsonify({"error": "All fields are required"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (username, email, password, created) VALUES (?, ?, ?, ?)",
            (username, email, generate_password_hash(password), datetime.utcnow().isoformat()),
        )
        db.commit()
        return jsonify({"message": "Account created successfully"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username or email already exists"}), 409


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email    = data.get("email", "").strip()
    password = data.get("password", "")

    db   = get_db()
    user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    if user and check_password_hash(user["password"], password):
        return jsonify({
            "message": "Login successful",
            "user": {"id": user["id"], "username": user["username"], "email": user["email"]},
        })
    return jsonify({"error": "Invalid credentials"}), 401


# ─── Image Processing Routes ──────────────────────────────────────────────────
@app.route("/api/upload", methods=["POST"])
def upload_image():
    if "image" not in request.files:
        return jsonify({"error": "No image provided"}), 400

    file = request.files["image"]
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type. Use PNG, JPG, JPEG, WEBP, or BMP"}), 400

    image_data = file.read()
    session_id = str(uuid.uuid4())
    info = get_image_info(image_data)

    # Store temporarily
    fname = f"{session_id}_{secure_filename(file.filename)}"
    fpath = os.path.join(app.config["UPLOAD_FOLDER"], fname)
    with open(fpath, "wb") as f:
        f.write(image_data)

    return jsonify({
        "message":    "Image uploaded successfully",
        "session_id": session_id,
        "filename":   file.filename,
        "info":       info,
        "preview":    image_to_base64(image_data, info.get("format", "PNG")),
    })


@app.route("/api/remove-background", methods=["POST"])
def api_remove_background():
    data = request.get_json() or {}
    image_b64 = data.get("image")
    session_id = data.get("session_id", str(uuid.uuid4()))

    if not image_b64:
        return jsonify({"error": "No image data"}), 400

    try:
        # Decode base64 image
        if "," in image_b64:
            image_b64 = image_b64.split(",")[1]
        image_bytes = base64.b64decode(image_b64)

        result_bytes = remove_background(image_bytes)
        result_b64   = image_to_base64(result_bytes, "PNG")

        save_history(session_id, "image", "remove-background", len(image_bytes))

        return jsonify({
            "success":    True,
            "result":     result_b64,
            "tool":       "Background Removal",
            "session_id": session_id,
        })
    except Exception as e:
        print(f"[ERROR] remove-background: {e}")
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500


@app.route("/api/remove-text", methods=["POST"])
def api_remove_text():
    data = request.get_json() or {}
    image_b64  = data.get("image")
    session_id = data.get("session_id", str(uuid.uuid4()))
    method     = data.get("method", "telea")  # telea | ns

    if not image_b64:
        return jsonify({"error": "No image data"}), 400

    try:
        if "," in image_b64:
            image_b64 = image_b64.split(",")[1]
        image_bytes = base64.b64decode(image_b64)

        result_bytes = remove_text(image_bytes, method=method)
        result_b64   = image_to_base64(result_bytes, "PNG")

        save_history(session_id, "image", "remove-text", len(image_bytes))

        return jsonify({
            "success":    True,
            "result":     result_b64,
            "tool":       "Text Removal",
            "session_id": session_id,
        })
    except Exception as e:
        print(f"[ERROR] remove-text: {e}")
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500


@app.route("/api/bw", methods=["POST"])
def api_bw():
    data = request.get_json() or {}
    image_b64  = data.get("image")
    session_id = data.get("session_id", str(uuid.uuid4()))
    style      = data.get("style", "standard")  # standard | high-contrast | soft

    if not image_b64:
        return jsonify({"error": "No image data"}), 400

    try:
        if "," in image_b64:
            image_b64 = image_b64.split(",")[1]
        image_bytes = base64.b64decode(image_b64)

        result_bytes = convert_to_bw(image_bytes, style=style)
        result_b64   = image_to_base64(result_bytes, "PNG")

        save_history(session_id, "image", "bw-conversion", len(image_bytes))

        return jsonify({
            "success":    True,
            "result":     result_b64,
            "tool":       "Black & White Conversion",
            "session_id": session_id,
        })
    except Exception as e:
        print(f"[ERROR] bw: {e}")
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500


@app.route("/api/colorize", methods=["POST"])
def api_colorize():
    data = request.get_json() or {}
    image_b64  = data.get("image")
    session_id = data.get("session_id", str(uuid.uuid4()))

    if not image_b64:
        return jsonify({"error": "No image data"}), 400

    try:
        if "," in image_b64:
            image_b64 = image_b64.split(",")[1]
        image_bytes = base64.b64decode(image_b64)

        result_bytes = colorize_image(image_bytes)
        result_b64   = image_to_base64(result_bytes, "PNG")

        save_history(session_id, "image", "colorize", len(image_bytes))

        return jsonify({
            "success":    True,
            "result":     result_b64,
            "tool":       "AI Colorization",
            "session_id": session_id,
        })
    except Exception as e:
        print(f"[ERROR] colorize: {e}")
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500


# ─── History Route ────────────────────────────────────────────────────────────
@app.route("/api/history", methods=["GET"])
def get_history():
    limit = min(int(request.args.get("limit", 20)), 100)
    db    = get_db()
    rows  = db.execute(
        "SELECT * FROM image_history ORDER BY processed_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    history = [dict(r) for r in rows]
    return jsonify({"history": history, "count": len(history)})


# ─── Health Check ─────────────────────────────────────────────────────────────
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status":  "ok",
        "version": "1.0.0",
        "tools":   ["remove-background", "remove-text", "bw", "colorize"],
    })


# ─── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    print("✅  Database initialised")
    print("🚀  Starting AI Image Tool backend on http://localhost:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)
