import asyncio
import logging
from datetime import datetime, timezone

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, ContextTypes
)

from config import CHECK_INTERVAL, WEBSITE_URL, NOW_SHOWING_URL
from database import (
    init_db, add_subscriber, remove_subscriber, get_subscribers,
    get_snapshot, save_snapshot, get_state, set_state,
)
from monitor import get_movies, get_now_showing_movies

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
        "/nowshowing — list movies currently shown on the website\n"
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


async def now_showing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🎬 Checking the STAR Cineplex Now Showing catalogue…")
    try:
        movies = await asyncio.to_thread(get_now_showing_movies)
        if not movies:
            await update.message.reply_text(
                "I couldn't read any movie titles from the Now Showing page.\n\n"
                "The website may load its movie list with JavaScript, which this basic "
                "HTML reader cannot see yet. The result does NOT mean zero movies are showing. "
                "The page's live HTML/API needs to be inspected before the list can be made reliable."
            )
            return

        lines = [
            f"🎬 STAR CINEPLEX — NOW SHOWING",
            f"Detected movies: {len(movies)}",
            "",
        ]
        for index, movie in enumerate(movies, start=1):
            lines.append(f"{index}. {movie['title']}")
        lines.extend(["", f"Source: {NOW_SHOWING_URL}"])
        message = "\n".join(lines)

        # Telegram messages have a 4096-character limit.
        for start_index in range(0, len(message), 3800):
            await update.message.reply_text(message[start_index:start_index + 3800], disable_web_page_preview=True)
    except Exception as exc:
        logger.exception("Now Showing request failed")
        await update.message.reply_text(
            f"Could not read the Now Showing page ({type(exc).__name__}). Please try again later."
        )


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
    app.add_handler(CommandHandler("nowshowing", now_showing))
    app.add_handler(CommandHandler("movies", now_showing))
    app.add_handler(CommandHandler("status", status))
    logger.info("Starting Cineplex Watchdog; interval=%s seconds", CHECK_INTERVAL)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
