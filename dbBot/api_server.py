"""
╔═══════════════════════════════════════════════════════════════╗
║         Discord CDN — REST API Server                         ║
║         Serves stored files to external websites              ║
╚═══════════════════════════════════════════════════════════════╝

Usage:
    python api_server.py

Endpoints:
    GET  /api/file/<id>          — Get file metadata + URL
    GET  /api/files              — List all files (with filters)
    GET  /api/categories         — List all categories
    GET  /api/stats              — Storage statistics
    GET  /api/search?q=...       — Search files
    GET  /api/proxy/<id>         — Stream/proxy file content
    POST /api/upload-url         — Register external URL as CDN file
    GET  /health                 — Health check
"""

from flask import Flask, jsonify, request, Response, abort
from flask_cors import CORS
import json
import os
import datetime
import hashlib
import requests
from pathlib import Path
from functools import wraps
from typing import Optional
import mimetypes

# ── Configuration ──────────────────────────────────────────────
DATABASE_FILE  = "storage_db.json"
API_KEY        = os.getenv("CDN_API_KEY", "change-this-secret-key")
PORT           = int(os.getenv("PORT", 5000))
HOST           = os.getenv("HOST", "0.0.0.0")
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "*")   # e.g. "https://yoursite.com"
PROXY_ENABLED  = os.getenv("PROXY_ENABLED", "true").lower() == "true"
MAX_PROXY_SIZE = 50 * 1024 * 1024   # 50 MB max proxy

app = Flask(__name__)
CORS(app, origins=ALLOWED_ORIGIN)

# ══════════════════════════════════════════════════════════════
#  Database
# ══════════════════════════════════════════════════════════════
def load_db() -> dict:
    if os.path.exists(DATABASE_FILE):
        with open(DATABASE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"files": {}, "categories": {}, "stats": {}, "config": {}}

def save_db(data: dict):
    with open(DATABASE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def generate_id(url: str, name: str) -> str:
    content = f"{url}{name}{datetime.datetime.utcnow().isoformat()}"
    return hashlib.md5(content.encode()).hexdigest()[:8].upper()

# ══════════════════════════════════════════════════════════════
#  Auth Middleware
# ══════════════════════════════════════════════════════════════
def require_api_key(f):
    """Protect write endpoints with API key."""
    @wraps(f)
    def decorated(*args, **kwargs):
        key = (
            request.headers.get("X-API-Key") or
            request.args.get("api_key")
        )
        if key != API_KEY:
            return jsonify({
                "success": False,
                "error": "Unauthorized — Invalid or missing API key.",
                "hint": "Pass your key via header: X-API-Key: <key>"
            }), 401
        return f(*args, **kwargs)
    return decorated

# ══════════════════════════════════════════════════════════════
#  Response Helpers
# ══════════════════════════════════════════════════════════════
def ok(data: dict, status: int = 200):
    return jsonify({"success": True, **data}), status

def err(message: str, status: int = 400):
    return jsonify({"success": False, "error": message}), status

def format_file(file_id: str, meta: dict) -> dict:
    """Clean file object for API responses."""
    size = meta.get("size", 0)
    if size >= 1_048_576:
        size_human = f"{size / 1_048_576:.2f} MB"
    elif size >= 1024:
        size_human = f"{size / 1024:.2f} KB"
    else:
        size_human = f"{size} B"

    return {
        "id":            file_id,
        "name":          meta.get("original_name"),
        "url":           meta.get("url"),
        "proxy_url":     f"/api/proxy/{file_id}",
        "type":          meta.get("file_type"),
        "size":          meta.get("size", 0),
        "size_human":    size_human,
        "category":      meta.get("category"),
        "tags":          meta.get("tags", []),
        "description":   meta.get("description"),
        "uploaded_at":   meta.get("uploaded_at"),
        "uploader_id":   meta.get("uploader_id"),
        "uploader_name": meta.get("uploader_name"),
    }

# ══════════════════════════════════════════════════════════════
#  ENDPOINTS
# ══════════════════════════════════════════════════════════════

# ── Health Check ───────────────────────────────────────────────
@app.route("/health")
def health():
    db = load_db()
    return ok({
        "status":    "online",
        "files":     len(db.get("files", {})),
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z"
    })

# ── GET /api/file/<id> — Get single file ───────────────────────
@app.route("/api/file/<file_id>")
def get_file(file_id: str):
    db = load_db()
    meta = db["files"].get(file_id.upper())
    if not meta:
        return err(f"File '{file_id.upper()}' not found.", 404)
    return ok({"file": format_file(file_id.upper(), meta)})

# ── GET /api/files — List/filter files ────────────────────────
@app.route("/api/files")
def list_files():
    db    = load_db()
    files = db.get("files", {})

    # Query params
    category  = request.args.get("category")
    file_type = request.args.get("type")
    tag       = request.args.get("tag")
    limit     = min(int(request.args.get("limit", 50)), 200)
    offset    = int(request.args.get("offset", 0))
    sort      = request.args.get("sort", "newest")   # newest | oldest | name

    results = []
    for fid, meta in files.items():
        if category and meta.get("category", "").lower() != category.lower():
            continue
        if file_type and meta.get("file_type", "").lower() != file_type.lower():
            continue
        if tag and tag.lower() not in [t.lower() for t in meta.get("tags", [])]:
            continue
        results.append(format_file(fid, meta))

    # Sorting
    if sort == "oldest":
        results.sort(key=lambda x: x.get("uploaded_at", ""))
    elif sort == "name":
        results.sort(key=lambda x: (x.get("name") or "").lower())
    else:  # newest
        results.sort(key=lambda x: x.get("uploaded_at", ""), reverse=True)

    total = len(results)
    paginated = results[offset: offset + limit]

    return ok({
        "files":  paginated,
        "total":  total,
        "limit":  limit,
        "offset": offset,
        "has_more": (offset + limit) < total
    })

# ── GET /api/search — Search files ────────────────────────────
@app.route("/api/search")
def search_files():
    db      = load_db()
    query   = request.args.get("q", "").lower().strip()
    limit   = min(int(request.args.get("limit", 20)), 100)

    if not query:
        return err("Missing query parameter: ?q=<search term>")

    results = []
    for fid, meta in db.get("files", {}).items():
        name = (meta.get("original_name") or "").lower()
        desc = (meta.get("description") or "").lower()
        tags = [t.lower() for t in meta.get("tags", [])]
        cat  = (meta.get("category") or "").lower()

        if (query in name or query in desc or
                query in tags or query in cat):
            results.append(format_file(fid, meta))

    results.sort(key=lambda x: x.get("uploaded_at", ""), reverse=True)
    results = results[:limit]

    return ok({"results": results, "count": len(results), "query": query})

# ── GET /api/categories — List categories ─────────────────────
@app.route("/api/categories")
def list_categories():
    db    = load_db()
    files = db.get("files", {})
    cats  = {}

    for meta in files.values():
        cat = meta.get("category")
        if cat:
            if cat not in cats:
                cats[cat] = {"name": cat, "count": 0, "files": []}
            cats[cat]["count"] += 1

    return ok({
        "categories": sorted(list(cats.values()), key=lambda x: -x["count"]),
        "total": len(cats)
    })

# ── GET /api/stats — Storage stats ────────────────────────────
@app.route("/api/stats")
def get_stats():
    db    = load_db()
    files = db.get("files", {})

    total_size  = sum(m.get("size", 0) for m in files.values())
    type_counts = {}
    for meta in files.values():
        ft = meta.get("file_type", "Unknown")
        type_counts[ft] = type_counts.get(ft, 0) + 1

    if total_size >= 1_048_576:
        size_human = f"{total_size / 1_048_576:.2f} MB"
    elif total_size >= 1024:
        size_human = f"{total_size / 1024:.2f} KB"
    else:
        size_human = f"{total_size} B"

    return ok({
        "stats": {
            "total_files": len(files),
            "total_size":  total_size,
            "size_human":  size_human,
            "by_type":     type_counts,
        }
    })

# ── GET /api/proxy/<id> — Proxy/stream file ────────────────────
@app.route("/api/proxy/<file_id>")
def proxy_file(file_id: str):
    """
    Streams the actual file content from Discord CDN.
    Useful for bypassing CORS or adding custom headers.
    """
    if not PROXY_ENABLED:
        return err("Proxy is disabled on this server.", 403)

    db   = load_db()
    meta = db["files"].get(file_id.upper())
    if not meta:
        return err(f"File '{file_id.upper()}' not found.", 404)

    url = meta.get("url")
    if not url:
        return err("File URL not available.", 404)

    try:
        # Stream from Discord
        resp = requests.get(url, stream=True, timeout=15)
        if resp.status_code != 200:
            return err(f"Upstream returned {resp.status_code}", 502)

        content_length = int(resp.headers.get("Content-Length", 0))
        if content_length > MAX_PROXY_SIZE:
            return err(f"File too large to proxy (max {MAX_PROXY_SIZE // 1_048_576}MB)", 413)

        # Guess MIME type
        filename = meta.get("original_name", "file")
        mime, _  = mimetypes.guess_type(filename)
        mime     = mime or resp.headers.get("Content-Type", "application/octet-stream")

        # Inline for images/videos, attachment for others
        file_type = meta.get("file_type", "")
        disposition = "inline" if file_type in ("Image", "Video", "Audio") else "attachment"

        def generate():
            for chunk in resp.iter_content(chunk_size=8192):
                yield chunk

        headers = {
            "Content-Type":        mime,
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control":       "public, max-age=86400",
            "X-File-ID":           file_id.upper(),
        }
        if content_length:
            headers["Content-Length"] = str(content_length)

        return Response(generate(), status=200, headers=headers)

    except requests.exceptions.Timeout:
        return err("Upstream request timed out.", 504)
    except Exception as e:
        return err(f"Proxy error: {str(e)}", 500)

# ── POST /api/upload-url — Register URL as CDN file ───────────
@app.route("/api/upload-url", methods=["POST"])
@require_api_key
def register_url():
    """
    Register any external URL as a CDN file in the database.
    Body (JSON): { url, name, category, tags, description }
    """
    body = request.get_json(silent=True)
    if not body or not body.get("url"):
        return err("Request body must include 'url'.")

    url      = body["url"]
    name     = body.get("name") or url.split("/")[-1] or "unnamed"
    category = body.get("category")
    tags     = body.get("tags", [])
    desc     = body.get("description", "")

    # Detect file type
    ext = Path(name).suffix.lower()
    type_map = {
        (".jpg",".jpeg",".png",".gif",".webp",".svg",".ico"): ("Image",  "🖼️"),
        (".mp4",".mov",".avi",".mkv",".webm"):                 ("Video",  "🎬"),
        (".mp3",".wav",".ogg",".flac",".aac"):                 ("Audio",  "🎵"),
        (".pdf",".doc",".docx",".txt",".md"):                  ("Document","📄"),
    }
    file_type = "File"
    for exts, (ft, _) in type_map.items():
        if ext in exts:
            file_type = ft
            break

    file_id  = generate_id(url, name)
    metadata = {
        "url":           url,
        "proxy_url":     f"/api/proxy/{file_id}",
        "original_name": name,
        "file_type":     file_type,
        "size":          body.get("size", 0),
        "category":      category,
        "tags":          tags,
        "description":   desc,
        "uploader_id":   None,
        "uploader_name": "API",
        "uploaded_at":   datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        "channel_id":    None,
        "message_id":    None,
        "guild_id":      None,
        "source":        "api"
    }

    db = load_db()
    db["files"][file_id] = metadata
    db["stats"]["total_uploads"] = db["stats"].get("total_uploads", 0) + 1
    save_db(db)

    return ok({"file": format_file(file_id, metadata), "message": "File registered successfully."}, 201)

# ── DELETE /api/file/<id> — Delete file ───────────────────────
@app.route("/api/file/<file_id>", methods=["DELETE"])
@require_api_key
def delete_file(file_id: str):
    db = load_db()
    fid = file_id.upper()
    if fid not in db["files"]:
        return err(f"File '{fid}' not found.", 404)
    name = db["files"][fid].get("original_name", fid)
    del db["files"][fid]
    save_db(db)
    return ok({"message": f"File '{name}' deleted from database.", "id": fid})

# ── PATCH /api/file/<id> — Update file metadata ───────────────
@app.route("/api/file/<file_id>", methods=["PATCH"])
@require_api_key
def update_file(file_id: str):
    db   = load_db()
    fid  = file_id.upper()
    meta = db["files"].get(fid)
    if not meta:
        return err(f"File '{fid}' not found.", 404)

    body    = request.get_json(silent=True) or {}
    allowed = ["original_name", "category", "tags", "description"]
    updated = {}

    for field in allowed:
        if field in body:
            db["files"][fid][field] = body[field]
            updated[field] = body[field]

    save_db(db)
    return ok({
        "message": "File updated.",
        "id": fid,
        "updated_fields": updated,
        "file": format_file(fid, db["files"][fid])
    })

# ══════════════════════════════════════════════════════════════
#  Error Handlers
# ══════════════════════════════════════════════════════════════
@app.errorhandler(404)
def not_found(e):
    return jsonify({"success": False, "error": "Endpoint not found."}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"success": False, "error": "Method not allowed."}), 405

@app.errorhandler(500)
def internal_error(e):
    return jsonify({"success": False, "error": "Internal server error."}), 500

# ══════════════════════════════════════════════════════════════
#  Run
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"""
╔══════════════════════════════════════════════╗
║  🚀  Discord CDN — API Server                ║
║  🌐  Running on http://{HOST}:{PORT}          
║  🔑  API Key: {API_KEY[:8]}...{'*' * 12}    
║  📦  Database: {DATABASE_FILE}               
╚══════════════════════════════════════════════╝

  Endpoints:
  → GET  /api/file/<id>
  → GET  /api/files?category=&type=&tag=&limit=&offset=
  → GET  /api/search?q=<query>
  → GET  /api/categories
  → GET  /api/stats
  → GET  /api/proxy/<id>       (stream file)
  → POST /api/upload-url       (requires API key)
  → DEL  /api/file/<id>        (requires API key)
  → PATCH /api/file/<id>       (requires API key)
  → GET  /health
    """)
    app.run(host=HOST, port=PORT, debug=False)
