# 🤖 Chatbot Arena #1 Model Monitor

This project monitors the [Chatbot Arena Leaderboard](https://openlm.ai/chatbot-arena/) and sends a notification to a Discord channel via a webhook whenever the #1 ranked model changes. ✨

## ✨ Features

*   📊 Periodically checks the leaderboard (default: every 4 hours).
*   💬 Sends Discord notifications (using rich embeds!) when the top model changes.
*   🐳 Packaged as a Docker container for easy deployment.
*   💾 Uses a persistent volume to store the state (last known top model) across restarts.

## ⚙️ Configuration

The container is configured using environment variables:

| Variable                   | Description                                                               | Default Value         |
|----------------------------|---------------------------------------------------------------------------|-----------------------|
| `DISCORD_WEBHOOK_URL`      | **(Required)** The URL of the Discord webhook to send notifications to.   | N/A                   |
| `CHECK_INTERVAL_SECONDS`   | (Optional) The interval in seconds between checks.                        | `14400` (4 hours)     |

## 🚀 Deployment

You can deploy this container in two ways: via Docker Compose / Portainer Stacks or directly through the Docker CLI.

### Option 1: ☁️ Deployment with Portainer (via Stack)

1.  **🔗 Get a Discord Webhook URL:** Go to your Discord server -> Server Settings -> Integrations -> Webhooks -> New Webhook. Copy the URL. Treat this URL as sensitive information!
2.  **🏗️ Create a Stack in Portainer:**
    *   Log in to Portainer.
    *   Go to Stacks > + Add stack.
    *   Give it a name (e.g., `chatbot-monitor`).
    *   Choose "Web editor".
    *   Paste the following `docker-compose.yml` content into the editor:

    ```yaml
    version: '3.8'

    services:
      chatbot-arena-monitor:
        image: ghcr.io/programmer584/chatbot-arena-monitor:latest
        container_name: chatbot-arena-monitor
        restart: unless-stopped
        environment:
          # Replace with your REAL Discord Webhook URL
          DISCORD_WEBHOOK_URL: 'YOUR_DISCORD_WEBHOOK_URL_HERE'
          # Optional: Uncomment and adjust interval (in seconds)
          # CHECK_INTERVAL_SECONDS: '7200' # Example: every 2 hours
        volumes:
          # Use a named volume for persistence
          - chatbot-state:/app/data
        logging:
          driver: "json-file"
          options:
            max-size: "10m" # Max log file size
            max-file: "3"   # Number of log files to keep

    volumes:
      # Define the named volume so Portainer manages it
      chatbot-state:
    ```
3.  **✏️ Adjust & Deploy:**
    *   **Replace `'YOUR_DISCORD_WEBHOOK_URL_HERE'`** with your actual webhook URL.
    *   Click "Deploy the stack".

Portainer will download the image and start the container. The status is stored in the `chatbot-state` volume.

### Option 2: 💻 Deployment via Docker CLI

1.  **🐳 Ensure Docker is installed** on your system.
2.  **🔗 Get a Discord Webhook URL:** (See step 1 in the Portainer instructions).
3.  **▶️ Run the following command in your terminal:**

    ```bash
    docker run -d \
      --name chatbot-arena-monitor \
      --restart unless-stopped \
      -e DISCORD_WEBHOOK_URL='YOUR_DISCORD_WEBHOOK_URL_HERE' \
      # Optional: Add this line to adjust the interval (e.g., every 2 hours)
      # -e CHECK_INTERVAL_SECONDS='7200' \
      -v chatbot-state:/app/data \
      ghcr.io/programmer584/chatbot-arena-monitor:latest
    ```

4.  **✏️ Adjust:**
    *   **Replace `'YOUR_DISCORD_WEBHOOK_URL_HERE'`** with your actual webhook URL.
    *   Optionally modify `CHECK_INTERVAL_SECONDS` or remove the line to use the default (4 hours).

## ©️ License

This project is licensed under the [GNU General Public License v3.0](LICENSE).
