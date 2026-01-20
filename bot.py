# Main entry point for the Telegram bot.

from pyrogram.client import Client
from pyrogram import filters
from config import API_ID, API_HASH, BOT_TOKEN
from db import init_db
from handlers_admin import register_admin_handlers
from handlers_user import register_user_handlers
import logging

logging.basicConfig(level=logging.INFO)

app = Client(
    "movie_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN
)

def main():
    print("Initializing Database...")
    init_db()
    
    print("Registering Handlers...")
    register_admin_handlers(app)
    register_user_handlers(app)
    
    print("Bot is starting...")
    app.run()

if __name__ == "__main__":
    main()
