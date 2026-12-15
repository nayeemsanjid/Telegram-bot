import os
from dotenv import load_dotenv

load_dotenv()

WEBSITE_URL = os.getenv("WEBSITE_URL", "https://starcineplex.com/")
NOW_SHOWING_URL = os.getenv(
    "NOW_SHOWING_URL",
    "https://starcineplex.com/movies?status=now-showing"
)
# Be respectful to the website. Increase only if the site's policy permits it.
CHECK_INTERVAL = max(60, int(os.getenv("CHECK_INTERVAL", "300")))
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "20"))
USER_AGENT = os.getenv(
    "USER_AGENT",
    "CineplexWatchdog/1.0 (personal movie availability notifier)"
)
DB_PATH = os.getenv("DB_PATH", "data/cineplex.db")

# Optional CSS selectors. Configure only after inspecting the live page HTML.
MOVIE_CARD_SELECTOR = os.getenv("MOVIE_CARD_SELECTOR", "").strip()
TITLE_SELECTOR = os.getenv("TITLE_SELECTOR", "").strip()
