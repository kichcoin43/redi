#!/usr/bin/env python3
"""
QR Redirector — версия для деплоя на Render / VPS.
- слушает порт из env PORT (Render предоставляет $PORT)
- хранит redirects.json
- имеет простой web UI и API для добавления правила
- сопоставляет по полной ссылке, host+path и по path-only
"""
import os
import json
from urllib.parse import urlparse

from flask import Flask, request, redirect, jsonify, render_template_string

DB_FILE = "redirects.json"
ALLOWED_EXT = {"png", "jpg", "jpeg", "bmp"}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")

# ---- DB helpers ----
def load_db():
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

# ---- UI ----
INDEX_HTML = """
<!doctype html>
<title>QR Redirector (Render)</title>
<h2>QR Redirector — правила</h2>
<form method=post action="/api/add">
  <label>Ключ (полный URL или host/path или просто /path): <input type=text name=key size=60></label><br>
  <label>Цель (target URL): <input type=text name=target size=60 placeholder="https://t.me/YourBot"></label><br><br>
  <input type=submit value="Добавить правило">
</form>
<hr>
<h3>Сохранённые правила</h3>
<ul>
{% for k,v in db.items() %}
  <li><b>{{k}}</b>  —&gt;  <a href="{{v}}" target=_blank>{{v}}</a></li>
{% else %}
  <li>правил нет</li>
{% endfor %}
</ul>
<p>Public URL: <b>{{host}}</b></p>
"""

@app.route("/", methods=["GET"])
def index():
    db = load_db()
    return render_template_string(INDEX_HTML, db=db, host=request.host_url)

# ---- API to add rule ----
@app.route("/api/add", methods=["POST"])
def api_add():
    key = request.form.get("key") or request.json.get("key")
    target = request.form.get("target") or request.json.get("target")
    if not key or not target:
        return ("Missing key or target", 400)
    db = load_db()
    db[key.rstrip("/")] = target
    save_db(db)
    return redirect("/") if request.form else jsonify({"ok": True, "key": key, "target": target})

# ---- Catch-all ----
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def catch_all(path):
    db = load_db()
    # Build variants to match
    scheme = request.scheme
    host = request.host  # may include :port
    requested_full = f"{scheme}://{host}/{path}".rstrip("/")
    requested_host_path = f"{host}/{path}".rstrip("/")
    requested_path_only = f"/{path}".rstrip("/") if path else "/"
    # Try exact matches
    candidates = [requested_full, requested_host_path, requested_path_only, f"{host}/"]
    for key, target in db.items():
        k = key.rstrip("/")
        if k in candidates or k == requested_full or k == requested_host_path or k == requested_path_only:
            return redirect(target, code=302)
        # if key is a URL, compare its netloc+path
        try:
            p = urlparse(k if "://" in k else "http://"+k)
            kp = (p.netloc + p.path).rstrip("/")
            if kp == requested_host_path:
                return redirect(target, code=302)
        except Exception:
            pass
    return ("No redirect found. Requested: " + requested_full, 404)

if __name__ == "__main__":
    if not os.path.exists(DB_FILE):
        save_db({})
    port = int(os.environ.get("PORT", 5000))
    print(f"Running on 0.0.0.0:{port}")
    app.run(host="0.0.0.0", port=port)
