# Cineplex Watchdog 🎬

A Telegram bot that monitors the official STAR Cineplex website and sends alerts for detected movie information changes.

## Features

- Telegram commands: `/start`, `/stop`, `/check`, `/status`
- SQLite storage for subscribers and previously detected movie data
- Alerts for newly detected movies and changes to release, booking, or showtime fields
- Docker support and persistent database storage
- Telegram token is read from environment variables; never commit `.env`

## Important scraper limitation

The official website's live HTML/API structure has not yet been verified in this project. The scraper currently reads Movie/ScreeningEvent JSON-LD and supports optional CSS selectors. Some booking and showtime data may be loaded dynamically by JavaScript and therefore may not appear in the initial HTML.

Before relying on alerts, inspect the live page and configure `MOVIE_CARD_SELECTOR` and `TITLE_SELECTOR` if needed. Do not assume a selector without verifying it. Respect the website's access policy; the default check interval is 5 minutes and the code enforces a 60-second minimum.

## Run locally (Windows)

1. Install Python 3.11 or newer.
2. Open this folder in VS Code.
3. Create a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

4. Install packages:

   ```powershell
   pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env`, then add your Telegram BotFather token to `BOT_TOKEN`.
6. Open Telegram, send `/start` to your bot.
7. Start the program:

   ```powershell
   py bot.py
   ```

The first successful check seeds the database and does not send old movies as new alerts. Subsequent detected changes can trigger messages.

## Docker

1. Create `.env` from `.env.example` and set `BOT_TOKEN`.
2. Run:

   ```bash
   docker compose up -d --build
   ```

3. View logs:

   ```bash
   docker compose logs -f
   ```

4. Stop:

   ```bash
   docker compose down
   ```

The `./data` directory stores the SQLite database and should be kept persistent.

## Security

- Never put the real token in GitHub.
- Keep `.env` private; it is ignored by Git.
- If a token is accidentally exposed, revoke it through BotFather and create a new one.
