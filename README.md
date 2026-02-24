<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=5865F2&height=200&section=header&text=Discord%20CDN%20Bot&fontSize=60&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Turn%20your%20Discord%20server%20into%20a%20free%20CDN%20%F0%9F%9A%80&descAlignY=55&descAlign=50" width="100%" />

<br/>

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![discord.py](https://img.shields.io/badge/discord.py-2.3+-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discordpy.readthedocs.io)
[![Flask](https://img.shields.io/badge/Flask-3.0+-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)
[![Stars](https://img.shields.io/github/stars/yourusername/discord-cdn-bot?style=for-the-badge&color=FFD700)](https://github.com/yourusername/discord-cdn-bot/stargazers)

<br/>

> **Use your Discord server as a zero-cost CDN database.**  
> Upload files → get instant links → serve them anywhere.

<br/>

[**🚀 Quick Start**](#-quick-start) · [**📡 API Docs**](#-rest-api) · [**🤖 Commands**](#-bot-commands) · [**💻 SDK**](#-javascript-sdk)

<br/>

</div>

---

## 🧠 How It Works

```
Discord Server (Storage Channel)
        │
        ▼  upload file
  ┌─────────────┐        ┌──────────────────┐        ┌────────────────┐
  │ Discord Bot │ ──────▶│  storage_db.json │◀──────▶│  Flask REST API│
  │  (bot.py)   │        │   (local DB)     │        │ (api_server.py)│
  └─────────────┘        └──────────────────┘        └───────┬────────┘
        │                                                     │
        ▼  auto-capture + assign ID                           ▼
  Discord CDN URL                                     Your Website / App
  (permanent link)                                    (via cdn-sdk.js)
```

Your Discord channel acts as the storage layer. Every file you upload gets a **unique 8-char ID** and a permanent CDN link that you can use anywhere — on your website, in emails, in apps.

---

## ✨ Features

<table>
<tr>
<td width="50%">

### 🤖 Discord Bot
- **Auto-capture** every file sent to a designated channel
- **Instant CDN link** with unique File ID returned on upload
- **14 slash commands** for full file management
- **Permission system** — users own their files, admins manage all
- **Rich embeds** with image previews, metadata & quick actions
- **Export to JSON** — download your entire file database

</td>
<td width="50%">

### 🌐 REST API Server
- **9 endpoints** serving your stored files
- **File proxy/streaming** — bypasses CORS completely
- **Advanced filtering** by category, type, tag, date
- **Full-text search** across names, tags & descriptions
- **API key protection** for write operations
- **CORS-ready** for seamless website integration

</td>
</tr>
</table>

---

## 📁 Project Structure

```
discord-cdn-bot/
│
├── 🤖  bot.py              → Discord bot (auto-capture + slash commands)
├── 🌐  api_server.py       → Flask REST API server
├── 📦  cdn-sdk.js          → JavaScript SDK for your website
├── 🧪  example.html        → Live demo page (open in browser)
├── 🚀  run.py              → Launch bot + API simultaneously
│
├── 📄  requirements.txt
├── 🔒  .env.example
└── 🗄️  storage_db.json     → Auto-generated local database
```

---

## 🚀 Quick Start

### 1 · Clone & Install

```bash
git clone https://github.com/yourusername/discord-cdn-bot.git
cd discord-cdn-bot
pip install -r requirements.txt
```

### 2 · Create Your Discord Bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications) → **New Application**
2. Navigate to **Bot** → create a bot → copy the **Token**
3. Enable all **Privileged Gateway Intents**:

   | Intent | Required |
   |--------|----------|
   | `MESSAGE CONTENT INTENT` | ✅ |
   | `SERVER MEMBERS INTENT` | ✅ |
   | `PRESENCE INTENT` | ✅ |

4. **OAuth2 → URL Generator** → select scopes:
   ```
   Scopes:      bot  +  applications.commands
   Permissions: Send Messages, Read Messages, Attach Files, Embed Links
   ```
5. Use the generated URL to invite the bot to your server

### 3 · Configure Environment

```bash
cp .env.example .env
```

```env
# .env
DISCORD_TOKEN=your_bot_token_here
CDN_API_KEY=your-super-secret-api-key
PORT=5000
ALLOWED_ORIGIN=https://yourwebsite.com   # or * for development
PROXY_ENABLED=true
```

### 4 · Run

```bash
# Option A — Run everything at once
python run.py

# Option B — Run separately
python bot.py          # terminal 1
python api_server.py   # terminal 2
```

```
╔══════════════════════════════════════════════╗
║  ✅  Discord CDN Bot is ONLINE               ║
║  🤖  Logged as: YourBot#0000                 ║
║  📦  Files in DB: 0                          ║
╚══════════════════════════════════════════════╝
```

---

## 🤖 Bot Commands

| Command | Description | Admin |
|---------|-------------|-------|
| `/help` | Show all commands & usage guide | — |
| `/setcdn` | Designate current channel as CDN storage | ✅ |
| `/get <id>` | Retrieve CDN link by File ID | — |
| `/info <id>` | Full file metadata + image preview | — |
| `/search [query]` | Search by name, type, category, tag | — |
| `/list [category]` | Browse recent uploads | — |
| `/category <id> <n>` | Assign a category to a file | — |
| `/tag <id> <tag>` | Add a tag to a file | — |
| `/rename <id> <n>` | Rename a file record | — |
| `/delete <id>` | Remove file from database | Owner/Admin |
| `/categories` | List all categories with file counts | — |
| `/stats` | Storage statistics & breakdown by type | — |
| `/export` | Download full database as JSON | ✅ |

---

## 📡 REST API

Base URL: `http://localhost:5000`

### Public Endpoints *(no auth required)*

```http
GET  /health                    → Server status + file count
GET  /api/file/:id              → Get single file by ID
GET  /api/files                 → List files (supports filters)
GET  /api/search?q=logo         → Search across all metadata
GET  /api/categories            → All categories with counts
GET  /api/stats                 → Storage statistics
GET  /api/proxy/:id             → Stream file content (CORS-safe)
```

### Protected Endpoints *(API key required)*

```http
POST   /api/upload-url          → Register an external URL
PATCH  /api/file/:id            → Update file metadata
DELETE /api/file/:id            → Remove file from database
```

Pass your API key via header:
```http
X-API-Key: your-secret-key
```

### Query Parameters for `/api/files`

| Param | Type | Example |
|-------|------|---------|
| `category` | string | `?category=website-assets` |
| `type` | string | `?type=Image` |
| `tag` | string | `?tag=logo` |
| `limit` | number | `?limit=20` (max 200) |
| `offset` | number | `?offset=40` |
| `sort` | string | `?sort=newest` / `oldest` / `name` |

### Example Responses

<details>
<summary><code>GET /api/file/A1B2C3D4</code></summary>

```json
{
  "success": true,
  "file": {
    "id": "A1B2C3D4",
    "name": "hero-banner.png",
    "url": "https://cdn.discordapp.com/attachments/...",
    "proxy_url": "/api/proxy/A1B2C3D4",
    "type": "Image",
    "size": 245760,
    "size_human": "240.00 KB",
    "category": "website-assets",
    "tags": ["hero", "banner", "homepage"],
    "uploaded_at": "2025-02-25 14:30:00 UTC",
    "uploader_name": "yourname#0000"
  }
}
```
</details>

<details>
<summary><code>GET /api/stats</code></summary>

```json
{
  "success": true,
  "stats": {
    "total_files": 142,
    "total_size": 52428800,
    "size_human": "50.00 MB",
    "by_type": {
      "Image": 89,
      "Document": 31,
      "Video": 12,
      "Audio": 10
    }
  }
}
```
</details>

---

## 💻 JavaScript SDK

Drop `cdn-sdk.js` into your project for a clean API wrapper.

### Setup

```html
<!-- Plain HTML -->
<script src="cdn-sdk.js"></script>
<script>
  const cdn = new DiscordCDN("http://localhost:5000");
</script>
```

```js
// React / Next.js
import DiscordCDN from "./cdn-sdk.js";
const cdn = new DiscordCDN(process.env.NEXT_PUBLIC_CDN_URL);
```

### Usage Examples

```js
// ── Get a file's direct CDN URL ──────────────────────────────
const url = await cdn.getUrl("A1B2C3D4");
// → "https://cdn.discordapp.com/attachments/..."

// ── Inject image into an element ────────────────────────────
await cdn.injectImage("A1B2C3D4", "#hero-banner");

// ── Proxy URL (CORS-safe, served through your API) ───────────
const proxyUrl = cdn.proxyUrl("A1B2C3D4");
// → "http://localhost:5000/api/proxy/A1B2C3D4"

// ── List files with filters ──────────────────────────────────
const { files, total } = await cdn.listFiles({
  category: "website-assets",
  type: "Image",
  limit: 20,
  sort: "newest"
});

// ── Search ───────────────────────────────────────────────────
const results = await cdn.search("logo");

// ── Auto-render an image gallery ─────────────────────────────
await cdn.renderGallery("#gallery-container", { category: "portfolio" });

// ── Register an external URL ─────────────────────────────────
const file = await cdn.registerUrl({
  url: "https://example.com/image.png",
  name: "my-image.png",
  category: "assets",
  tags: ["external", "imported"]
});
```

---

## 🔧 Configuration Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `DISCORD_TOKEN` | — | **Required.** Your bot token |
| `CDN_API_KEY` | `change-this-secret-key` | API key for write endpoints |
| `PORT` | `5000` | API server port |
| `HOST` | `0.0.0.0` | API server host |
| `ALLOWED_ORIGIN` | `*` | CORS allowed origin (set to your domain in production) |
| `PROXY_ENABLED` | `true` | Enable file streaming proxy |

---

## ⚠️ Important Notes

> **Discord link longevity** — CDN links remain valid as long as the original message exists in your storage channel. **Never delete messages from the CDN channel.**

> **Backup regularly** — Use `/export` or `GET /api/files?limit=200` to periodically save your file registry.

> **File size limits** — Discord allows 25 MB per upload for regular users, 500 MB with Nitro.

> **Production CORS** — Set `ALLOWED_ORIGIN=https://yourdomain.com` in your `.env` to restrict API access to your site only.

---

## 🗺️ Roadmap

- [ ] Web dashboard UI for file management
- [ ] Multi-server support
- [ ] Automatic backup to GitHub Gist
- [ ] File expiry & TTL system
- [ ] Webhook notifications on upload
- [ ] Docker support

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Discord Bot | `discord.py 2.3+` |
| REST API | `Flask 3.0` + `flask-cors` |
| Database | `JSON flat-file` (zero dependencies) |
| File Proxy | `requests` streaming |
| Frontend SDK | Vanilla JavaScript (zero dependencies) |

---

## 📜 License

This project is licensed under the **MIT License** — feel free to use it in personal and commercial projects.

---

<div align="center">

**Built with ❤️ and a lot of ☕**

If this project helped you, consider giving it a ⭐ on GitHub — it means a lot!

<img src="https://capsule-render.vercel.app/api?type=waving&color=5865F2&height=100&section=footer" width="100%" />

</div>
