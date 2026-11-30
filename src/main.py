import requests
from bs4 import BeautifulSoup
import time
import os
import logging
import sys
from datetime import datetime, timezone

# Config
URL = "https://openlm.ai/chatbot-arena/"
# Read webhook + interval from env
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
# Default: check every 4 hours (seconds)
CHECK_INTERVAL_SECONDS = int(os.environ.get("CHECK_INTERVAL_SECONDS", 4 * 60 * 60))
STATE_FILE = "/app/data/last_top_model.txt"  # Inside the container
 
# Discord embed config
WEBHOOK_USERNAME = "Arena Monitor"
WEBHOOK_AVATAR_URL = "https://cdn.iconscout.com/icon/free/png-256/free-notifications-1780874-1514189.png"
EMBED_THUMBNAIL_URL = "https://cdn-icons-png.flaticon.com/512/8910/8910794.png"
EMBED_COLOR_HEX = "E67E22"  # Hex color (without #)
EMBED_COLOR_DECIMAL = int(EMBED_COLOR_HEX, 16)  # Discord expects an int

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def get_current_top_model():
    """Fetch the Chatbot Arena page and return the current #1 model name."""
    try:
        headers = {  # Some sites dislike the default Requests user-agent
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(URL, headers=headers, timeout=30)
        response.raise_for_status()  # 4xx/5xx

        soup = BeautifulSoup(response.text, 'lxml')

        def _clean_model_name(name: str | None) -> str | None:
            if not name:
                return None
            model_name = name.strip()
            if model_name and len(model_name) > 1 and not model_name[0].isalnum():
                model_name = model_name[1:].strip()
            return model_name or None

        def _extract_model_from_row(row):
            cells = row.find_all(['td', 'th'])
            if len(cells) < 2:
                return None
            return _clean_model_name(cells[1].get_text(" ", strip=True))

        # Older layout: had a "Full Leaderboard" details block.
        full_leaderboard_summary = soup.find('summary', string=lambda t: t and 'Full Leaderboard' in t)
        if full_leaderboard_summary:
            details_tag = full_leaderboard_summary.find_parent('details')
            if details_tag:
                leaderboard_table = details_tag.find('table', class_='sortable')
                if leaderboard_table:
                    tbody = leaderboard_table.find('tbody')
                    if tbody:
                        first_row = tbody.find('tr')
                        if first_row:
                            first_cell = first_row.find('td')
                            if first_cell:
                                link = first_cell.find('a')
                                model_name = _clean_model_name(link.text if (link and link.text) else first_cell.get_text(" ", strip=True))
                                if model_name:
                                    logging.info(f"Found model via legacy 'Full Leaderboard' DOM: {model_name}")
                                    return model_name

        # Current layout: find the leaderboard-like table and grab the first row
        # that is marked with a trophy/medal.
        trophy_markers = ("🏆", "🥇", "🥈", "🥉")

        for table in soup.find_all('table'):
            rows = table.find_all('tr')
            if not rows:
                continue

            # Best case: the first cell contains the trophy/medal.
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) < 2:
                    continue
                first_cell_text = cells[0].get_text(" ", strip=True)
                if any(marker in first_cell_text for marker in trophy_markers):
                    model_name = _extract_model_from_row(row)
                    if model_name:
                        logging.info(f"Found model via trophy/medal table row: {model_name}")
                        return model_name

            # Last resort: first data row with 2+ columns.
            for row in rows:
                if row.find('td') is None:
                    continue
                model_name = _extract_model_from_row(row)
                if model_name:
                    logging.info(f"Found model via first data row fallback: {model_name}")
                    return model_name

        logging.error("Could not find a leaderboard table or extract the top model from the page.")
        return None

    except requests.exceptions.RequestException as e:
        logging.error(f"Error fetching URL {URL}: {e}")
        return None
    except Exception as e:
        logging.error(f"Unexpected error during parsing: {e}")
        return None

def load_previous_top_model():
    """Load the last-seen #1 model from disk (if present)."""
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, 'r') as f:
                return f.read().strip()
        else:
             os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
             logging.info(f"State file {STATE_FILE} not found; creating directory.")
    except IOError as e:
        logging.error(f"Error reading state file {STATE_FILE}: {e}")
    return None

def save_current_top_model(model_name):
    """Persist the current #1 model to disk."""
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, 'w') as f:
            f.write(model_name)
        logging.info(f"New top model '{model_name}' saved to {STATE_FILE}")
    except IOError as e:
        logging.error(f"Error writing to state file {STATE_FILE}: {e}")

def send_discord_notification(notification_type, **kwargs):
    """Send a Discord webhook embed for a start/change event."""
    if not DISCORD_WEBHOOK_URL:
        logging.error("DISCORD_WEBHOOK_URL is not set. Cannot send notification.")
        return

    payload = {
        "username": WEBHOOK_USERNAME,
        "avatar_url": WEBHOOK_AVATAR_URL,
        "embeds": []
    }
    embed = {
        "color": EMBED_COLOR_DECIMAL,
        "thumbnail": {"url": EMBED_THUMBNAIL_URL},
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    if notification_type == 'change':
        new_model = kwargs.get('new_model', 'Unknown')
        old_model = kwargs.get('old_model', 'Unknown')
        embed["title"] = "✨ New #1 Champion on Chatbot Arena! ✨"
        embed["description"] = (
            f"Heads up! 🚀 The leaderboard has a new king!\n\n"
            f"🥇 **{new_model}** just dethroned _{old_model}_ to claim the top spot.\n\n"
            f"🔗 Stay updated, check the rankings:\n{URL}"
        )
    elif notification_type == 'start':
        current_model = kwargs.get('current_model', 'Unknown')
        embed["title"] = "🤖 Monitoring Started 🤖"
        embed["description"] = (
            f"Monitoring Chatbot Arena leaderboard.\n\n"
            f"Current #1: **{current_model}**\n\n"
            f"I will notify you if the champion changes!\n"
            f"Leaderboard: {URL}"
        )
    else:
        logging.warning(f"Unknown notification type: {notification_type}")
        return # Don't send anything for unknown types

    payload["embeds"].append(embed)

    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=15)
        response.raise_for_status()
        logging.info(f"Discord '{notification_type}' notification sent successfully.")
    except requests.exceptions.RequestException as e:
        logging.error(f"Error sending Discord notification: {e}")
        # If Discord returns a body, it can be useful for debugging.
        if e.response is not None:
            logging.error(f"Response status: {e.response.status_code}")
            logging.error(f"Response text: {e.response.text}")


# --- Main loop ---
if __name__ == "__main__":
    if not DISCORD_WEBHOOK_URL:
        logging.error("Environment variable DISCORD_WEBHOOK_URL is required.")
        sys.exit(1)

    logging.info(f"Chatbot Arena Monitor started. Check interval: {CHECK_INTERVAL_SECONDS} seconds.")

    while True:
        logging.info("Checking for new top model...")
        previous_top_model = load_previous_top_model()
        current_top_model = get_current_top_model()

        if current_top_model:
            if previous_top_model is None:
                logging.info(f"First run detected. Current top model: '{current_top_model}'. Saving state...")
                # First run: announce what we're tracking.
                send_discord_notification('start', current_model=current_top_model)
                save_current_top_model(current_top_model)
            elif current_top_model != previous_top_model:
                logging.info(f"New top model detected! Old: '{previous_top_model}', New: '{current_top_model}'")
                # Champion changed: notify and update state.
                send_discord_notification('change', new_model=current_top_model, old_model=previous_top_model)
                save_current_top_model(current_top_model)
            else:
                logging.info(f"Current top model '{current_top_model}' is unchanged.")
        else:
            logging.warning("Could not determine the current top model. Skipping check.")

        logging.info(f"Waiting for {CHECK_INTERVAL_SECONDS} seconds before next check...")
        time.sleep(CHECK_INTERVAL_SECONDS)