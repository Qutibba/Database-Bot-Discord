"""
╔═══════════════════════════════════════════════════════════════╗
║           Discord CDN Bot - File Storage System               ║
║           Built with discord.py | Professional Edition        ║
╚═══════════════════════════════════════════════════════════════╝
"""

import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import datetime
import hashlib
import asyncio
import re
from pathlib import Path
from typing import Optional
import aiohttp

# ── Configuration ─────────────────────────────────────────────
TOKEN = "YOUR_TOKEN_HERE"  # Replace with your bot token
DATABASE_FILE = "storage_db.json"
BOT_PREFIX = "/"

# ── Color Palette ──────────────────────────────────────────────
class Colors:
    SUCCESS   = 0x2ECC71   # Green
    ERROR     = 0xE74C3C   # Red
    INFO      = 0x3498DB   # Blue
    WARNING   = 0xF39C12   # Orange
    PRIMARY   = 0x5865F2   # Discord Blurple
    DARK      = 0x2C2F33   # Dark
    GOLD      = 0xFFD700   # Gold

# ── Emojis ─────────────────────────────────────────────────────
class Emoji:
    UPLOAD    = "📤"
    DOWNLOAD  = "📥"
    LINK      = "🔗"
    IMAGE     = "🖼️"
    FILE      = "📁"
    VIDEO     = "🎬"
    AUDIO     = "🎵"
    DOC       = "📄"
    SUCCESS   = "✅"
    ERROR     = "❌"
    SEARCH    = "🔍"
    TRASH     = "🗑️"
    INFO      = "ℹ️"
    COPY      = "📋"
    LOCK      = "🔒"
    STAR      = "⭐"
    STATS     = "📊"
    CATEGORY  = "🗂️"
    TAG       = "🏷️"
    SHIELD    = "🛡️"

# ── File Type Detection ────────────────────────────────────────
def get_file_type(filename: str) -> tuple[str, str]:
    """Returns (type_name, emoji) for a given filename."""
    ext = Path(filename).suffix.lower()
    types = {
        # Images
        ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg', '.ico', '.tiff'):
            ("Image", Emoji.IMAGE),
        # Videos
        ('.mp4', '.mov', '.avi', '.mkv', '.webm', '.flv', '.wmv'):
            ("Video", Emoji.VIDEO),
        # Audio
        ('.mp3', '.wav', '.ogg', '.flac', '.aac', '.m4a'):
            ("Audio", Emoji.AUDIO),
        # Documents
        ('.pdf', '.doc', '.docx', '.txt', '.md', '.csv', '.xlsx', '.pptx'):
            ("Document", Emoji.DOC),
    }
    for extensions, info in types.items():
        if ext in extensions:
            return info
    return ("File", Emoji.FILE)

def generate_file_id(url: str, filename: str) -> str:
    """Generate a unique short ID for a file."""
    content = f"{url}{filename}{datetime.datetime.utcnow().isoformat()}"
    return hashlib.md5(content.encode()).hexdigest()[:8].upper()

# ── Database Manager ───────────────────────────────────────────
class Database:
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.data = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.filepath):
            with open(self.filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            "files": {},
            "categories": {},
            "stats": {"total_uploads": 0, "total_size": 0},
            "config": {"cdn_channel": None, "log_channel": None}
        }

    def save(self):
        with open(self.filepath, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def add_file(self, file_id: str, metadata: dict):
        self.data["files"][file_id] = metadata
        self.data["stats"]["total_uploads"] += 1
        self.data["stats"]["total_size"] += metadata.get("size", 0)
        self.save()

    def get_file(self, file_id: str) -> Optional[dict]:
        return self.data["files"].get(file_id)

    def delete_file(self, file_id: str) -> bool:
        if file_id in self.data["files"]:
            size = self.data["files"][file_id].get("size", 0)
            self.data["stats"]["total_size"] -= size
            del self.data["files"][file_id]
            self.save()
            return True
        return False

    def search_files(self, query: str = None, category: str = None,
                     file_type: str = None, uploader_id: int = None) -> list:
        results = []
        for fid, meta in self.data["files"].items():
            match = True
            if query and query.lower() not in meta.get("original_name", "").lower():
                match = False
            if category and meta.get("category", "").lower() != category.lower():
                match = False
            if file_type and meta.get("file_type", "").lower() != file_type.lower():
                match = False
            if uploader_id and meta.get("uploader_id") != uploader_id:
                match = False
            if match:
                results.append({"id": fid, **meta})
        return sorted(results, key=lambda x: x.get("uploaded_at", ""), reverse=True)

    def get_stats(self) -> dict:
        return self.data["stats"]

    def set_config(self, key: str, value):
        self.data["config"][key] = value
        self.save()

    def get_config(self, key: str):
        return self.data["config"].get(key)

    def list_categories(self) -> list:
        cats = set()
        for meta in self.data["files"].values():
            cat = meta.get("category")
            if cat:
                cats.add(cat)
        return sorted(list(cats))

    def add_tag(self, file_id: str, tag: str) -> bool:
        if file_id in self.data["files"]:
            tags = self.data["files"][file_id].get("tags", [])
            if tag not in tags:
                tags.append(tag)
                self.data["files"][file_id]["tags"] = tags
                self.save()
            return True
        return False

    def count_files(self) -> int:
        return len(self.data["files"])

# ── Bot Setup ──────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
intents.messages = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)
db = Database(DATABASE_FILE)
tree = bot.tree

# ── Helper: Build File Embed ───────────────────────────────────
def build_file_embed(file_id: str, meta: dict, title_prefix: str = "") -> discord.Embed:
    file_type, emoji = get_file_type(meta.get("original_name", ""))
    color = Colors.SUCCESS

    embed = discord.Embed(
        title=f"{emoji} {title_prefix}{meta.get('original_name', 'Unknown File')}",
        color=color,
        timestamp=datetime.datetime.utcnow()
    )

    embed.add_field(
        name=f"{Emoji.LINK} Direct Link",
        value=f"```{meta['url']}```",
        inline=False
    )
    embed.add_field(name=f"{Emoji.TAG} File ID", value=f"`{file_id}`", inline=True)
    embed.add_field(name=f"{Emoji.FILE} Type", value=f"`{meta.get('file_type', 'Unknown')}`", inline=True)

    size = meta.get("size", 0)
    if size > 0:
        if size >= 1_048_576:
            size_str = f"{size / 1_048_576:.2f} MB"
        elif size >= 1024:
            size_str = f"{size / 1024:.2f} KB"
        else:
            size_str = f"{size} B"
        embed.add_field(name="📏 Size", value=f"`{size_str}`", inline=True)

    if meta.get("category"):
        embed.add_field(name=f"{Emoji.CATEGORY} Category", value=f"`{meta['category']}`", inline=True)

    if meta.get("tags"):
        tags_str = " ".join([f"`{t}`" for t in meta["tags"]])
        embed.add_field(name=f"{Emoji.TAG} Tags", value=tags_str, inline=True)

    embed.add_field(name="👤 Uploaded by", value=f"<@{meta.get('uploader_id', 0)}>", inline=True)
    embed.add_field(name="📅 Uploaded at", value=f"`{meta.get('uploaded_at', 'Unknown')}`", inline=True)

    if meta.get("file_type") == "Image":
        embed.set_image(url=meta["url"])

    embed.set_footer(text="Discord CDN Bot • File Storage System", icon_url=bot.user.avatar.url if bot.user.avatar else None)
    return embed

# ── Event: Bot Ready ───────────────────────────────────────────
@bot.event
async def on_ready():
    print(f"""
╔══════════════════════════════════════════╗
║  ✅  Discord CDN Bot is ONLINE           ║
║  🤖  Logged as: {bot.user.name:<24}║
║  🆔  ID: {str(bot.user.id):<31}║
║  📦  Files in DB: {db.count_files():<22}║
╚══════════════════════════════════════════╝
    """)
    await tree.sync()
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name=f"📁 {db.count_files()} files stored | /help"
        )
    )

# ── Event: Auto-Capture Attachments ───────────────────────────
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    cdn_channel_id = db.get_config("cdn_channel")
    if cdn_channel_id and message.channel.id != cdn_channel_id:
        await bot.process_commands(message)
        return

    if message.attachments:
        results = []
        for attachment in message.attachments:
            file_id = generate_file_id(attachment.url, attachment.filename)
            file_type, emoji = get_file_type(attachment.filename)
            metadata = {
                "url": attachment.url,
                "proxy_url": attachment.proxy_url,
                "original_name": attachment.filename,
                "file_type": file_type,
                "size": attachment.size,
                "uploader_id": message.author.id,
                "uploader_name": str(message.author),
                "uploaded_at": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "channel_id": message.channel.id,
                "message_id": message.id,
                "guild_id": message.guild.id if message.guild else None,
                "category": None,
                "tags": [],
                "description": message.content if message.content else None
            }
            db.add_file(file_id, metadata)
            results.append((file_id, attachment.filename, attachment.url, file_type, emoji, attachment.size))

        if results:
            if len(results) == 1:
                fid, fname, url, ftype, femoji, fsize = results[0]
                embed = discord.Embed(
                    title=f"{Emoji.SUCCESS} File Stored Successfully!",
                    description=f"{femoji} **{fname}** has been saved to the CDN database.",
                    color=Colors.SUCCESS,
                    timestamp=datetime.datetime.utcnow()
                )
                embed.add_field(name=f"{Emoji.TAG} File ID", value=f"`{fid}`", inline=True)
                embed.add_field(name=f"{Emoji.FILE} Type", value=f"`{ftype}`", inline=True)
                size_str = f"{fsize/1024:.1f} KB" if fsize >= 1024 else f"{fsize} B"
                embed.add_field(name="📏 Size", value=f"`{size_str}`", inline=True)
                embed.add_field(name=f"{Emoji.LINK} CDN Link", value=f"```{url}```", inline=False)
                embed.add_field(
                    name="💡 Quick Commands",
                    value=f"`/get {fid}` • `/tag {fid} <tag>` • `/category {fid} <cat>`",
                    inline=False
                )
                if ftype == "Image":
                    embed.set_image(url=url)
                embed.set_footer(
                    text=f"Uploaded by {message.author.display_name} • Discord CDN",
                    icon_url=message.author.display_avatar.url
                )
                embed.set_author(
                    name="📦 Discord CDN Storage",
                    icon_url=bot.user.avatar.url if bot.user.avatar else None
                )
            else:
                embed = discord.Embed(
                    title=f"{Emoji.SUCCESS} {len(results)} Files Stored!",
                    description=f"Successfully saved **{len(results)} files** to the CDN database.",
                    color=Colors.SUCCESS,
                    timestamp=datetime.datetime.utcnow()
                )
                for fid, fname, url, ftype, femoji, fsize in results:
                    size_str = f"{fsize/1024:.1f} KB" if fsize >= 1024 else f"{fsize} B"
                    embed.add_field(
                        name=f"{femoji} {fname}",
                        value=f"ID: `{fid}` | Size: `{size_str}`\n[{Emoji.LINK} Direct Link]({url})",
                        inline=False
                    )
                embed.set_footer(text=f"Uploaded by {message.author.display_name} • Discord CDN")

            await message.reply(embed=embed, mention_author=False)

            # Update presence
            await bot.change_presence(
                activity=discord.Activity(
                    type=discord.ActivityType.watching,
                    name=f"📁 {db.count_files()} files stored | /help"
                )
            )

    await bot.process_commands(message)

# ═══════════════════════════════════════════════════════════════
#  SLASH COMMANDS
# ═══════════════════════════════════════════════════════════════

# ── /get ───────────────────────────────────────────────────────
@tree.command(name="get", description="🔗 Get the CDN link for a stored file")
@app_commands.describe(file_id="The unique File ID (e.g. A1B2C3D4)")
async def get_file(interaction: discord.Interaction, file_id: str):
    await interaction.response.defer()
    meta = db.get_file(file_id.upper())
    if not meta:
        embed = discord.Embed(
            title=f"{Emoji.ERROR} File Not Found",
            description=f"No file found with ID `{file_id.upper()}`.\nUse `/search` to find files.",
            color=Colors.ERROR
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return

    embed = build_file_embed(file_id.upper(), meta, title_prefix="")
    embed.set_author(
        name=f"{Emoji.DOWNLOAD} File Retrieved",
        icon_url=interaction.user.display_avatar.url
    )
    await interaction.followup.send(embed=embed)

# ── /search ────────────────────────────────────────────────────
@tree.command(name="search", description="🔍 Search for files in the CDN database")
@app_commands.describe(
    query="Search by filename",
    category="Filter by category",
    file_type="Filter by type (Image, Video, Audio, Document, File)",
    my_files="Show only your uploads"
)
async def search_files(
    interaction: discord.Interaction,
    query: Optional[str] = None,
    category: Optional[str] = None,
    file_type: Optional[str] = None,
    my_files: Optional[bool] = False
):
    await interaction.response.defer()
    uploader_id = interaction.user.id if my_files else None
    results = db.search_files(query, category, file_type, uploader_id)

    if not results:
        embed = discord.Embed(
            title=f"{Emoji.SEARCH} No Files Found",
            description="No files matched your search criteria.\nTry different filters or upload some files!",
            color=Colors.WARNING
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return

    # Paginate (show max 10)
    total = len(results)
    results = results[:10]

    embed = discord.Embed(
        title=f"{Emoji.SEARCH} Search Results",
        description=f"Found **{total}** file(s)" + (f" • Showing first 10" if total > 10 else ""),
        color=Colors.PRIMARY,
        timestamp=datetime.datetime.utcnow()
    )

    for meta in results:
        fid = meta["id"]
        _, femoji = get_file_type(meta.get("original_name", ""))
        size = meta.get("size", 0)
        size_str = f"{size/1024:.1f}KB" if size >= 1024 else f"{size}B"
        cat = f" • 🗂️ {meta['category']}" if meta.get("category") else ""
        embed.add_field(
            name=f"{femoji} {meta.get('original_name', 'Unknown')}",
            value=f"ID: `{fid}` | Size: `{size_str}`{cat}\n[{Emoji.LINK} Get Link]({meta['url']})",
            inline=False
        )

    embed.set_footer(text=f"Discord CDN • Use /get <ID> to retrieve a file")
    await interaction.followup.send(embed=embed)

# ── /delete ────────────────────────────────────────────────────
@tree.command(name="delete", description="🗑️ Delete a file record from the database")
@app_commands.describe(file_id="The File ID to delete")
async def delete_file(interaction: discord.Interaction, file_id: str):
    await interaction.response.defer(ephemeral=True)
    meta = db.get_file(file_id.upper())
    if not meta:
        embed = discord.Embed(
            title=f"{Emoji.ERROR} File Not Found",
            description=f"No file found with ID `{file_id.upper()}`.",
            color=Colors.ERROR
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return

    # Check ownership or admin
    is_admin = interaction.user.guild_permissions.administrator if interaction.guild else False
    if meta.get("uploader_id") != interaction.user.id and not is_admin:
        embed = discord.Embed(
            title=f"{Emoji.LOCK} Permission Denied",
            description="You can only delete files you uploaded, unless you're an admin.",
            color=Colors.ERROR
        )
        await interaction.followup.send(embed=embed, ephemeral=True)
        return

    filename = meta.get("original_name", "Unknown")
    db.delete_file(file_id.upper())

    embed = discord.Embed(
        title=f"{Emoji.TRASH} File Deleted",
        description=f"**{filename}** (`{file_id.upper()}`) has been removed from the database.\n⚠️ Note: The original Discord file may still be accessible via its URL.",
        color=Colors.WARNING,
        timestamp=datetime.datetime.utcnow()
    )
    await interaction.followup.send(embed=embed, ephemeral=True)

# ── /category ─────────────────────────────────────────────────
@tree.command(name="category", description="🗂️ Set a category for a stored file")
@app_commands.describe(file_id="The File ID", category="Category name (e.g. 'website', 'assets', 'docs')")
async def set_category(interaction: discord.Interaction, file_id: str, category: str):
    await interaction.response.defer(ephemeral=True)
    meta = db.get_file(file_id.upper())
    if not meta:
        embed = discord.Embed(title=f"{Emoji.ERROR} File Not Found", color=Colors.ERROR,
                              description=f"No file with ID `{file_id.upper()}`.")
        await interaction.followup.send(embed=embed, ephemeral=True)
        return

    db.data["files"][file_id.upper()]["category"] = category
    db.save()
    embed = discord.Embed(
        title=f"{Emoji.SUCCESS} Category Set",
        description=f"File `{file_id.upper()}` is now categorized as **{category}**.",
        color=Colors.SUCCESS
    )
    await interaction.followup.send(embed=embed, ephemeral=True)

# ── /tag ──────────────────────────────────────────────────────
@tree.command(name="tag", description="🏷️ Add a tag to a stored file")
@app_commands.describe(file_id="The File ID", tag="Tag to add (e.g. 'logo', 'banner', 'profile')")
async def add_tag(interaction: discord.Interaction, file_id: str, tag: str):
    await interaction.response.defer(ephemeral=True)
    success = db.add_tag(file_id.upper(), tag.lower())
    if success:
        embed = discord.Embed(
            title=f"{Emoji.SUCCESS} Tag Added",
            description=f"Tag `{tag.lower()}` added to file `{file_id.upper()}`.",
            color=Colors.SUCCESS
        )
    else:
        embed = discord.Embed(title=f"{Emoji.ERROR} File Not Found", color=Colors.ERROR,
                              description=f"No file with ID `{file_id.upper()}`.")
    await interaction.followup.send(embed=embed, ephemeral=True)

# ── /stats ─────────────────────────────────────────────────────
@tree.command(name="stats", description="📊 View CDN storage statistics")
async def stats(interaction: discord.Interaction):
    await interaction.response.defer()
    s = db.get_stats()
    total_files = db.count_files()
    total_size = s.get("total_size", 0)
    categories = db.list_categories()

    if total_size >= 1_048_576:
        size_str = f"{total_size / 1_048_576:.2f} MB"
    elif total_size >= 1024:
        size_str = f"{total_size / 1024:.2f} KB"
    else:
        size_str = f"{total_size} B"

    # Count by type
    type_counts = {}
    for meta in db.data["files"].values():
        ft = meta.get("file_type", "Unknown")
        type_counts[ft] = type_counts.get(ft, 0) + 1

    embed = discord.Embed(
        title=f"{Emoji.STATS} CDN Storage Statistics",
        color=Colors.PRIMARY,
        timestamp=datetime.datetime.utcnow()
    )
    embed.add_field(name="📦 Total Files", value=f"`{total_files}`", inline=True)
    embed.add_field(name="💾 Total Size", value=f"`{size_str}`", inline=True)
    embed.add_field(name="🗂️ Categories", value=f"`{len(categories)}`", inline=True)

    if type_counts:
        type_lines = []
        emojis_map = {"Image": Emoji.IMAGE, "Video": Emoji.VIDEO, "Audio": Emoji.AUDIO,
                      "Document": Emoji.DOC, "File": Emoji.FILE}
        for ft, count in sorted(type_counts.items(), key=lambda x: -x[1]):
            em = emojis_map.get(ft, Emoji.FILE)
            type_lines.append(f"{em} **{ft}**: `{count}`")
        embed.add_field(name="📂 Files by Type", value="\n".join(type_lines), inline=False)

    if categories:
        embed.add_field(
            name="🗂️ Categories",
            value="\n".join([f"• `{c}`" for c in categories[:10]]),
            inline=False
        )

    embed.set_footer(text="Discord CDN Bot • Storage System")
    await interaction.followup.send(embed=embed)

# ── /list ──────────────────────────────────────────────────────
@tree.command(name="list", description="📋 List all stored files (last 15)")
@app_commands.describe(category="Filter by category (optional)")
async def list_files(interaction: discord.Interaction, category: Optional[str] = None):
    await interaction.response.defer()
    results = db.search_files(category=category)

    if not results:
        msg = f"No files found in category `{category}`." if category else "No files stored yet. Upload some files!"
        embed = discord.Embed(title=f"{Emoji.INFO} No Files", description=msg, color=Colors.INFO)
        await interaction.followup.send(embed=embed)
        return

    results = results[:15]
    embed = discord.Embed(
        title=f"{Emoji.FILE} Stored Files" + (f" • {category}" if category else ""),
        description=f"Showing last **{len(results)}** files",
        color=Colors.PRIMARY,
        timestamp=datetime.datetime.utcnow()
    )

    for meta in results:
        fid = meta["id"]
        _, femoji = get_file_type(meta.get("original_name", ""))
        size = meta.get("size", 0)
        size_str = f"{size/1024:.1f}KB" if size >= 1024 else f"{size}B"
        embed.add_field(
            name=f"{femoji} {meta.get('original_name', 'Unknown')[:40]}",
            value=f"ID: `{fid}` • `{size_str}` • <@{meta.get('uploader_id',0)}>",
            inline=False
        )

    embed.set_footer(text="Use /get <ID> to retrieve • /search to filter")
    await interaction.followup.send(embed=embed)

# ── /categories ────────────────────────────────────────────────
@tree.command(name="categories", description="🗂️ List all available categories")
async def list_categories(interaction: discord.Interaction):
    await interaction.response.defer()
    cats = db.list_categories()

    if not cats:
        embed = discord.Embed(
            title=f"{Emoji.CATEGORY} No Categories",
            description="No categories set yet. Use `/category <file_id> <name>` to create one.",
            color=Colors.INFO
        )
        await interaction.followup.send(embed=embed)
        return

    # Count files per category
    cat_counts = {}
    for meta in db.data["files"].values():
        c = meta.get("category")
        if c:
            cat_counts[c] = cat_counts.get(c, 0) + 1

    embed = discord.Embed(
        title=f"{Emoji.CATEGORY} File Categories",
        description=f"**{len(cats)}** categories available",
        color=Colors.PRIMARY
    )
    for cat in cats:
        count = cat_counts.get(cat, 0)
        embed.add_field(
            name=f"🗂️ {cat}",
            value=f"`{count}` file(s) • `/list {cat}`",
            inline=True
        )
    await interaction.followup.send(embed=embed)

# ── /setcdn ────────────────────────────────────────────────────
@tree.command(name="setcdn", description="⚙️ Set this channel as the CDN storage channel (Admin)")
async def set_cdn_channel(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        embed = discord.Embed(title=f"{Emoji.LOCK} Admin Only", color=Colors.ERROR,
                              description="Only administrators can configure the CDN channel.")
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    db.set_config("cdn_channel", interaction.channel.id)
    embed = discord.Embed(
        title=f"{Emoji.SUCCESS} CDN Channel Set",
        description=f"This channel ({interaction.channel.mention}) is now the **CDN storage channel**.\nAll files uploaded here will be automatically captured.",
        color=Colors.SUCCESS
    )
    embed.add_field(
        name="💡 How it works",
        value="1. Upload files to this channel\n2. Bot auto-captures and stores links\n3. Use `/get <ID>` to retrieve links",
        inline=False
    )
    await interaction.response.send_message(embed=embed)

# ── /info ──────────────────────────────────────────────────────
@tree.command(name="info", description="ℹ️ Detailed info about a stored file")
@app_commands.describe(file_id="The File ID")
async def file_info(interaction: discord.Interaction, file_id: str):
    await interaction.response.defer()
    meta = db.get_file(file_id.upper())
    if not meta:
        embed = discord.Embed(title=f"{Emoji.ERROR} File Not Found", color=Colors.ERROR)
        await interaction.followup.send(embed=embed, ephemeral=True)
        return

    embed = build_file_embed(file_id.upper(), meta)
    embed.set_author(name=f"{Emoji.INFO} File Information")

    # Add message link
    if all(k in meta for k in ["guild_id", "channel_id", "message_id"]):
        msg_link = f"https://discord.com/channels/{meta['guild_id']}/{meta['channel_id']}/{meta['message_id']}"
        embed.add_field(name="💬 Source Message", value=f"[Jump to Message]({msg_link})", inline=True)

    if meta.get("description"):
        embed.add_field(name="📝 Description", value=meta["description"][:200], inline=False)

    await interaction.followup.send(embed=embed)

# ── /rename ────────────────────────────────────────────────────
@tree.command(name="rename", description="✏️ Rename a stored file record")
@app_commands.describe(file_id="The File ID", new_name="New display name for the file")
async def rename_file(interaction: discord.Interaction, file_id: str, new_name: str):
    await interaction.response.defer(ephemeral=True)
    meta = db.get_file(file_id.upper())
    if not meta:
        await interaction.followup.send(embed=discord.Embed(
            title=f"{Emoji.ERROR} Not Found", color=Colors.ERROR), ephemeral=True)
        return

    is_admin = interaction.user.guild_permissions.administrator if interaction.guild else False
    if meta.get("uploader_id") != interaction.user.id and not is_admin:
        await interaction.followup.send(embed=discord.Embed(
            title=f"{Emoji.LOCK} No Permission", color=Colors.ERROR), ephemeral=True)
        return

    old_name = meta.get("original_name", "Unknown")
    db.data["files"][file_id.upper()]["original_name"] = new_name
    db.save()
    embed = discord.Embed(
        title=f"{Emoji.SUCCESS} File Renamed",
        description=f"`{old_name}` → **{new_name}**\nID: `{file_id.upper()}`",
        color=Colors.SUCCESS
    )
    await interaction.followup.send(embed=embed, ephemeral=True)

# ── /export ────────────────────────────────────────────────────
@tree.command(name="export", description="📤 Export all CDN links as JSON (Admin)")
async def export_links(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        embed = discord.Embed(title=f"{Emoji.LOCK} Admin Only", color=Colors.ERROR)
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    export_data = []
    for fid, meta in db.data["files"].items():
        export_data.append({
            "id": fid,
            "name": meta.get("original_name"),
            "url": meta.get("url"),
            "type": meta.get("file_type"),
            "category": meta.get("category"),
            "tags": meta.get("tags", []),
            "uploaded_at": meta.get("uploaded_at"),
            "size": meta.get("size")
        })

    json_str = json.dumps(export_data, indent=2, ensure_ascii=False)
    filename = f"cdn_export_{datetime.datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"

    with open(filename, 'w', encoding='utf-8') as f:
        f.write(json_str)

    embed = discord.Embed(
        title=f"{Emoji.UPLOAD} CDN Export Ready",
        description=f"Exported **{len(export_data)}** files to JSON.",
        color=Colors.SUCCESS
    )
    await interaction.followup.send(embed=embed, file=discord.File(filename), ephemeral=True)
    os.remove(filename)

# ── /help ──────────────────────────────────────────────────────
@tree.command(name="help", description="📖 Show all available commands")
async def help_command(interaction: discord.Interaction):
    embed = discord.Embed(
        title=f"📖 Discord CDN Bot — Command Reference",
        description=(
            "Transform your Discord server into a **professional CDN file storage system**.\n"
            "Upload files to the designated channel and get instant CDN links!\n\u200b"
        ),
        color=Colors.PRIMARY,
        timestamp=datetime.datetime.utcnow()
    )

    embed.add_field(
        name="🔗 File Retrieval",
        value=(
            "`/get <id>` — Get CDN link by file ID\n"
            "`/info <id>` — Full file details & metadata\n"
            "`/search [query] [type] [category]` — Search files\n"
            "`/list [category]` — List recent files"
        ),
        inline=False
    )

    embed.add_field(
        name="🏷️ Organization",
        value=(
            "`/category <id> <name>` — Set file category\n"
            "`/tag <id> <tag>` — Add tag to file\n"
            "`/rename <id> <name>` — Rename file record\n"
            "`/categories` — View all categories"
        ),
        inline=False
    )

    embed.add_field(
        name="🗑️ Management",
        value=(
            "`/delete <id>` — Remove file from database\n"
            "`/stats` — Storage statistics\n"
            "`/export` — Export all links as JSON *(Admin)*\n"
            "`/setcdn` — Set CDN capture channel *(Admin)*"
        ),
        inline=False
    )

    embed.add_field(
        name="⚡ Quick Start",
        value=(
            "1. Use `/setcdn` in a private channel\n"
            "2. Upload any file — bot captures the link\n"
            "3. Use `/get <ID>` to retrieve the CDN link\n"
            "4. Organize with `/category` and `/tag`"
        ),
        inline=False
    )

    embed.add_field(
        name="📎 Supported File Types",
        value=f"{Emoji.IMAGE} Images • {Emoji.VIDEO} Videos • {Emoji.AUDIO} Audio • {Emoji.DOC} Documents • {Emoji.FILE} Any File",
        inline=False
    )

    embed.set_thumbnail(url=bot.user.avatar.url if bot.user.avatar else None)
    embed.set_footer(text="Discord CDN Bot • Professional File Storage System")
    await interaction.response.send_message(embed=embed)

# ── Run ────────────────────────────────────────────────────────
if __name__ == "__main__":
    bot.run(TOKEN)
