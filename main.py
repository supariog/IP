import subprocess
import sys
import os

# --- 1. AUTO-INSTALLER BOOTLOADER ---
def install_dependencies():
    # cryptg makes voice/encryption data much faster
    required = ["telethon", "cryptg"]
    for package in required:
        try:
            __import__(package.split('[')[0])
        except ImportError:
            print(f"📦 Library '{package}' not found. Installing now...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])

# Run the installer before the rest of the script imports anything
install_dependencies()

# --- 2. IMPORTS & LOGGING ---
from telethon import TelegramClient, events, functions, types, Button
from telethon.sessions import StringSession
import logging

logging.basicConfig(level=logging.INFO)

# --- 3. CONFIGURATION ---
API_ID = 35284354  # Replace with yours
API_HASH = '1369f6f5653d5589b735def06a23703c'
BOT_TOKEN = '8080103279:AAGvMq0JbVMviYebVC1DHnp-iGc-cEqW9ug'
ADMIN_ID = 6820056931  # Your Telegram ID
# Use the StringSession you generated earlier
USER_SESSION = '1BVtsOKEBuwrK8qxvmy15Glw3WMpdO6sLWyYPWJrT_srehGTLqvYQ-h79-TY6GRqf9JfkAHjjzeN2HK-EWRJBlZnep2DpbOSNaqnDGQr3vjlGK9HY42PNWQWopuw-NKZcFYkQkL5aTNmhLw9oIgj0Yv1dCxEVIsK1RlDz8MeV3gw3NOOBO_ugSSiNwQWm9p-LLxDNirZrGBHsPu6ldDZx3ugqYbjqq1lZqBX30-VA_iPxbe-tCfHAJYAuKFsgH17iB-Q5f4HsKYQWGqx2ifgnDXsZhbtlfj7SkU16c4GJzicV9fuKMcJLhjbC2Gt48chDdtShhyBilakU0beFCt4EhgyAxccsPUI=' 

DB_FILE = "authorized_users.txt"

# --- 4. DATABASE HELPERS ---
if not os.path.exists(DB_FILE):
    with open(DB_FILE, "w") as f: f.write(str(ADMIN_ID) + "\n")

def get_auth():
    with open(DB_FILE, "r") as f: return {int(l.strip()) for l in f if l.strip()}

def add_auth(uid):
    users = get_auth()
    if uid not in users:
        with open(DB_FILE, "a") as f: f.write(f"{uid}\n")

# --- 5. INITIALIZE CLIENTS ---
bot = TelegramClient('bot_svc', API_ID, API_HASH).start(bot_token=BOT_TOKEN)
user = TelegramClient(StringSession(USER_SESSION), API_ID, API_HASH)

# --- 6. BUTTON HANDLER (ADMIN APPROVAL) ---
@bot.on(events.CallbackQuery)
async def callback_handler(event):
    if event.sender_id != ADMIN_ID:
        return await event.answer("🚫 Only the Admin can do this.", alert=True)

    data = event.data.decode('utf-8')
    action, target_id = data.split('_')
    target_id = int(target_id)

    if action == 'approve':
        add_auth(target_id)
        await event.edit(f"✅ User `{target_id}` Approved.")
        await bot.send_message(target_id, "🎉 Access granted! Send a group link to extract VC info.")
    elif action == 'decline':
        await event.edit(f"❌ User `{target_id}` Declined.")
        await bot.send_message(target_id, "🚫 Your request was declined.")

# --- 7. MAIN LOGIC (VC EXTRACTION) ---
@bot.on(events.NewMessage)
async def handle_message(event):
    if event.text.startswith('/'): return
    
    auths = get_auth()
    if event.sender_id not in auths:
        buttons = [[
            Button.inline("✅ Approve", data=f"approve_{event.sender_id}"),
            Button.inline("❌ Decline", data=f"decline_{event.sender_id}")
        ]]
        await event.respond("🚫 **Access Denied.** Admin has been notified.")
        await bot.send_message(ADMIN_ID, f"👤 **New Request**\nID: `{event.sender_id}`", buttons=buttons)
        return

    status = await event.respond("📡 **Connecting...**")
    try:
        async with user:
            # Get group and check for active voice call
            group = await user.get_entity(event.text)
            full_chat = await user(functions.channels.GetFullChannelRequest(group))
            
            if not full_chat.full_chat.call:
                return await status.edit("❌ No active voice chat found.")

            # Request details using the User session
            result = await user(functions.phone.JoinGroupCallRequest(
                call=full_chat.full_chat.call,
                join_as=await user.get_input_entity('me'),
                params=types.DataJSON(data='{"transport": "udp"}')
            ))

            for update in result.updates:
                if hasattr(update, 'call') and hasattr(update.call, 'connections'):
                    conn = update.call.connections[0]
                    await status.edit(f"✅ **VC Details:**\n\n📍 IP: `{conn.ip}`\n🚪 Port: `{conn.port}`\n🌐 Type: UDP")
                    # Send a log to you
                    await bot.send_message(ADMIN_ID, f"📝 **Log:** `{event.sender_id}` checked `{event.text}`")
                    return
    except Exception as e:
        await status.edit(f"❌ **Error:** {str(e)}")

print("🚀 Bot is live and dependencies are ready!")
bot.run_until_disconnected()