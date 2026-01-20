# replit.md

## Overview

This is a Telegram Movie Bot built with Python and Pyrogram. The bot allows administrators to manage a movie catalog and distribute movie content to users through a token-based deep link system. Key features include:

- Movie management (add movies, set posters, generate shareable links)
- Force-join channel verification before content delivery
- VIP user system for premium access
- Content delivery from a storage channel to users
- Admin dashboard for bot management

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Application Structure

The bot follows a modular architecture with clear separation of concerns:

- **bot.py** - Main entry point that initializes the database, registers handlers, and starts the Pyrogram client
- **config.py** - Centralized configuration using environment variables via python-dotenv
- **db.py** - Database layer using SQLite with thread-safe operations
- **handlers_admin.py** - Admin-only command handlers (movie management, VIP control, channel management)
- **handlers_user.py** - User-facing handlers (deep link processing, force-join checks, content delivery)
- **utils.py** - Utility functions (token generation, message ID parsing)
- **models.py** - Lightweight helper functions for data parsing

### Bot Framework

Uses **Pyrogram** as the Telegram MTProto client library. This provides async capabilities and direct API access for operations like:
- Message copying from storage channels
- Chat member status checking
- Inline keyboard interactions

### Authentication & Authorization

- **Owner-only admin access**: Commands are filtered using `filters.user(OWNER_ID)` to restrict admin functionality
- **Token-based content access**: Movies are accessed via unique tokens in deep links (`/start <token>`)
- **Force-join verification**: Users must join specified channels before receiving content

### Content Delivery Pipeline

1. User clicks deep link with movie token
2. Bot verifies force-join channel membership
3. If VIP or after waiting period, bot copies messages from storage channel to user
4. Messages are sent with configurable delay to avoid rate limits

### Data Storage

**SQLite** database with three main tables:
- `movies` - Stores movie metadata, message IDs (as JSON), poster references, and access tokens
- `users` - Tracks user IDs, VIP status, and ban status
- `force_channels` - Channels users must join before accessing content

Thread-safe database access using a global lock for concurrent operations.

## External Dependencies

### Telegram API

- **API_ID** and **API_HASH** - Telegram application credentials from my.telegram.org
- **BOT_TOKEN** - Bot token from @BotFather
- **STORAGE_CHAT_ID** - Telegram channel/group where movie content is stored (bot must be admin)

### Python Packages

- **Pyrogram** - Telegram client library
- **python-dotenv** - Environment variable management
- **sqlite3** - Database (built into Python standard library)

### Environment Variables Required

| Variable | Purpose |
|----------|---------|
| API_ID | Telegram API ID |
| API_HASH | Telegram API Hash |
| BOT_TOKEN | Bot authentication token |
| OWNER_ID | Admin user's Telegram ID |
| STORAGE_CHAT_ID | Channel ID where movie files are stored |
| DATABASE_PATH | SQLite database file path (default: data.db) |
| DEFAULT_SEND_DELAY | Delay between message sends (default: 2.0 seconds) |
| WAIT_AD_SECONDS | Wait time for non-VIP users (default: 10 seconds) |
| VIP_PRICE_LABEL | Text shown for VIP purchase info |
| BOT_USERNAME | Bot username for generating deep links |