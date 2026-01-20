# User-facing handlers: /start deep link, force-join check, try again, delivery pipeline.

from pyrogram import filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from config import STORAGE_CHAT_ID, OWNER_ID, DEFAULT_SEND_DELAY, WAIT_AD_SECONDS, VIP_PRICE_LABEL
from db import get_movie_by_token, get_movie_by_id, add_user_if_missing, is_vip, list_force_channels, get_latest_waiting_ad, get_setting, is_approved
from utils import parse_ids_text
import asyncio
import json
import base64
import time
import os

# Anti-spam cooldown storage
user_cooldowns = {}
# Warning storage for anti-spam
user_warnings = {}
# Single button click tracking
button_clicks = {}

WELCOME_IMAGE = "attached_assets/2b88c4e211dc8e01b4fb6c68d0628e9c_1768627850795.jpeg"

def register_user_handlers(app):
    @app.on_message(filters.command("start") & filters.private)
    async def start_handler(client, m):
        uid = m.from_user.id
        # Check if user is locked (24 hours = 86400 seconds)
        lock_data = user_warnings.get(uid, {})
        if lock_data.get("locked_until", 0) > time.time():
            wait_time = int((lock_data["locked_until"] - time.time()) / 3600)
            await m.reply(f"""🚫 အသုံးပြုခွင့် ကန့်သတ်လိုက်ပါပြီ
━━━━━━━━━━━━━━━━━━
⚠️ သတိပေးချက်အဆင့် - (3/3)

ခလုတ်များကို အကြိမ်ကြိမ် ဆက်တိုက်နှိပ်ခြင်းကြောင့်
သင်၏အကောင့်ကို System မှ (၂၄) နာရီကြာ
အလိုအလျောက် ပိတ်သိမ်းလိုက်ပါသည်။

📅 ပြန်လည်အသုံးပြုနိုင်မည့်အချိန် - {max(1, wait_time)} နာရီပြည့်ပြီးမှ""")
            return

        add_user_if_missing(uid)

        # Approval logic
        if not is_approved(uid) and uid != OWNER_ID:
            try:
                owner_info = await client.get_users(OWNER_ID)
                owner_username = owner_info.username or "Admin"
            except: owner_username = "Admin"

            buttons = [
                [InlineKeyboardButton("✅ Request Approval", callback_data="request_approval")],
                [InlineKeyboardButton("💬 Contact Owner", url=f"https://t.me/{owner_username}")]
            ]
            await m.reply("Welcome! You need approval from the owner to use this bot.", 
                         reply_markup=InlineKeyboardMarkup(buttons))
            return

        # /start or /start token
        args = m.text.split(maxsplit=1)
        token = None
        if len(args) > 1:
            token = args[1].strip()

        # --- GEN LINK (get-xxx) HANDLING ---
        if token and token.startswith("get-"):
            try:
                encoded_part = token.replace("get-", "")
                missing_padding = len(encoded_part) % 4
                if missing_padding:
                    encoded_part += "=" * (4 - missing_padding)

                try:
                    decoded_bytes = base64.urlsafe_b64decode(encoded_part)
                except:
                    decoded_bytes = base64.b64decode(encoded_part)

                decoded_json = decoded_bytes.decode("utf-8")
                msg_ids = json.loads(decoded_json)
                movie = {
                    "id": f"token_{token}",
                    "caption": """🎉 Welcome!\n\nမင်္ဂလာပါကြိုဆိုပါတယ်\n\n🧸Videoများစတင်ပေးပို့နေပါပြီ🧸""",
                    "message_ids": json.dumps(msg_ids),
                    "poster_chat_id": None,
                    "poster_message_id": None
                }
                # Gen Link ဆိုရင် Force Join စစ်စရာမလိုဘဲ တိုက်ရိုက်ပို့မယ်
                await deliver_movie(client, m.chat.id, movie)
                return
            except Exception as e:
                print(f"Gen Link Decoding error: {e}")

        # Force Join Check (Main Menu / Normal Token)
        fj_status = get_setting("force_join", "on")
        if fj_status == "on" and uid != OWNER_ID:
            chan_rows = list_force_channels()
            not_joined = []
            for ch in chan_rows:
                try:
                    mem = await client.get_chat_member(ch["chat_id"], uid)
                    if mem.status not in ("member","administrator","creator"):
                        not_joined.append(ch)
                except: not_joined.append(ch)
            if not_joined:
                buttons = []
                for ch in not_joined:
                    link = ch.get("invite_link") or f"https://t.me/{ch['chat_id']}"
                    buttons.append([InlineKeyboardButton(f"Join {ch.get('name') or ch['chat_id']}", url=link)])

                call_data = f"trytoken:{token}" if token else "check_joined"
                buttons.append([InlineKeyboardButton("Joined (Try Again)", callback_data=call_data)])
                await m.reply("⚠️ Channel Join ရန် လိုအပ်ပါသည်။", reply_markup=InlineKeyboardMarkup(buttons))
                return

        if not token:
            # Main Menu display logic
            text = "🌟 **Welcome to Movie Bot!**\n\nFind your favorite movies and series here."
            s_link = get_setting("series_link", "https://t.me/seatvmm")
            m_link = get_setting("movie_link", "https://t.me/movieland1123")
            buttons = [
                [InlineKeyboardButton("⭐ SERIES CHANNEL", url=s_link),
                 InlineKeyboardButton("🍿 MOVIE CHANNEL", url=m_link)],
                [InlineKeyboardButton("🔗 HELP", callback_data="show_rules"),
                 InlineKeyboardButton("ℹ️ ABOUT", callback_data="about_bot")]
            ]
            if uid == OWNER_ID:
                buttons.append([InlineKeyboardButton("⚙️ Admin Dashboard", callback_data="admin_dashboard")])
            buttons.append([InlineKeyboardButton("💎 Buy VIP", url="https://t.me/osamu1123")])

            if os.path.exists(WELCOME_IMAGE):
                await m.reply_photo(WELCOME_IMAGE, caption=text, reply_markup=InlineKeyboardMarkup(buttons))
            else:
                await m.reply(text, reply_markup=InlineKeyboardMarkup(buttons))
            return

        # Database Token logic
        movie = get_movie_by_token(token)
        if movie:
            await deliver_movie(client, m.chat.id, movie)
        else:
            await m.reply("Invalid or expired link.")
    @app.on_callback_query()
    async def callbacks(client, cq: CallbackQuery):
        uid = cq.from_user.id
        data = str(cq.data or "")
        now = time.time()

        # Anti-spam: Tracking clicks
        key = f"{uid}:{data}"
        click_data = button_clicks.get(key, {"count": 0, "last_time": 0})
        if (now - click_data["last_time"]) < 2:
            click_data["count"] += 1
        else: click_data["count"] = 1
        click_data["last_time"] = now
        button_clicks[key] = click_data

        if click_data["count"] >= 4 and uid != OWNER_ID:
            warnings = user_warnings.get(uid, {"count": 0, "locked_until": 0})
            warnings["count"] += 1
            if warnings["count"] >= 3:
                warnings["locked_until"] = now + 86400
                user_warnings[uid] = warnings
                await cq.message.reply("🚫 ၂၄ နာရီ ပိတ်လိုက်ပါပြီ။")
                return
            else:
                user_warnings[uid] = warnings
                await cq.answer(f"⛔ ခေတ္တစောင့်ဆိုင်းပေးပါ ({warnings['count']}/3)", show_alert=True)
                return

        # Action logic
        if data == "request_approval":
            user = cq.from_user
            text = f"🔔 **New Approval Request**\n\n👤 **Name:** {user.first_name}\n🆔 **ID:** `{user.id}`"
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ Confirm", callback_data=f"approve:{user.id}")]])
            await client.send_message(OWNER_ID, text, reply_markup=kb)
            await cq.answer("✅ Request Sent!", show_alert=True)

        elif data == "check_joined" or data.startswith("trytoken:"):
            token = data.split(":", 1)[1] if ":" in data else ""
            await cq.message.delete()
            m_fake = cq.message
            m_fake.text = f"/start {token}".strip()
            m_fake.from_user = cq.from_user
            await start_handler(client, m_fake)

        elif data == "admin_dashboard" and uid == OWNER_ID:
            from handlers_admin import send_admin_dashboard
            await send_admin_dashboard(client, cq.message)

        elif data == "show_rules":
            await cq.message.reply("📜 **Rules**\n1. ဆက်တိုက်မနှိပ်ရ။\n2. ၂ မိနစ်အတွင်း Saved သိမ်းပါ။")
            await cq.answer()

    async def deliver_movie(client, chat_id, movie_row):
        uid = chat_id
        vip = is_vip(uid)
        meta_msgs = []

        # Poster / Caption
        caption = movie_row.get("caption") or "🧸 Video များစတင်ပေးပို့နေပါပြီ"
        if movie_row.get("poster_chat_id") and movie_row.get("poster_message_id"):
            try:
                m = await client.copy_message(chat_id, movie_row["poster_chat_id"], movie_row["poster_message_id"], caption=caption)
                if m: meta_msgs.append(m)
            except:
                m = await client.send_message(chat_id, caption); meta_msgs.append(m)
        else:
            m = await client.send_message(chat_id, caption); meta_msgs.append(m)

        msg_ids = json.loads(movie_row.get("message_ids") or "[]")
        if not msg_ids: return

        # Ads logic for free users
        if not vip:
            m_ad = await client.send_message(chat_id, "📺 ၁၀ စက္ကန့် စောင့်ပေးပါ။ (Ads Check)")
            if m_ad: meta_msgs.append(m_ad)
            ad = get_latest_waiting_ad()
            if ad:
                try:
                    if ad.get("media_message_id"):
                        ad_m = await client.copy_message(chat_id, ad["media_chat_id"], ad["media_message_id"], caption=ad.get("text", ""))
                        if ad_m: meta_msgs.append(ad_m)
                except: pass
            await asyncio.sleep(WAIT_AD_SECONDS)

        # File sending
        sent_files = []
        for mid in msg_ids:
            try:
                m = await client.copy_message(chat_id, STORAGE_CHAT_ID, int(mid))
                if m: sent_files.append(m)
                await asyncio.sleep(DEFAULT_SEND_DELAY)
            except: pass

        await client.send_message(chat_id, "⚠️ ၂ မိနစ်အတွင်း Saved Messages ထဲသိမ်းပါ။ (ဖိုင်များပြန်ဖျက်ပါမည်)")
        asyncio.create_task(auto_delete(client, chat_id, sent_files, meta_msgs))

async def auto_delete(client, chat_id, messages, metadata_msgs):
    await asyncio.sleep(120) # 2 minutes
    ids = [m.id for m in messages if m] + [m.id for m in metadata_msgs if m]
    if ids:
        try:
            await client.delete_messages(chat_id, ids)
            await client.send_message(chat_id, "Video များပြန်လည်ဖျက်ပီးပါပီ")
        except: pass
