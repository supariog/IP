import subprocess
import sys
import os

# --- AUTO-INSTALLER BOOTLOADER ---
def install_dependencies():
    # Adding python-dotenv to manage secret environment variables
    required = ["telethon", "cryptg", "python-dotenv"]
    for package in required:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            print(f"📦 Installing {package}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])

install_dependencies()

# --- LOAD SECRETS ---
from dotenv import load_dotenv
load_dotenv() # This reads the .env file

from telethon import TelegramClient, events, functions, types, Button
from telethon.sessions import StringSession
import logging

# --- CONFIG FROM ENV ---
API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
USER_SESSION = os.getenv("USER_SESSION")

DB_FILE = "authorized_users.txt"
logging.basicConfig(level=logging.INFO)

# --- INITIALIZE CLIENTS ---
bot = TelegramClient('bot_svc', API_ID, API_HASH).start(bot_token=BOT_TOKEN)
user = TelegramClient(StringSession(USER_SESSION), API_ID, API_HASH)

# ... (Previous Callback and Message handlers) ...

@bot.on(events.CallbackQuery)
async def callback_handler(event):
    if event.sender_id != ADMIN_ID:
        return await event.answer("🚫 Access Denied", alert=True)
    data = event.data.decode('utf-8')
    action, target_id = data.split('_')
    target_id = int(target_id)
    if action == 'approve':
        with open(DB_FILE, "a") as f: f.write(f"{target_id}\n")
        await event.edit(f"✅ User `{target_id}` Approved.")
        await bot.send_message(target_id, "🎉 Access granted!")
    elif action == 'decline':
        await event.edit(f"❌ User `{target_id}` Declined.")

@bot.on(events.NewMessage)
async def handle_message(event):
    if event.text.startswith('/'): return
    
    # Check authorization
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w") as f: f.write(str(ADMIN_ID) + "\n")
    with open(DB_FILE, "r") as f: auths = {int(l.strip()) for l in f if l.strip()}
    
    if event.sender_id not in auths:
        buttons = [[Button.inline("✅ Approve", data=f"approve_{event.sender_id}"),
                    Button.inline("❌ Decline", data=f"decline_{event.sender_id}")]]
        await event.respond("🚫 Access Denied. Admin notified.")
        await bot.send_message(ADMIN_ID, f"👤 New Request: `{event.sender_id}`", buttons=buttons)
        return

    status = await event.respond("📡 **Extracting VC Info...**")
    try:
        async with user:
            group = await user.get_entity(event.text)
            full = await user(functions.channels.GetFullChannelRequest(group))
            if not full.full_chat.call: return await status.edit("❌ No active Voice Chat.")
            
            res = await user(functions.phone.JoinGroupCallRequest(
                call=full.full_chat.call, join_as=await user.get_input_entity('me'),
                params=types.DataJSON(data='{"transport": "udp"}')
            ))

            for u in res.updates:
                if hasattr(u, 'call') and hasattr(u.call, 'connections'):
                    conn = u.call.connections[0]
                    await status.edit(f"✅ **Success**\nIP: `{conn.ip}`\nPort: `{conn.port}`")
                    return
    except Exception as e:
        await status.edit(f"❌ Error: {e}")

print("🚀 Secure Bot is running!")
bot.run_until_disconnected()