import requests
from bs4 import BeautifulSoup
import time
import os
import logging
import sys
from datetime import datetime

# Configuration
URL = "https://openlm.ai/chatbot-arena/"
# Get webhook URL and interval from environment variables
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL")
# Default check every 4 hours (in seconds)
CHECK_INTERVAL_SECONDS = int(os.environ.get("CHECK_INTERVAL_SECONDS", 4 * 60 * 60))
STATE_FILE = "/app/data/last_top_model.txt" # Path inside the container
 
# Discord Embed Configuration
WEBHOOK_USERNAME = "Arena Monitor"
WEBHOOK_AVATAR_URL = "https://cdn.iconscout.com/icon/free/png-256/free-notifications-1780874-1514189.png"
EMBED_THUMBNAIL_URL = "https://cdn-icons-png.flaticon.com/512/8910/8910794.png"
EMBED_COLOR_HEX = "E67E22" # Hex color code (without #)
EMBED_COLOR_DECIMAL = int(EMBED_COLOR_HEX, 16) # Convert hex to decimal integer for Discord API

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def get_current_top_model():
    """Fetches the Chatbot Arena page and parses the top model."""
    try:
        headers = { # Some sites block default Python requests user agent
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(URL, headers=headers, timeout=30)
        response.raise_for_status() # Raise an error for bad status codes (4xx or 5xx)

        soup = BeautifulSoup(response.text, 'lxml') # Using lxml parser

        full_leaderboard_summary = soup.find('summary', string=lambda t: t and 'Full Leaderboard' in t)
        if not full_leaderboard_summary:
            logging.error("Could not find the 'Full Leaderboard' summary tag.")
            return None

        details_tag = full_leaderboard_summary.find_parent('details')
        if not details_tag:
             logging.error("Could not find the parent 'details' tag of the summary.")
             return None

        leaderboard_table = details_tag.find('table', class_='sortable')
        if not leaderboard_table:
            logging.error("Could not find the sortable table within the details tag.")
            return None

        tbody = leaderboard_table.find('tbody')
        if not tbody:
            logging.error("Could not find the tbody in the table.")
            return None

        first_row = tbody.find('tr')
        if not first_row:
            logging.error("Could not find the first row (tr) in tbody.")
            return None

        first_cell = first_row.find('td')
        if not first_cell:
            logging.error("Could not find the first cell (td) in the first row.")
            return None

        link = first_cell.find('a')
        if link and link.text:
            model_name = link.text.strip()
            if model_name and len(model_name) > 1 and not model_name[0].isalnum():
                 model_name = model_name[1:].strip()
            logging.info(f"Found model in link: {model_name}")
            return model_name
        else:
            raw_text = first_cell.get_text(strip=True)
            if raw_text and len(raw_text) > 1 and not raw_text[0].isalnum():
                 model_name = raw_text[1:].strip()
            else:
                 model_name = raw_text
            logging.info(f"Found model via fallback cell text: {model_name}")
            return model_name if model_name else None

    except requests.exceptions.RequestException as e:
        logging.error(f"Error fetching URL {URL}: {e}")
        return None
    except Exception as e:
        logging.error(f"Unexpected error during parsing: {e}")
        return None

def load_previous_top_model():
    """Loads the last known top model from the state file."""
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, 'r') as f:
                return f.read().strip()
        else:
             os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
             logging.info(f"State file {STATE_FILE} not found, creating directory.")
    except IOError as e:
        logging.error(f"Error reading state file {STATE_FILE}: {e}")
    return None

def save_current_top_model(model_name):
    """Saves the current top model to the state file."""
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, 'w') as f:
            f.write(model_name)
        logging.info(f"New top model '{model_name}' saved to {STATE_FILE}")
    except IOError as e:
        logging.error(f"Error writing to state file {STATE_FILE}: {e}")

def send_discord_notification(notification_type, **kwargs):
    """Sends a rich embed notification to the Discord webhook."""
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
        "timestamp": datetime.utcnow().isoformat() # Add a timestamp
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
        response = requests.post(DISCORD_WEBHOOK_URL, json=payload, timeout=15) # Increased timeout slightly
        response.raise_for_status()
        logging.info(f"Discord '{notification_type}' notification sent successfully.")
    except requests.exceptions.RequestException as e:
        logging.error(f"Error sending Discord notification: {e}")
        # Log response body if available and helpful (e.g., for 4xx errors)
        if e.response is not None:
            logging.error(f"Response status: {e.response.status_code}")
            logging.error(f"Response text: {e.response.text}")


# --- Main logic ---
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
                # Send initial notification using the new embed format
                send_discord_notification('start', current_model=current_top_model)
                save_current_top_model(current_top_model)
            elif current_top_model != previous_top_model:
                logging.info(f"New top model detected! Old: '{previous_top_model}', New: '{current_top_model}'")
                # Send change notification using the new embed format
                send_discord_notification('change', new_model=current_top_model, old_model=previous_top_model)
                save_current_top_model(current_top_model)
            else:
                logging.info(f"Current top model '{current_top_model}' is unchanged.")
        else:
            logging.warning("Could not determine the current top model. Skipping check.")

        logging.info(f"Waiting for {CHECK_INTERVAL_SECONDS} seconds before next check...")
        time.sleep(CHECK_INTERVAL_SECONDS)