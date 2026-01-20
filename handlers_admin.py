# Admin handlers: add_movie, set_poster, genlink, vip control, channel management, broadcast.
# This module is imported by bot.py.

from pyrogram import filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from config import OWNER_ID, STORAGE_CHAT_ID, BOT_USERNAME
from db import add_movie, set_movie_poster, set_movie_token, add_user_if_missing, set_vip, add_force_channel, list_force_channels, delete_force_channel, list_movies, get_movie_by_id, get_setting, set_setting, set_approved
from utils import parse_ids_text, gen_token
import json
import asyncio
import base64

# Simple state storage for interactive admin actions
admin_states = {}

def register_admin_handlers(app):
    @app.on_message(filters.command("dashboard") & filters.private & filters.user(OWNER_ID))
    async def dashboard(_, m: Message):
        await send_admin_dashboard(_, m)

    @app.on_callback_query(filters.regex("^admin:"))
    async def admin_callbacks(client, cq: CallbackQuery):
        data = str(cq.data or "")
        uid = cq.from_user.id
        
        if data == "admin:help_add":
            admin_states[uid] = "waiting_movie_data"
            await cq.message.edit("📝 **Add Movie**\n\nPlease send movie data in this format:\n`Title|Caption|MessageIDs`", 
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_dashboard")]]))
        
        elif data == "admin:guide":
            guide_text = (
                "📖 **Admin Usage Guide**\n\n"
                "🎬 **Adding Movies:**\n"
                "Format: `Title|Caption|MessageIDs` (IDs can be 100-110 or 101,102)\n"
                "Example: `Inception|Cool movie|120-125`\n\n"
                "🖼 **Set Poster:**\n"
                "Click 'List Movies' -> Click 'Set Poster' on the movie -> Send Message ID from storage group.\n\n"
                "🌟 **VIP System:**\n"
                "Add/Remove users via their Telegram ID to let them bypass ads.\n\n"
                "📢 **Force Join:**\n"
                "Add channels using the link. Bot must be admin in that channel.\n\n"
                "⚙️ **Main Menu Links:**\n"
                "To update Series/Movie channel links, use the 'Manage Links' button in dashboard."
            )
            await cq.message.edit(guide_text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Back", callback_data="admin_dashboard")]]))

        elif data == "admin:manage_links":
            text = "🔗 **Manage Main Menu Links**\n\nSend new links in format: `Type|Link` (Type: series or movie)\nExample: `series|https://t.me/new_link`"
            admin_states[uid] = "waiting_menu_link"
            await cq.message.edit(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_dashboard")]]))

        elif data == "admin:list_movies":
            movies = list_movies()
            if not movies:
                await cq.answer("No movies found.", show_alert=True)
                return
            text = "🎥 **Movie List (Latest 15):**\n\n"
            kb = []
            for m in movies[:15]:
                text += f"• `{m['id']}`: {m['title']}\n"
                kb.append([InlineKeyboardButton(f"Manage ID: {m['id']}", callback_data=f"admin:manage_movie:{m['id']}")])
            kb.append([InlineKeyboardButton("🔙 Back", callback_data="admin_dashboard")])
            await cq.message.edit(text, reply_markup=InlineKeyboardMarkup(kb))

        elif data.startswith("admin:manage_movie:"):
            movie_id = int(data.split(":")[2])
            movie = get_movie_by_id(movie_id)
            if movie:
                text = f"⚙️ **Manage Movie: {movie['title']}**\nID: `{movie['id']}`\nToken: `{movie['token'] or 'None'}`"
                kb = [
                    [InlineKeyboardButton("🖼 Set Poster", callback_data=f"admin:set_poster_start:{movie_id}")],
                    [InlineKeyboardButton("🔗 Gen Link", callback_data=f"admin:gen_link_start:{movie_id}")],
                    [InlineKeyboardButton("🔙 Back", callback_data="admin:list_movies")]
                ]
                await cq.message.edit(text, reply_markup=InlineKeyboardMarkup(kb))
            else:
                await cq.answer("Movie not found.", show_alert=True)

        elif data.startswith("admin:set_poster_start:"):
            movie_id = int(data.split(":")[2])
            admin_states[uid] = f"waiting_poster_id:{movie_id}"
            await cq.message.edit(f"🖼 **Set Poster for ID: {movie_id}**\n\nPlease send the **Message ID** of the poster from your storage group.",
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data=f"admin:manage_movie:{movie_id}")]]))

        elif data.startswith("admin:gen_link_start:"):
            movie_id = int(data.split(":")[2])
            movie = get_movie_by_id(movie_id)
            if not movie:
                await cq.answer("Movie not found.", show_alert=True)
                return
            
            try:
                # Ensure we have message_ids to encode
                raw_ids = movie.get("message_ids")
                if not raw_ids:
                    await cq.answer("No message IDs found for this movie.", show_alert=True)
                    return
                
                msg_ids = json.loads(raw_ids)
                if not msg_ids:
                    await cq.answer("Message IDs list is empty.", show_alert=True)
                    return

                # Use standard base64 encoding and ensure it's URL-safe without padding
                json_str = json.dumps(msg_ids)
                encoded_bytes = base64.urlsafe_b64encode(json_str.encode("utf-8"))
                encoded_ids = encoded_bytes.decode("utf-8").rstrip("=")
                
                token = f"get-{encoded_ids}"
                set_movie_token(movie_id, token)
            except Exception as e:
                print(f"Gen link error: {e}")
                await cq.answer(f"Error generating link: {str(e)}", show_alert=True)
                return

            await cq.answer("✅ Link Generated!", show_alert=True)
            
            bot_username = (await client.get_me()).username
            link = f"https://t.me/{bot_username}?start={token}"
            await client.send_message(uid, f"🔗 **Movie Link Generated!**\n\nClick to copy:\n`{link}`")
            
            movie = get_movie_by_id(movie_id)
            text = f"⚙️ **Manage Movie: {movie['title']}**\nID: `{movie['id']}`\nToken: `{movie['token'] or 'None'}`"
            kb = [
                [InlineKeyboardButton("🖼 Set Poster", callback_data=f"admin:set_poster_start:{movie_id}")],
                [InlineKeyboardButton("🔗 Gen Link", callback_data=f"admin:gen_link_start:{movie_id}")],
                [InlineKeyboardButton("🔙 Back", callback_data="admin:list_movies")]
            ]
            await cq.message.edit(text, reply_markup=InlineKeyboardMarkup(kb))
        
        elif data == "admin:add_vip":
            admin_states[uid] = "waiting_vip_id"
            await cq.message.edit("🌟 **Add VIP**\n\nPlease send the **User ID** of the person you want to make VIP.",
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_dashboard")]]))
        
        elif data == "admin:remove_vip":
            admin_states[uid] = "waiting_unvip_id"
            await cq.message.edit("🚫 **Remove VIP**\n\nPlease send the **User ID** to remove VIP status.",
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_dashboard")]]))
        
        elif data == "admin:list_channels":
            channels = list_force_channels()
            fj_status = get_setting("force_join", "on")
            status_emoji = "✅" if fj_status == "on" else "❌"
            
            text = f"📢 **Force Join Settings**\nStatus: {status_emoji} {fj_status.upper()}\n\n"
            if channels:
                for c in channels:
                    text += f"• {c['name']} (`{c['chat_id']}`)\n"
            else:
                text += "No channels added."
            
            toggle_text = "🔕 Turn OFF" if fj_status == "on" else "🔔 Turn ON"
            
            kb = [
                [InlineKeyboardButton(toggle_text, callback_data="admin:toggle_fj")],
                [InlineKeyboardButton("➕ Add Channel", callback_data="admin:add_chan_start"), InlineKeyboardButton("➖ Remove Channel", callback_data="admin:rem_chan_start")],
                [InlineKeyboardButton("🔙 Back", callback_data="admin_dashboard")]
            ]
            await cq.message.edit(text, reply_markup=InlineKeyboardMarkup(kb))

        elif data == "admin:toggle_fj":
            current = get_setting("force_join", "on")
            new_val = "off" if current == "on" else "on"
            set_setting("force_join", new_val)
            await cq.answer(f"Force Join is now {new_val.upper()}", show_alert=True)
            await admin_callbacks(client, cq)

        elif data == "admin:add_chan_start":
            admin_states[uid] = "waiting_chan_data"
            await cq.message.edit("📢 **Add Channel**\n\nPlease send the **Invite Link** or any link of the channel you want to add.", 
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin:list_channels")]]))
        
        elif data == "admin:rem_chan_start":
            admin_states[uid] = "waiting_rem_chan_id"
            await cq.message.edit("📢 **Remove Channel**\n\nSend the **Chat ID** of the channel to remove.", 
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin:list_channels")]]))

        elif data == "admin:waiting_ad":
            await cq.answer("Feature coming soon.", show_alert=True)
        
        elif data == "admin:broadcast_help":
            admin_states[uid] = "waiting_broadcast_text"
            await cq.message.edit("📣 **Broadcast**\n\nSend the message you want to broadcast to ALL users.",
                                 reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Cancel", callback_data="admin_dashboard")]]))

    # Separate callback for approvals (no admin: prefix)
    @app.on_callback_query(filters.regex("^(approve|cancel_approve):"))
    async def approval_callbacks(client, cq: CallbackQuery):
        if cq.from_user.id != OWNER_ID:
            await cq.answer("Access Denied.", show_alert=True)
            return
            
        data = str(cq.data or "")
        if data.startswith("approve:"):
            target_id = int(data.split(":")[1])
            set_approved(target_id, True)
            await cq.answer("User Approved!", show_alert=True)
            await cq.message.edit(f"✅ User `{target_id}` has been approved.")
            try:
                await client.send_message(target_id, "🎉 Your account has been approved! You can now use the bot. Click /start to begin.")
            except: pass
        elif data.startswith("cancel_approve:"):
            target_id = int(data.split(":")[1])
            await cq.message.edit(f"❌ Approval for `{target_id}` was cancelled.")
            await cq.answer("Cancelled")

    # Text handler for admin states
    @app.on_message(filters.private & filters.user(OWNER_ID) & ~filters.command(["start", "dashboard"]))
    async def handle_admin_inputs(client, m: Message):
        uid = m.from_user.id
        state = admin_states.get(uid)
        if not state:
            return

        if state == "waiting_movie_data":
            try:
                title, caption, ids_text = [p.strip() for p in m.text.split("|", 2)]
                message_ids = parse_ids_text(ids_text)
                if not message_ids:
                    await m.reply("❌ Invalid message IDs.")
                    return
                mid = add_movie(title=title, caption=caption, message_ids=message_ids)
                await m.reply(f"✅ Movie Added (ID: {mid})")
                admin_states.pop(uid, None)
            except:
                await m.reply("❌ Invalid format. Use: `Title|Caption|IDs`")

        elif state.startswith("waiting_poster_id:"):
            try:
                movie_id = int(state.split(":")[1])
                poster_msg = int(m.text.strip())
                set_movie_poster(movie_id, STORAGE_CHAT_ID, poster_msg)
                await m.reply(f"✅ Poster set successfully for Movie ID: {movie_id}.")
                admin_states.pop(uid, None)
            except:
                await m.reply("❌ Invalid Message ID.")

        elif state == "waiting_vip_id":
            try:
                target_id = int(m.text.strip())
                set_vip(target_id, True)
                await m.reply(f"✅ User {target_id} is now VIP.")
                admin_states.pop(uid, None)
            except:
                await m.reply("❌ Invalid User ID.")

        elif state == "waiting_unvip_id":
            try:
                target_id = int(m.text.strip())
                set_vip(target_id, False)
                await m.reply(f"✅ User {target_id} VIP removed.")
                admin_states.pop(uid, None)
            except:
                await m.reply("❌ Invalid User ID.")

        elif state == "waiting_chan_data":
            try:
                link = m.text.strip()
                chat = await client.get_chat(link)
                cid = chat.id
                name = chat.title or "Channel"
                add_force_channel(cid, name, link)
                await m.reply(f"✅ Channel '{name}' (ID: {cid}) added.")
                admin_states.pop(uid, None)
            except Exception as e:
                await m.reply(f"❌ Error adding channel: {str(e)}")

        elif state == "waiting_rem_chan_id":
            try:
                cid = int(m.text.strip())
                delete_force_channel(cid)
                await m.reply("✅ Channel removed.")
                admin_states.pop(uid, None)
            except:
                await m.reply("❌ Invalid Chat ID.")

        elif state == "waiting_menu_link":
            try:
                m_type, m_link = [p.strip() for p in m.text.split("|", 1)]
                if m_type.lower() == "series":
                    set_setting("series_link", m_link)
                elif m_type.lower() == "movie":
                    set_setting("movie_link", m_link)
                else:
                    raise ValueError("Invalid type")
                await m.reply(f"✅ {m_type.capitalize()} link updated.")
                admin_states.pop(uid, None)
            except:
                await m.reply("❌ Invalid format. Use: `Type|Link` (series or movie)")

        elif state == "waiting_broadcast_text":
            from db import get_conn
            text = m.text
            conn = get_conn()
            cur = conn.cursor()
            cur.execute("SELECT id FROM users")
            rows = cur.fetchall()
            conn.close()
            
            sent = 0
            msg = await m.reply(f"🚀 Starting broadcast to {len(rows)} users...")
            for r in rows:
                try:
                    await client.send_message(r["id"], text)
                    sent += 1
                    await asyncio.sleep(0.05)
                except: pass
            await msg.edit(f"✅ Broadcast finished. Sent to {sent} users.")
            admin_states.pop(uid, None)

async def send_admin_dashboard(app, m):
    text = "🛠 **Admin Dashboard**\n\nManage your bot settings and movie catalog below:"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎬 Add Movie", callback_data="admin:help_add"), InlineKeyboardButton("📜 List Movies", callback_data="admin:list_movies")],
        [InlineKeyboardButton("🌟 Add VIP", callback_data="admin:add_vip"), InlineKeyboardButton("🚫 Remove VIP", callback_data="admin:remove_vip")],
        [InlineKeyboardButton("📢 Manage Channels", callback_data="admin:list_channels")],
        [InlineKeyboardButton("🔗 Manage Links", callback_data="admin:manage_links")],
        [InlineKeyboardButton("📺 Set Waiting Ad", callback_data="admin:waiting_ad")],
        [InlineKeyboardButton("📣 Broadcast", callback_data="admin:broadcast_help")],
        [InlineKeyboardButton("📖 Admin Guide", callback_data="admin:guide")],
        [InlineKeyboardButton("🔙 Back to Main Menu", callback_data="main_menu")]
    ])
    if hasattr(m, "edit"):
        await m.edit(text, reply_markup=kb)
    else:
        await m.reply(text, reply_markup=kb)
