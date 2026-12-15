import asyncio
import logging
from datetime import datetime, timezone

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, ContextTypes
)

from config import CHECK_INTERVAL, WEBSITE_URL
from database import (
    init_db, add_subscriber, remove_subscriber, get_subscribers,
    get_snapshot, save_snapshot, get_state, set_state,
)
from monitor import get_movies

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("cineplex-watchdog")


def format_alert(kind: str, movie: dict, changed_fields=None) -> str:
    lines = [f"🎬 <b>STAR CINEPLEX UPDATE</b>", f"<b>{kind}</b>", ""]
    lines.append(f"🎥 <b>Movie:</b> {movie.get('title', 'Unknown')}")
    if movie.get("release"):
        lines.append(f"📅 <b>Release:</b> {movie['release']}")
    if movie.get("booking"):
        lines.append(f"🎟 <b>Booking:</b> {movie['booking']}")
    if movie.get("showtimes"):
        lines.append("🕒 <b>Showtime:</b>")
        lines.extend(f"• {time}" for time in movie["showtimes"])
    if changed_fields:
        lines.append("")
        lines.append("<b>Changed:</b> " + ", ".join(changed_fields))
    lines.extend(["", f'🔗 <a href="{movie.get("url", WEBSITE_URL)}">View on STAR Cineplex</a>'])
    return "\n".join(lines)


async def send_to_subscribers(app, message: str):
    for chat_id in get_subscribers():
        try:
            await app.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        except Exception:
            logger.exception("Could not send alert to chat %s", chat_id)


async def run_check(app, notify=True):
    # requests is blocking, so run the network request away from the event loop.
    movies = await asyncio.to_thread(get_movies)
    now = datetime.now(timezone.utc).isoformat()
    initialized = get_state("initialized") == "yes"
    added_count = 0
    changed_count = 0

    for movie in movies:
        old = get_snapshot(movie["id"])
        if old is None:
            if initialized and notify:
                added_count += 1
                await send_to_subscribers(app, format_alert("🔥 New Movie Found!", movie))
            save_snapshot(movie["id"], movie)
            continue

        changed = [
            field for field in ("release", "booking", "showtimes", "url")
            if old.get(field) != movie.get(field)
        ]
        if changed:
            changed_count += 1
            if notify:
                await send_to_subscribers(
                    app, format_alert("🔔 Movie Information Updated!", movie, changed)
                )
            save_snapshot(movie["id"], movie)

    set_state("initialized", "yes")
    set_state("last_check", now)
    set_state("last_count", str(len(movies)))
    return len(movies), added_count, changed_count


async def scheduled_check(context: ContextTypes.DEFAULT_TYPE):
    try:
        await run_check(context.application, notify=True)
    except Exception:
        logger.exception("Scheduled website check failed")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    add_subscriber(chat_id)
    await update.message.reply_text(
        "🎬 Cineplex Watchdog is active!\n\n"
        "I'll notify you when detected movie information changes.\n"
        "/check — check the website now\n"
        "/status — monitoring status\n"
        "/stop — stop notifications"
    )


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    remove_subscriber(update.effective_chat.id)
    await update.message.reply_text("Notifications stopped. Send /start to subscribe again.")


async def check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Checking STAR Cineplex…")
    try:
        count, added, changed = await run_check(context.application, notify=True)
        await update.message.reply_text(
            f"Check complete.\nDetected movie entries: {count}\n"
            f"New entries: {added}\nChanged entries: {changed}"
        )
    except Exception as exc:
        logger.exception("Manual check failed")
        await update.message.reply_text(f"Website check failed: {type(exc).__name__}. Please try later.")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    last = get_state("last_check") or "Not checked yet"
    count = get_state("last_count") or "—"
    await update.message.reply_text(
        f"🎬 Cineplex Watchdog\n"
        f"Monitoring: {WEBSITE_URL}\n"
        f"Check interval: {CHECK_INTERVAL} seconds\n"
        f"Subscribers: {len(get_subscribers())}\n"
        f"Last successful check: {last}\n"
        f"Last detected entries: {count}"
    )


async def post_init(app: Application):
    init_db()
    app.job_queue.run_repeating(
        scheduled_check,
        interval=CHECK_INTERVAL,
        first=10,
        name="star-cineplex-monitor",
    )


def main():
    import os
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN is missing. Set it in your .env file.")
    app = Application.builder().token(token).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("check", check))
    app.add_handler(CommandHandler("status", status))
    logger.info("Starting Cineplex Watchdog; interval=%s seconds", CHECK_INTERVAL)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
