# bot.py (ULTIMATE SYNC FIX - FORCE GUILD & ADD BOT INVITE CHECK)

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
import traceback
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer

# ==========================================
# CONFIGURATION
# ==========================================
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "")
GUILD_ID = 1491719058951901315  # HARDCODED SERVER ID
FIREBASE_URL = "https://keygen-e2306-default-rtdb.firebaseio.com"
PORT = int(os.environ.get("PORT", 8080))
LOG_CHANNEL_ID = 1491719060197609654 # Palitan mo to ng tamang channel ID pag ready ka na

# ==========================================
# DUMMY WEB SERVER (Railway keep-alive)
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
        intents = discord.Intents.all() # FORCE ALL INTENTS PARA WALANG MISS
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        print("[*] Starting command sync...")
        try:
            # LINISIN ANG GLOBAL AT GUILD COMMANDS
            self.tree.clear_commands(guild=None)
            guild = discord.Object(id=GUILD_ID)
            self.tree.clear_commands(guild=guild)
            
            # KOPYAHIN ANG MGA BAGONG COMMANDS
            self.tree.copy_global_to(guild=guild)
            
            # I-SYNC SA GUILD (INSTANT)
            synced = await self.tree.sync(guild=guild)
            print(f"[*] ✅ Synced {len(synced)} commands to GUILD {GUILD_ID} instantly!")
            
            # OPTIONAL: I-SYNC DIN SA GLOBAL (Pwedeng mawala sa ibang server kung ayaw mo)
            # global_synced = await self.tree.sync()
            # print(f"[*] Synced {len(global_synced)} commands globally.")
            
        except discord.HTTPException as e:
            print(f"[!] HTTP Sync error: {e}")
            traceback.print_exc()
        except Exception as e:
            print(f"[!] Sync error: {e}")
            traceback.print_exc()

bot = MyBot()

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")
    print(f"🔗 Invite link: https://discord.com/api/oauth2/authorize?client_id={bot.user.id}&permissions=8&scope=bot%20applications.commands")
    print("[!] IMPORTANT: Make sure you re-invite the bot using the link above to grant 'applications.commands' scope!")

@bot.event
async def on_error(event, *args, **kwargs):
    print(f"[!] Error in {event}:")
    traceback.print_exc()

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

async def send_log_channel(embed):
    if LOG_CHANNEL_ID == 0:
        return
    try:
        channel = bot.get_channel(LOG_CHANNEL_ID)
        if channel:
            await channel.send(embed=embed)
    except Exception as e:
        print(f"[!] Failed to send log: {e}")

def get_all_keys():
    url = f"{FIREBASE_URL}/keys.json"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except Exception:
        return {}

def delete_key(key):
    url = f"{FIREBASE_URL}/keys/{key}.json"
    try:
        req = urllib.request.Request(url, method='DELETE', headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            return response.status in [200, 204]
    except Exception:
        return False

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
                
                await interaction.followup.send(embed=embed)
                
                log_embed = discord.Embed(
                    title="🔑 New Key Generated",
                    color=0xFFFFFF,
                    timestamp=discord.utils.utcnow()
                )
                log_embed.add_field(name="Key", value=f"`{new_key}`", inline=True)
                log_embed.add_field(name="Duration", value=f"`{duration_text}`", inline=True)
                log_embed.add_field(name="Device Limit", value=f"`{devices}`", inline=True)
                log_embed.add_field(name="Generated By", value=interaction.user.mention, inline=False)
                await send_log_channel(log_embed)
            else:
                await interaction.followup.send(f"❌ Error: {response.status}")
    except Exception as e:
        print(f"[!] Genkey error: {e}")
        traceback.print_exc()
        await interaction.followup.send(f"❌ Error: {str(e)}")

@bot.tree.command(name="keylogs", description="View all generated keys and their status")
async def keylogs(interaction: discord.Interaction):
    await interaction.response.defer()
    
    keys = get_all_keys()
    if not keys:
        await interaction.followup.send("No keys found in database.")
        return
        
    current_time = int(time.time())
    embed = discord.Embed(title="📊 Key System Logs", color=0xFFFFFF)
    
    active_count = 0
    expired_count = 0
    used_count = 0
    
    try:
        sorted_keys = sorted(keys.items(), key=lambda x: x[1].get("expires", 0) if isinstance(x[1], dict) else 0, reverse=True)
    except Exception as e:
        print(f"[!] Sort error: {e}")
        await interaction.followup.send("❌ Error sorting keys.")
        return
    
    for k, v in sorted_keys[:15]:
        if not isinstance(v, dict): continue
        
        expires = v.get("expires", 0)
        hwids = v.get("hwids", [])
        max_dev = v.get("max_devices", 1)
        gen_by = v.get("generated_by", "Unknown")
        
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
        
        users_str = ""
        if len(hwids) > 0:
            user_list = []
            for entry in hwids:
                if isinstance(entry, dict) and "username" in entry:
                    user_list.append(f"`{entry['username']}`")
                elif isinstance(entry, str):
                    user_list.append(f"`{entry}`")
            if user_list:
                users_str = "\n**Users:** " + ", ".join(user_list)
            
        embed.add_field(
            name=f"`{k}`",
            value=f"{status} | {len(hwids)}/{max_dev} Devs | Ends {time_str}\nGen By: {gen_by}{users_str}",
            inline=False
        )
        
    embed.set_footer(text=f"Total: {len(keys)} | Active: {active_count} | Used: {used_count} | Expired: {expired_count}")
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="revokekey", description="Revoke and delete a key permanently")
@app_commands.describe(key="The key you want to revoke")
async def revokekey(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    
    success = delete_key(key)
    
    if success:
        embed = discord.Embed(
            title="🔴 Key Revoked",
            description=f"The key `{key}` has been permanently deleted from the database.",
            color=0xFF0000,
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text="Lamuerte Fantasma • Revocation System")
        await interaction.followup.send(embed=embed)
        await send_log_channel(embed)
    else:
        await interaction.followup.send(f"❌ Failed to revoke key `{key}`. It may not exist or there was an API error.")

@bot.tree.command(name="keyreset", description="Reset the HWIDs of a specific key (Unbind)")
@app_commands.describe(key="The key you want to reset")
async def keyreset(interaction: discord.Interaction, key: str):
    await interaction.response.defer()
    
    url = f"{FIREBASE_URL}/keys/{key}.json"
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            
        if data == "null" or not data:
            await interaction.followup.send("❌ Key not found.")
            return
            
        data["hwids"] = []
        
        req_put = urllib.request.Request(url, data=json.dumps(data).encode(), method='PUT', headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req_put) as response_put:
            if response_put.status in [200, 201]:
                embed = discord.Embed(
                    title="🔄 Key Reset",
                    description=f"Successfully reset HWIDs for key `{key}`. The key can now be used on a new device.",
                    color=0xFFFF00,
                    timestamp=discord.utils.utcnow()
                )
                await interaction.followup.send(embed=embed)
                await send_log_channel(embed)
            else:
                await interaction.followup.send(f"❌ Failed to reset key: {response_put.status}")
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
