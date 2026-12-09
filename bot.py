# bot.py (Ultimate Key System - Numbered Key Deletion)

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

# ==========================================
# CONFIGURATION
# ==========================================
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
GUILD_ID = int(os.environ.get("GUILD_ID", 1491719058951901315)) 
FIREBASE_URL = "https://keygen-e2306-default-rtdb.firebaseio.com"
PORT = int(os.environ.get("PORT", 8080))
LOG_CHANNEL_ID = int(os.environ.get("LOG_CHANNEL_ID", 0)) 

# ==========================================
# DUMMY WEB SERVER (Railway keep-alive & Webhook)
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
            embed = discord.Embed(
                title="🔑 Key Logged",
                color=0x2b2d31,
                timestamp=discord.utils.utcnow()
            )
            embed.add_field(name="Key", value=f"`{data.get('key', 'Unknown')}`", inline=False)
            embed.add_field(name="Roblox User", value=f"`{data.get('roblox_user', 'Unknown')}`", inline=True)
            embed.add_field(name="HWID", value=f"`{data.get('hwid', 'Unknown')[:15]}...`", inline=True)
            
            expires = data.get('expires_at', 0)
            if expires:
                embed.add_field(name="Expires", value=f"<t:{expires}:F>", inline=False)
                
            embed.set_footer(text="Lamuerte Fantasma • Webhook Log")
            await channel.send(embed=embed)
    except Exception as e:
        print(f"[!] Failed to send webhook log: {e}")

# ==========================================
# HELPERS & HTTP
# ==========================================
def parse_duration(duration_str):
    matches = re.findall(r'(\d+)([smhdw])', duration_str.lower())
    if not matches:
        return None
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
    async with aiohttp.ClientSession() as session:
        async with session.get(f"{FIREBASE_URL}/keys.json") as response:
            if response.status == 200:
                text = await response.text()
                return json.loads(text) if text != "null" else {}
            return {}

async def put_firebase_key(key, data):
    async with aiohttp.ClientSession() as session:
        async with session.put(f"{FIREBASE_URL}/keys/{key}.json", json=data) as response:
            return response.status in [200, 201]

async def delete_firebase_key(key):
    async with aiohttp.ClientSession() as session:
        async with session.delete(f"{FIREBASE_URL}/keys/{key}.json") as response:
            return response.status in [200, 204]

# ==========================================
# PAGINATION & MANAGEMENT VIEW
# ==========================================
class KeyLogsView(discord.ui.View):
    def __init__(self, keys, pages):
        super().__init__(timeout=300) # 5 minutes timeout
        self.keys = keys
        self.pages = pages
        self.current_page = 0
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
            description=f"Showing page **{self.current_page + 1}** of **{self.pages}**\n*Use the Delete Button and enter the Number (e.g. 1) to remove a key.*",
            color=0x2b2d31,
            timestamp=discord.utils.utcnow()
        )

        # Loop through the keys for this page, keeping track of the actual page number (1, 2, 3...)
        for idx, (k, v) in enumerate(current_keys):
            if not isinstance(v, dict): continue
            
            # The number corresponding to the key in this specific page view
            key_number = start_index + idx + 1
            
            expires = v.get("expires", 0)
            hwids = v.get("hwids", [])
            max_dev = v.get("max_devices", 1)
            gen_by = v.get("generated_by", "Unknown")
            
            status_emoji = "🟢"
            status_text = "Active"
            
            if current_time > expires:
                status_emoji = "🔴"
                status_text = "Expired"
            elif len(hwids) >= max_dev:
                status_emoji = "🟡"
                status_text = "Maxed Out"
                
            time_str = f"<t:{expires}:R>" if expires else "Unknown"
            
            user_list = []
            if len(hwids) > 0:
                for entry in hwids:
                    if isinstance(entry, dict):
                        rbx_name = entry.get('username', 'Unknown')
                        user_list.append(f"👤 `{rbx_name}`")
                    elif isinstance(entry, str):
                        user_list.append(f"👤 `{entry}`")
            
            users_display = "\n".join(user_list) if user_list else "*No devices bound*"
            
            field_value = (
                f"**Status:** {status_emoji} {status_text}\n"
                f"**Expires:** {time_str}\n"
                f"**Devices:** `{len(hwids)}/{max_dev}`\n"
                f"**Created By:** {gen_by}\n"
                f"**Roblox Users:**\n{users_display}\n"
                f"**Full Key:** `{k}`"
            )
            
            embed.add_field(
                name=f"#{key_number} | 🔑 `{k[:8]}...`",
                value=field_value,
                inline=False
            )
        return embed

    async def refresh_data(self):
        new_keys = await fetch_firebase_keys()
        if not new_keys:
            self.keys = []
            self.pages = 1
            return False
            
        sorted_keys = sorted(new_keys.items(), key=lambda x: x[1].get("expires", 0) if isinstance(x[1], dict) else 0, reverse=True)
        self.keys = sorted_keys
        self.pages = max(1, (len(sorted_keys) + 20 - 1) // 20)
        if self.current_page >= self.pages:
            self.current_page = max(0, self.pages - 1)
        self.update_buttons()
        return True

    @discord.ui.button(label="⏪ First", style=discord.ButtonStyle.secondary)
    async def first_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = 0
        self.update_buttons()
        await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="◀️ Prev", style=discord.ButtonStyle.primary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="Next ▶️", style=discord.ButtonStyle.primary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < self.pages - 1:
            self.current_page += 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="Last ⏩", style=discord.ButtonStyle.secondary)
    async def last_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = self.pages - 1
        self.update_buttons()
        await interaction.response.edit_message(embed=self.generate_embed(), view=self)

    @discord.ui.button(label="🔄 Refresh", style=discord.ButtonStyle.success, row=1)
    async def refresh_logs(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        success = await self.refresh_data()
        if success:
            await interaction.edit_original_response(embed=self.generate_embed(), view=self)
        else:
            await interaction.followup.send("No keys found or error refreshing.", ephemeral=True)

    @discord.ui.button(label="🗑️ Delete Key (Enter #)", style=discord.ButtonStyle.danger, row=1)
    async def delete_key_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(DeleteKeyModal(self))

class DeleteKeyModal(discord.ui.Modal, title="Delete Key by Number"):
    number_input = discord.ui.TextInput(
        label="Key Number (e.g. 1, 2, 3)",
        placeholder="Enter the # number seen in the list",
        required=True
    )

    def __init__(self, parent_view):
        super().__init__()
        self.parent_view = parent_view

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        try:
            key_num = int(self.number_input.value.strip())
            if key_num < 1 or key_num > len(self.parent_view.keys):
                raise ValueError
            
            # Adjust index based on list length
            key_to_delete = self.parent_view.keys[key_num - 1][0]
            
            success = await delete_firebase_key(key_to_delete)
            if success:
                await self.parent_view.refresh_data()
                await interaction.edit_original_response(embed=self.parent_view.generate_embed(), view=self.parent_view)
                await interaction.followup.send(f"✅ Key #{key_num} (`{key_to_delete[:8]}...`) deleted.", ephemeral=True)
            else:
                await interaction.followup.send(f"❌ Failed to delete key #{key_num}.", ephemeral=True)
                
        except ValueError:
            await interaction.followup.send("❌ Invalid number entered. Please type a valid Number from the list.", ephemeral=True)

# ==========================================
# COMMANDS
# ==========================================
@bot.tree.command(name="genkey", description="Generate a new Lamuerte Key")
@app_commands.describe(
    devices="How many devices can use this key? (e.g. 1, 3, 5)",
    preset="Quickly select a duration preset",
    custom_time="Or type custom duration (e.g. 10m, 2h 30m)"
)
@app_commands.choices(preset=[
    app_commands.Choice(name="1 Minute", value="1m"),
    app_commands.Choice(name="30 Minutes", value="30m"),
    app_commands.Choice(name="1 Hour", value="1h"),
    app_commands.Choice(name="12 Hours", value="12h"),
    app_commands.Choice(name="1 Day", value="1d"),
    app_commands.Choice(name="1 Week", value="1w"),
    app_commands.Choice(name="Lifetime", value="999w")
])
async def genkey(interaction: discord.Interaction, devices: int, preset: app_commands.Choice[str] = None, custom_time: str = None):
    await interaction.response.defer()
    
    if custom_time:
        seconds = parse_duration(custom_time)
        duration_text = custom_time
    elif preset:
        seconds = parse_duration(preset.value)
        duration_text = preset.name
    else:
        await interaction.followup.send("❌ Please provide a `custom_time` or select a `preset`.")
        return
        
    if not seconds or seconds <= 0:
        await interaction.followup.send("❌ Invalid time format. Use `10s`, `5m`, `1h`.")
        return

    if devices < 1:
        devices = 1
        
    chars = string.ascii_uppercase + string.digits
    new_key = "LAMUERTE-" + ''.join(random.choices(chars, k=12))
    expires_at = int(time.time()) + seconds
    
    data = {
        "hwids": [],
        "max_devices": devices,
        "expires": expires_at,
        "generated_by": str(interaction.user)
    }
    
    try:
        success = await put_firebase_key(new_key, data)
        if success:
            embed = discord.Embed(
                title="✨ Lamuerte Fantasma | Key Generated",
                color=discord.Color.from_rgb(255, 255, 255),
                timestamp=discord.utils.utcnow()
            )
            embed.add_field(name="🔑 Your Key", value=f"```fix\n{new_key}\n```", inline=False)
            embed.add_field(name="⏱️ Duration", value=f"`{duration_text}`", inline=True)
            embed.add_field(name="📱 Device Lock", value=f"`{devices} Device(s)`", inline=True)
            embed.add_field(name="👤 Generated By", value=interaction.user.mention, inline=True)
            embed.add_field(name="📅 Expires", value=f"<t:{expires_at}:F> (<t:{expires_at}:R>)", inline=False)
            embed.set_thumbnail(url=interaction.user.display_avatar.url)
            embed.set_footer(text="Lamuerte Fantasma • Premium Key System")
            
            await interaction.followup.send(embed=embed)
        else:
            await interaction.followup.send("❌ Error saving to database.")
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {str(e)}")

@bot.tree.command(name="keylogs", description="View all generated keys and their status")
async def keylogs(interaction: discord.Interaction):
    await interaction.response.defer()
    
    try:
        keys = await fetch_firebase_keys()
    except Exception as e:
        await interaction.followup.send(f"❌ Database Error: {str(e)}")
        return

    if not keys:
        await interaction.followup.send("No keys found in database.")
        return
        
    try:
        sorted_keys = sorted(keys.items(), key=lambda x: x[1].get("expires", 0) if isinstance(x[1], dict) else 0, reverse=True)
    except Exception:
        await interaction.followup.send("❌ Error sorting keys.")
        return
    
    # 20 items per page
    items_per_page = 20
    pages = max(1, (len(sorted_keys) + items_per_page - 1) // items_per_page)
    
    view = KeyLogsView(sorted_keys, pages)
    embed = view.generate_embed()
    
    await interaction.followup.send(embed=embed, view=view)

@bot.tree.command(name="revokekey", description="Revoke and delete a key permanently")
@app_commands.describe(key="The key you want to revoke")
async def revokekey(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    
    try:
        success = await delete_firebase_key(key)
        if success:
            embed = discord.Embed(
                title="🔴 Key Revoked",
                description=f"The key `{key}` has been permanently deleted from the database.",
                color=0xFF0000,
                timestamp=discord.utils.utcnow()
            )
            embed.set_footer(text="Lamuerte Fantasma • Revocation System")
            await interaction.followup.send(embed=embed)
        else:
            await interaction.followup.send(f"❌ Failed to revoke key `{key}`. It may not exist or there was an API error.")
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {str(e)}")

@bot.tree.command(name="keyreset", description="Reset the HWIDs of a specific key (Unbind)")
@app_commands.describe(key="The key you want to reset")
async def keyreset(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{FIREBASE_URL}/keys/{key}.json") as response:
                text = await response.text()
                data = json.loads(text) if text != "null" else None

        if not data:
            await interaction.followup.send("❌ Key not found.")
            return
            
        data["hwids"] = []
        
        async with aiohttp.ClientSession() as session:
            async with session.put(f"{FIREBASE_URL}/keys/{key}.json", json=data) as response:
                if response.status in [200, 201]:
                    embed = discord.Embed(
                        title="🔄 Key Reset",
                        description=f"Successfully reset HWIDs for key `{key}`. The key can now be used on a new device.",
                        color=0xFFFF00,
                        timestamp=discord.utils.utcnow()
                    )
                    await interaction.followup.send(embed=embed)
                else:
                    await interaction.followup.send(f"❌ Failed to reset key: {response.status}")
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {str(e)}")

# ==========================================
# MAIN ENTRY
# ==========================================
if __name__ == "__main__":
    if not DISCORD_TOKEN:
        print("ERROR: DISCORD_TOKEN environment variable is missing!")
    else:
        Thread(target=run_server, daemon=True).start()
        bot.run(DISCORD_TOKEN)
