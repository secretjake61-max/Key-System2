# bot.py (Ultimate Key System - Multi-Delete)

import discord
from discord import app_commands
from discord.ext import commands
import aiohttp
import json
import random
import string
import time
import os
import re
import traceback
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import quote

# ==========================================
# CONFIGURATION
# ==========================================
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
GUILD_ID = int(os.environ.get("GUILD_ID", 1491719058951901315))
FIREBASE_URL = "https://keygen-e2306-default-rtdb.firebaseio.com"
PORT = int(os.environ.get("PORT", 8080))
LOG_CHANNEL_ID = int(os.environ.get("LOG_CHANNEL_ID", 0))

# ==========================================
# DUMMY WEB SERVER
# ==========================================
class WebServer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

    def do_POST(self):
        if self.path == "/logkey":
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            try:
                data = json.loads(post_data)
                import asyncio
                asyncio.run_coroutine_threadsafe(send_webhook_log(data), bot.loop)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK")
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404)
            self.end_headers()

def run_server():
    server = HTTPServer(('0.0.0.0', PORT), WebServer)
    server.serve_forever()

# ==========================================
# BOT SETUP
# ==========================================
class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        try:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            print(f"[*] ✅ Synced {len(synced)} commands to GUILD {GUILD_ID} instantly!")
        except Exception as e:
            print(f"[!] Sync error: {e}")
            traceback.print_exc()

bot = MyBot()

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")

async def send_webhook_log(data):
    if LOG_CHANNEL_ID == 0:
        return
    try:
        channel = bot.get_channel(LOG_CHANNEL_ID)
        if channel:
            embed = discord.Embed(title="🔑 Key Logged", color=0x2b2d31, timestamp=discord.utils.utcnow())
            embed.add_field(name="Key", value=f"`{data.get('key', 'Unknown')}`", inline=False)
            embed.add_field(name="Roblox User", value=f"`{data.get('roblox_user', 'Unknown')}`", inline=True)
            await channel.send(embed=embed)
    except Exception as e:
        print(f"[!] Failed to send webhook log: {e}")

# ==========================================
# HELPERS & HTTP
# ==========================================
def parse_duration(duration_str):
    matches = re.findall(r'(\d+)([smhdw])', duration_str.lower())
    if not matches: return None
    total_seconds = 0
    for amount, unit in matches:
        amount = int(amount)
        if unit == 's': total_seconds += amount
        elif unit == 'm': total_seconds += amount * 60
        elif unit == 'h': total_seconds += amount * 3600
        elif unit == 'd': total_seconds += amount * 86400
        elif unit == 'w': total_seconds += amount * 604800
    return total_seconds

async def fetch_firebase_keys():
    cache_buster = int(time.time() * 1000)
    url = f"{FIREBASE_URL}/keys.json?t={cache_buster}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status == 200:
                text = await response.text()
                return json.loads(text) if text and text != "null" else {}
            return {}

async def put_firebase_key(key, data):
    async with aiohttp.ClientSession() as session:
        async with session.put(f"{FIREBASE_URL}/keys/{quote(key, safe='')}.json", json=data) as response:
            return response.status in [200, 201]

async def delete_firebase_key(key):
    safe_key = quote(key, safe="")
    url = f"{FIREBASE_URL}/keys/{safe_key}.json"
    async with aiohttp.ClientSession() as session:
        async with session.delete(url) as resp:
            body = await resp.text()
            print(f"[DEL] DELETE {url} -> {resp.status} body={body!r}")
            return resp.status in (200, 201, 204), f"HTTP {resp.status}"

# ==========================================
# PAGINATION & MANAGEMENT VIEW
# ==========================================
class KeyLogsView(discord.ui.View):
    def __init__(self, keys, pages, message=None):
        super().__init__(timeout=300)
        self.keys = keys
        self.pages = pages
        self.current_page = 0
        self.message: discord.Message | None = message
        self.update_buttons()

    def update_buttons(self):
        self.first_page.disabled = self.current_page == 0
        self.prev_page.disabled = self.current_page == 0
        self.next_page.disabled = self.current_page >= self.pages - 1
        self.last_page.disabled = self.current_page >= self.pages - 1

    def generate_embed(self):
        start_index = self.current_page * 20
        end_index = start_index + 20
        current_keys = self.keys[start_index:end_index]
        current_time = int(time.time())

        embed = discord.Embed(
            title="📊 Lamuerte Key Database",
            description=f"Showing page **{self.current_page + 1}** of **{self.pages}**\n*Use the Delete Button and enter the # Number to remove a key.*",
            color=0x2b2d31,
            timestamp=discord.utils.utcnow()
        )

        if not self.keys:
            embed.add_field(name="Empty", value="*No keys in the database.*", inline=False)
            return embed

        for idx, (k, v) in enumerate(current_keys):
            if not isinstance(v, dict): continue
            key_number = start_index + idx + 1

            expires = v.get("expires", 0)
            hwids = v.get("hwids", [])
            max_dev = v.get("max_devices", 1)
            gen_by = v.get("generated_by", "Unknown")

            status = "🟢 Active" if current_time <= expires and len(hwids) < max_dev else ("🔴 Expired" if current_time > expires else "🟡 Maxed")
            time_str = f"<t:{expires}:R>" if expires else "Unknown"

            user_list = []
            for entry in hwids:
                if isinstance(entry, dict): user_list.append(f"`{entry.get('username', 'Unknown')}`")
                else: user_list.append(f"`{entry}`")
            users_display = ", ".join(user_list) if user_list else "*None*"

            embed.add_field(
                name=f"#{key_number} | `{k}`",
                value=f"**Status:** {status} | **Expires:** {time_str}\n**Devices:** `{len(hwids)}/{max_dev}` | **By:** {gen_by}\n**Users:** {users_display}",
                inline=False
            )
        return embed

    async def refresh_data(self):
        new_keys = await fetch_firebase_keys()
        if not new_keys:
            self.keys = []
            self.pages = 1
            self.current_page = 0
            self.update_buttons()
            return True
        sorted_keys = sorted(
            new_keys.items(),
            key=lambda x: x[1].get("expires", 0) if isinstance(x[1], dict) else 0,
            reverse=True
        )
        self.keys = sorted_keys
        self.pages = max(1, (len(sorted_keys) + 19) // 20)
        if self.current_page >= self.pages:
            self.current_page = max(0, self.pages - 1)
        self.update_buttons()
        return True

    @discord.ui.button(label="⏪ First", style=discord.ButtonStyle.secondary)
    async def first_page(self, interaction, button):
        self.current_page = 0; self.update_buttons()
        await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="◀️ Prev", style=discord.ButtonStyle.primary)
    async def prev_page(self, interaction, button):
        if self.current_page > 0:
            self.current_page -= 1; self.update_buttons()
            await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="Next ▶️", style=discord.ButtonStyle.primary)
    async def next_page(self, interaction, button):
        if self.current_page < self.pages - 1:
            self.current_page += 1; self.update_buttons()
            await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="Last ⏩", style=discord.ButtonStyle.secondary)
    async def last_page(self, interaction, button):
        self.current_page = self.pages - 1; self.update_buttons()
        await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="🔄 Refresh", style=discord.ButtonStyle.success, row=1)
    async def refresh_logs(self, interaction, button):
        await interaction.response.defer()
        await self.refresh_data()
        await interaction.edit_original_response(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="🗑️ Delete Key", style=discord.ButtonStyle.danger, row=1)
    async def delete_key_btn(self, interaction, button):
        await interaction.response.send_modal(DeleteKeyModal(self, self.message or interaction.message))

    @discord.ui.button(label="💥 Multi Delete", style=discord.ButtonStyle.danger, row=1)
    async def multi_delete_btn(self, interaction, button):
        await interaction.response.send_modal(MultiDeleteModal(self, self.message or interaction.message))

class DeleteKeyModal(discord.ui.Modal, title="Delete Key by Number"):
    number_input = discord.ui.TextInput(
        label="Key # (e.g. 1, 2, 3)",
        placeholder="Enter the # number seen in the list",
        required=True
    )

    def __init__(self, parent_view: KeyLogsView, message: discord.Message):
        super().__init__()
        self.parent_view = parent_view
        self.message = message

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        try:
            key_num = int(self.number_input.value.strip())
            if key_num < 1 or key_num > len(self.parent_view.keys):
                raise ValueError
        except (ValueError, IndexError):
            await interaction.followup.send("❌ Invalid number. Type a # from the list.", ephemeral=True)
            return

        idx = key_num - 1
        key_to_delete, _ = self.parent_view.keys[idx]

        ok, reason = await delete_firebase_key(key_to_delete)
        if not ok:
            await interaction.followup.send(
                f"❌ Delete FAILED for `{key_to_delete}`\n**reason:** {reason}",
                ephemeral=True
            )
            return

        self.parent_view.keys.pop(idx)
        self.parent_view.pages = max(1, (len(self.parent_view.keys) + 19) // 20)
        if self.parent_view.current_page >= self.parent_view.pages:
            self.parent_view.current_page = max(0, self.parent_view.pages - 1)
        self.parent_view.update_buttons()

        try:
            await self.message.edit(embed=self.parent_view.generate_embed(), view=self.parent_view)
        except discord.NotFound:
            pass

        await interaction.followup.send(
            f"✅ Deleted #{key_num} → `{key_to_delete}` ({reason})",
            ephemeral=True
        )

class MultiDeleteModal(discord.ui.Modal, title="Multi Delete Keys"):
    numbers_input = discord.ui.TextInput(
        label="Key #s (e.g. 1, 3, 5 or 1-5)",
        placeholder="Enter the numbers to delete",
        required=True
    )

    def __init__(self, parent_view: KeyLogsView, message: discord.Message):
        super().__init__()
        self.parent_view = parent_view
        self.message = message

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        text = self.numbers_input.value.strip()
        if not text:
            return await interaction.followup.send("❌ Invalid input.", ephemeral=True)

        indices = set()
        for part in text.split(","):
            part = part.strip()
            if "-" in part:
                try:
                    start, end = map(int, part.split("-"))
                    for i in range(start, end + 1):
                        if 1 <= i <= len(self.parent_view.keys): indices.add(i - 1)
                except ValueError: pass
            else:
                try:
                    i = int(part)
                    if 1 <= i <= len(self.parent_view.keys): indices.add(i - 1)
                except ValueError: pass

        if not indices:
            return await interaction.followup.send("❌ No valid numbers found.", ephemeral=True)

        sorted_indices = sorted(list(indices), reverse=True)
        deleted_keys = []
        failed = 0

        for idx in sorted_indices:
            key_to_delete = self.parent_view.keys[idx][0]
            ok, reason = await delete_firebase_key(key_to_delete)
            if ok:
                self.parent_view.keys.pop(idx)
                deleted_keys.append(key_to_delete)
            else:
                failed += 1

        self.parent_view.pages = max(1, (len(self.parent_view.keys) + 19) // 20)
        if self.parent_view.current_page >= self.parent_view.pages:
            self.parent_view.current_page = max(0, self.parent_view.pages - 1)
        self.parent_view.update_buttons()

        try:
            await self.message.edit(embed=self.parent_view.generate_embed(), view=self.parent_view)
        except discord.NotFound:
            pass

        msg = f"✅ Deleted {len(deleted_keys)} key(s)."
        if failed: msg += f" ❌ Failed to delete {failed} key(s)."
        await interaction.followup.send(msg, ephemeral=True)

# ==========================================
# COMMANDS
# ==========================================
@bot.tree.command(name="genkey", description="Generate a new Lamuerte Key")
@app_commands.describe(devices="Max devices", preset="Duration preset", custom_time="e.g. 1h, 30m")
@app_commands.choices(preset=[
    app_commands.Choice(name="1 Minute", value="1m"),
    app_commands.Choice(name="1 Hour", value="1h"),
    app_commands.Choice(name="1 Day", value="1d"),
    app_commands.Choice(name="Lifetime", value="999w"),
])
async def genkey(interaction: discord.Interaction, devices: int, preset: app_commands.Choice[str] = None, custom_time: str = None):
    await interaction.response.defer()
    seconds = parse_duration(custom_time) if custom_time else (parse_duration(preset.value) if preset else None)
    if not seconds or seconds <= 0:
        return await interaction.followup.send("❌ Invalid time format.")

    new_key = "LAMUERTE-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
    expires_at = int(time.time()) + seconds
    data = {
        "hwids": [],
        "max_devices": max(1, devices),
        "expires": expires_at,
        "generated_by": str(interaction.user),
    }

    if await put_firebase_key(new_key, data):
        embed = discord.Embed(title="✨ Lamuerte | Key Generated", color=0xffffff, timestamp=discord.utils.utcnow())
        embed.add_field(name="🔑 Key", value=f"```fix\n{new_key}\n```", inline=False)
        embed.add_field(name="⏱️ Expires", value=f"<t:{expires_at}:R>", inline=True)
        embed.add_field(name="📱 Limit", value=f"`{max(1, devices)} Device(s)`", inline=True)
        await interaction.followup.send(embed=embed)
    else:
        await interaction.followup.send("❌ Database Error.")

@bot.tree.command(name="keylogs", description="View and manage keys")
async def keylogs(interaction: discord.Interaction):
    await interaction.response.defer()
    keys = await fetch_firebase_keys()
    if not keys:
        return await interaction.followup.send("No keys found in database.")

    sorted_keys = sorted(
        keys.items(),
        key=lambda x: x[1].get("expires", 0) if isinstance(x[1], dict) else 0,
        reverse=True
    )
    view = KeyLogsView(sorted_keys, max(1, (len(sorted_keys) + 19) // 20))
    msg = await interaction.followup.send(embed=view.generate_embed(), view=view)
    view.message = msg

@bot.tree.command(name="revokekey", description="Revoke a specific key via text")
async def revokekey(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    ok, reason = await delete_firebase_key(key)
    if ok:
        await interaction.followup.send(f"✅ Deleted key `{key}` ({reason}).")
    else:
        await interaction.followup.send(f"❌ Failed to delete `{key}`\n**reason:** {reason}")

@bot.tree.command(name="keyreset", description="Unbind HWIDs from a key")
async def keyreset(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{FIREBASE_URL}/keys/{quote(key, safe='')}.json") as response:
            text = await response.text()
            data = json.loads(text) if text and text != "null" else None
    if not data:
        return await interaction.followup.send("❌ Key not found.")
    data["hwids"] = []
    async with aiohttp.ClientSession() as session:
        async with session.put(f"{FIREBASE_URL}/keys/{quote(key, safe='')}.json", json=data) as response:
            if response.status in [200, 201]:
                await interaction.followup.send(f"✅ Unbound key `{key}`.")
            else:
                await interaction.followup.send(f"❌ Failed to reset.")

if __name__ == "__main__":
    if not DISCORD_TOKEN:
        print("ERROR: DISCORD_TOKEN missing!")
    else:
        Thread(target=run_server, daemon=True).start()
        bot.run(DISCORD_TOKEN)
