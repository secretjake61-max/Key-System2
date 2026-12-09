# bot.py (Ultimate Version: Webhook Logs + Stats + History)

import discord
from discord import app_commands
from discord.ext import commands
import urllib.request
import json
import random
import string
import time
import os
import re
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer

# ==========================================
# CONFIGURATION
# ==========================================
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
FIREBASE_URL = "https://keygen-e2306-default-rtdb.firebaseio.com"
PORT = int(os.environ.get("PORT", 8080))

# PALITAN MO ITO NG WEBHOOK URL MO PARA SA LOGS
LOG_WEBHOOK_URL = os.environ.get("LOG_WEBHOOK", "https://discord.com/api/webhooks/1579035543340318730/LlEwWkDKGKwVZ5aOrgTH1NqQZnolJL57GU9nPXpDzc2fIRaae27H278SZ35gx6DSgxYr")

# ==========================================
# DUMMY WEB SERVER
# ==========================================
class WebServer(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

def run_server():
    server = HTTPServer(('0.0.0.0', PORT), WebServer)
    server.serve_forever()

# ==========================================
# BOT SETUP
# ==========================================
class MyBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())

    async def setup_hook(self):
        await self.tree.sync()
        print("Slash commands synced!")

bot = MyBot()

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

# ==========================================
# HELPERS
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

def send_webhook_log(embed_data):
    if "REPLACE_ME" in LOG_WEBHOOK_URL:
        return
    try:
        data = json.dumps({"embeds": [embed_data]}).encode()
        req = urllib.request.Request(LOG_WEBHOOK_URL, data=data, headers={'Content-Type': 'application/json'}, method='POST')
        urllib.request.urlopen(req)
    except Exception as e:
        print(f"Webhook error: {e}")

def get_all_keys():
    url = f"{FIREBASE_URL}/keys.json"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except Exception:
        return {}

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
    await interaction.response.defer(ephemeral=True)
    
    if custom_time:
        seconds = parse_duration(custom_time)
        duration_text = custom_time
    elif preset:
        seconds = parse_duration(preset.value)
        duration_text = preset.name
    else:
        await interaction.followup.send("❌ Please provide a `custom_time` or select a `preset`.", ephemeral=True)
        return
        
    if not seconds or seconds <= 0:
        await interaction.followup.send("❌ Invalid time format. Use `10s`, `5m`, `1h`.", ephemeral=True)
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
    
    url = f"{FIREBASE_URL}/keys/{new_key}.json"
    
    try:
        req = urllib.request.Request(url, data=json.dumps(data).encode(), method='PUT', headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req) as response:
            if response.status in [200, 201]:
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
                
                await interaction.followup.send(embed=embed, ephemeral=True)
                
                # LOG TO WEBHOOK
                log_embed = {
                    "title": "🔑 New Key Generated",
                    "color": 0xFFFFFF,
                    "fields": [
                        {"name": "Key", "value": f"`{new_key}`", "inline": True},
                        {"name": "Duration", "value": f"`{duration_text}`", "inline": True},
                        {"name": "Device Limit", "value": f"`{devices}`", "inline": True},
                        {"name": "Generated By", "value": interaction.user.mention, "inline": False}
                    ],
                    "footer": {"text": "Lamuerte Logs"}
                }
                send_webhook_log(log_embed)
                
            else:
                await interaction.followup.send(f"❌ Error: {response.status}", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {str(e)}", ephemeral=True)

@bot.tree.command(name="keylogs", description="View all generated keys and their status")
async def keylogs(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    
    keys = get_all_keys()
    if not keys:
        await interaction.followup.send("No keys found in database.", ephemeral=True)
        return
        
    current_time = int(time.time())
    embed = discord.Embed(title="📊 Key System Logs", color=0xFFFFFF)
    
    active_count = 0
    expired_count = 0
    used_count = 0
    
    # Sort keys by expiration
    sorted_keys = sorted(keys.items(), key=lambda x: x[1].get("expires", 0) if isinstance(x[1], dict) else 0, reverse=True)
    
    for k, v in sorted_keys[:15]: # Show top 15 recent
        if not isinstance(v, dict): continue
        
        expires = v.get("expires", 0)
        hwids = v.get("hwids", [])
        max_dev = v.get("max_devices", 1)
        
        status = "🟢 Active"
        if current_time > expires:
            status = "🔴 Expired"
            expired_count += 1
        elif len(hwids) >= max_dev:
            status = "🟡 Used"
            used_count += 1
        else:
            active_count += 1
            
        time_str = f"<t:{expires}:R>" if expires else "Unknown"
        embed.add_field(
            name=f"`{k}`",
            value=f"{status} | {len(hwids)}/{max_dev} Devs | Ends {time_str}",
            inline=False
        )
        
    embed.set_footer(text=f"Total: {len(keys)} | Active: {active_count} | Used: {used_count} | Expired: {expired_count}")
    await interaction.followup.send(embed=embed, ephemeral=True)

@bot.tree.command(name="keyreset", description="Reset the HWIDs of a specific key (Unbind)")
@app_commands.describe(key="The key you want to reset")
async def keyreset(interaction: discord.Interaction, key: str):
    await interaction.response.defer(ephemeral=True)
    
    url = f"{FIREBASE_URL}/keys/{key}.json"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            
        if data == "null" or not data:
            await interaction.followup.send("❌ Key not found.", ephemeral=True)
            return
            
        # Reset HWIDs
        data["hwids"] = []
        
        req_put = urllib.request.Request(url, data=json.dumps(data).encode(), method='PUT', headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req_put) as response_put:
            if response_put.status in [200, 201]:
                await interaction.followup.send(f"✅ Successfully reset HWIDs for key `{key}`. The key can now be used on a new device.", ephemeral=True)
            else:
                await interaction.followup.send(f"❌ Failed to reset key: {response_put.status}", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {str(e)}", ephemeral=True)

if __name__ == "__main__":
    if not DISCORD_TOKEN:
        print("ERROR: DISCORD_TOKEN environment variable is missing!")
    else:
        Thread(target=run_server, daemon=True).start()
        bot.run(DISCORD_TOKEN)
