<div align="center">

![FurBot Banner](assets/banner.jpg)

# FurBot — Instagram Former Username Remover

**by w4simg & tsukiziro**

![Status](https://img.shields.io/badge/status-not%20working-red)
![Python](https://img.shields.io/badge/python-3.x-blue)

</div>

> [!WARNING]
> **Currently Not Working:** This tool and Telegram bot are **not working right now**. Instagram's endpoints or behavior may have changed, or the service is currently broken. Use at your own risk and expect failures until updated.

A Python tool and Telegram bot designed to clear Instagram's **Former Usernames** history by rapidly rotating profile pictures using an authenticated Instagram `sessionid`.

---

## Features

- **Core Engine (`former_username_remover.py`)**
  - Validates Instagram `sessionid` and fetches account username and CSRF token.
  - Preloads rotation images into memory and backs up/restores the original profile picture.
  - Rotates profile pictures (default: 150 changes) with progress tracking and stop-signal support.
- **Telegram Bot (`bot.py`)**
  - Interactive welcome card, live progress updates, and task cancellation.
  - Daily usage limit tracking (2 free uses/day) and VIP membership management.
  - Admin panel, user broadcasting, and VIP grant/revoke commands.
  - Lightweight Flask keep-awake health check server (`/`).
- **Database (`database.py`)**
  - MongoDB Atlas support with automatic thread-safe local JSON fallback (`db_fallback.json`).

## Project Structure

| File | Description |
| :--- | :--- |
| `bot.py` | Telegram bot entrypoint and Flask keep-awake server |
| `former_username_remover.py` | Core `UsernameRemover` engine and CLI |
| `former username remover.py` | CLI wrapper entrypoint |
| `database.py` | MongoDB Atlas + local JSON fallback manager |
| `requirements.txt` | Python dependencies |
| `.env.example` | Environment variable template |
| `Procfile` / `render.yaml` | Render deployment configuration |

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your values:
   - `BOT_TOKEN` — Telegram Bot Token from `@BotFather`
   - `ADMIN_ID` — Admin Telegram User ID
   - `MONGO_URI` — MongoDB connection string (falls back to `db_fallback.json` if unreachable)
   - `WELCOME_IMG_URLS` — Comma-separated image URLs for the `/start` welcome banner
   - `PFP_URLS` — Comma-separated image URLs used for profile picture rotation

## Usage

### Telegram Bot
```bash
python bot.py
```

**User Commands:**
- `/start` or `/help` — Welcome menu & profile card
- `/run` — Start former username removal
- `/prices` — View VIP membership plans
- `/myid` — View your Telegram User ID
- `/stop` — Stop active task

**Admin Commands:**
- `/admin` — Admin management panel
- `/broadcast` — Broadcast a message to all users
- `/grant` — Grant VIP access
- `/revoke` — Revoke VIP access
- `/viplist` — List VIP users

### CLI Mode
```bash
python former_username_remover.py
```
Or:
```bash
python "former username remover.py"
```

## Deployment (Render)

The repository includes `Procfile` (`web: python bot.py`) and `render.yaml` for deploying on Render. Set `BOT_TOKEN`, `ADMIN_ID`, `MONGO_URI`, `WELCOME_IMG_URLS`, and `PFP_URLS` in your Render dashboard.
