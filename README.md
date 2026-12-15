# Cineplex Watchdog 🎬

A Telegram bot that monitors the official STAR Cineplex website and sends alerts for detected movie information changes.

## Features

- Telegram commands: `/start`, `/stop`, `/check`, `/status`, `/nowshowing` and `/movies`
- `/nowshowing` lists the movie titles detected on the official Now Showing catalogue page and reports the detected count.
- SQLite storage for subscribers and previously detected movie data
- Alerts for newly detected movies and changes to release, booking, or showtime fields
- Docker support and persistent database storage
- Telegram token is read from environment variables; never commit `.env`

## Important scraper limitation

The official website may render its catalogue with JavaScript. The reader currently checks the HTML/JSON-LD returned to a basic HTTP request and supports optional CSS selectors. If the Now Showing page returns no titles, that does not mean there are no movies showing; the live page's JavaScript/API needs to be inspected and the reader updated for that data source.

Respect the website's access policy. The default monitoring interval is 5 minutes and the code enforces a 60-second minimum.

## Run locally (Windows)

1. Install Python 3.11 or newer.
2. Create a virtual environment and activate it.
3. Install packages with `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and set `BOT_TOKEN`.
5. Open Telegram and send `/start` to the bot.
6. Start the program with `py bot.py`.

The first successful monitoring check seeds the database and does not send old movies as new alerts.

## Docker

1. Create `.env` from `.env.example` and set `BOT_TOKEN`.
2. Run `docker compose up -d --build`.
3. View logs with `docker compose logs -f`.
4. Stop with `docker compose down`.

The `./data` directory stores the SQLite database and should be kept persistent.

## Security

- Never put the real token in GitHub.
- Keep `.env` private; it is ignored by Git.
- If a token is accidentally exposed, revoke it through BotFather and create a new one.
