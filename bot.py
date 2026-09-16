"""
Telegram Bot for Instagram Former Username Remover
by w4simg and tsukiziro

Features:
  - Welcome Profile Card matching custom UI layout
  - MongoDB Atlas Connection
  - Daily Usage Limit Tracking (2 Free Uses / Day)
  - Admin-only buttons & Admin Broadcast System
  - Telegram / Command Menu Setup
  - Pricing & Membership Plans
"""

import os
import sys
import time
import logging
import threading
import telebot
from telebot import types

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from former_username_remover import UsernameRemover
from database import db

import random

# Configuration
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN or BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
    print("====================================================")
    print("      INSTAGRAM USERNAME REMOVER BOT - CONFIG       ")
    print("====================================================")
    BOT_TOKEN = input("Enter your Telegram Bot Token (from @BotFather): ").strip()
    if not BOT_TOKEN:
        print("[ERROR] Bot token is required. Exiting.")
        sys.exit(1)

ADMIN_ID = int(os.getenv("ADMIN_ID", "1447828370"))
raw_welcome_urls = os.getenv("WELCOME_IMG_URLS", "")
WELCOME_IMG_URLS = [u.strip() for u in raw_welcome_urls.split(",") if u.strip()]

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# Active user state and running job threads
USER_STATE = {}
STOP_FLAGS = {}
RUNNING_JOBS = {}


# --- COMMAND MENU SETUP ---

def setup_bot_commands():
    user_commands = [
        types.BotCommand("start", "👋 Welcome Menu & Profile Card"),
        types.BotCommand("run", "📷 Start Former Username Removal"),
        types.BotCommand("prices", "💰 View VIP Membership Plans"),
        types.BotCommand("myid", "🆔 View Your Telegram User ID"),
        types.BotCommand("stop", "🛑 Stop Active Task"),
    ]
    try:
        bot.set_my_commands(user_commands, scope=types.BotCommandScopeDefault())
    except Exception as e:
        print(f"[WARN] Failed to set default commands: {e}")

    admin_commands = user_commands + [
        types.BotCommand("admin", "👑 Admin Management Panel"),
        types.BotCommand("broadcast", "📢 Broadcast Message to All Users"),
        types.BotCommand("grant", "➕ Grant VIP Access"),
        types.BotCommand("revoke", "➖ Revoke VIP Access"),
        types.BotCommand("viplist", "📋 List VIP Users"),
    ]
    try:
        bot.set_my_commands(admin_commands, scope=types.BotCommandScopeChat(ADMIN_ID))
    except Exception as e:
        print(f"[WARN] Failed to set admin commands scope: {e}")


def get_progress_bar(current, total, length=15):
    if total <= 0:
        return "░" * length
    percent = min(1.0, current / total)
    filled = int(percent * length)
    return "█" * filled + "░" * (length - filled)


# --- COMMAND HANDLERS ---

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    first_name = message.from_user.first_name or "User"
    username = message.from_user.username or "N/A"
    send_welcome_card(chat_id, user_id, first_name, username)


def send_welcome_card(chat_id, user_id, first_name, username, message_id=None):
    # Register user in DB
    db.register_user(user_id, username, first_name)

    used, remaining = db.get_daily_usage(user_id)

    if user_id == ADMIN_ID:
        status_str = "👑 <b>Admin (Unlimited)</b>"
    elif db.is_vip(user_id):
        status_str = "👑 <b>VIP (Unlimited)</b>"
    else:
        status_str = f"🆓 <b>Free (Remaining: {remaining}/2)</b>"

    text = (
        f"👋 <b>Welcome {first_name}!</b>\n\n"
        f"• <b>Name:</b> {first_name}\n"
        f"• <b>Username:</b> @{username}\n"
        f"• <b>ID:</b> <code>{user_id}</code>\n"
        f"• <b>Status:</b> {status_str}\n\n"
        f"📌 <b>Please select an option:</b>"
    )

    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_remover = types.InlineKeyboardButton("📷 Username Remover", callback_data="cmd_start_remover")
    btn_info = types.InlineKeyboardButton("ℹ️ Info", callback_data="cmd_info")
    btn_prices = types.InlineKeyboardButton("💰 Prices", callback_data="cmd_prices")

    markup.add(btn_remover)
    markup.add(btn_info, btn_prices)

    # Show Admin Panel button ONLY for Admin
    if user_id == ADMIN_ID:
        btn_admin = types.InlineKeyboardButton("👑 Admin Panel", callback_data="cmd_admin")
        markup.add(btn_admin)

    if message_id:
        try:
            bot.edit_message_caption(caption=text, chat_id=chat_id, message_id=message_id, reply_markup=markup)
            return
        except Exception:
            try:
                bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, reply_markup=markup)
                return
            except Exception:
                pass

    if WELCOME_IMG_URLS:
        photo_url = random.choice(WELCOME_IMG_URLS)
        try:
            bot.send_photo(chat_id, photo=photo_url, caption=text, reply_markup=markup)
            return
        except Exception as e:
            print(f"[WARN] Failed to send welcome photo: {e}")

    bot.send_message(chat_id, text, reply_markup=markup)


@bot.message_handler(commands=['myid'])
def handle_myid_command(message):
    bot.send_message(
        message.chat.id,
        f"🆔 <b>Your Telegram User ID:</b> <code>{message.from_user.id}</code>"
    )


@bot.message_handler(commands=['prices'])
def handle_prices_command(message):
    show_prices_card(message.chat.id)


def show_prices_card(chat_id, message_id=None):
    text = (
        "💰 <b>Membership Plans & Pricing</b>\n\n"
        "🆓 <b>FREE User:</b>\n"
        "• Former Username Remover: <b>2 uses/day</b>\n\n"
        "👑 <b>VIP Membership:</b>\n"
        "• Former Username Remover: <b>Unlimited</b>\n"
        "• Priority Processing & Auto-Restore\n"
        "• 24/7 Unlimited Usage\n\n"
        "💳 <b>VIP Prices:</b>\n"
        "• <b>7 Days:</b> 9$\n"
        "• <b>15 Days:</b> 17$\n"
        "• <b>1 Month:</b> 35$\n"
        "• <b>2 Months:</b> 72$\n"
        "• <b>3 Months:</b> 135$\n\n"
        "📞 <b>Contact to Buy:</b> @w4simg / @tsukiziro"
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_contact = types.InlineKeyboardButton("💬 Buy VIP (@w4simg)", url="https://t.me/w4simg")
    btn_back = types.InlineKeyboardButton("🔙 Back", callback_data="cmd_back_main")
    markup.add(btn_contact, btn_back)

    if message_id:
        try:
            bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id, text, reply_markup=markup)


def show_info_card(chat_id, message_id=None):
    text = (
        "ℹ️ <b>About Former Username Remover</b>\n"
        "<i>by w4simg & tsukiziro</i>\n\n"
        "This bot can remove instagram former username count through changing profile pictures and other process.\n\n"
        "✨ <b>Features:</b>\n"
        "• Auto-Restoration of original profile picture.\n"
        "• Pre-cached image rotation.\n"
        "• Real-time Telegram progress bar updates.\n"
        "• Support for custom change counts.\n\n"
        "📞 <b>Support & Inquiries:</b> @w4simg / @tsukiziro"
    )
    markup = types.InlineKeyboardMarkup()
    btn_back = types.InlineKeyboardButton("🔙 Back", callback_data="cmd_back_main")
    markup.add(btn_back)

    if message_id:
        try:
            bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id, text, reply_markup=markup)


# --- ADMIN COMMANDS & BROADCAST ---

@bot.message_handler(commands=['admin'])
def handle_admin_command(message):
    if message.from_user.id != ADMIN_ID:
        bot.send_message(message.chat.id, "❌ Only Bot Owner can access the Admin Panel.")
        return
    show_admin_panel(message.chat.id)


@bot.message_handler(commands=['grant'])
def handle_grant_command(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(message.chat.id, "Usage: <code>/grant &lt;user_id&gt;</code>")
        return
    target_id = int(parts[1])
    db.grant_vip(target_id, granted_by=ADMIN_ID)
    bot.send_message(message.chat.id, f"✅ <b>Granted VIP access to user ID:</b> <code>{target_id}</code>")
    try:
        bot.send_message(target_id, "🎉 <b>Congratulations!</b> You have been granted VIP access by Admin!")
    except Exception:
        pass


@bot.message_handler(commands=['revoke'])
def handle_revoke_command(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        bot.send_message(message.chat.id, "Usage: <code>/revoke &lt;user_id&gt;</code>")
        return
    target_id = int(parts[1])
    if target_id == ADMIN_ID:
        bot.send_message(message.chat.id, "❌ Cannot revoke Admin.")
        return
    db.revoke_vip(target_id)
    bot.send_message(message.chat.id, f"🗑️ <b>Revoked VIP access for user ID:</b> <code>{target_id}</code>")


@bot.message_handler(commands=['viplist'])
def handle_viplist_command(message):
    if message.from_user.id != ADMIN_ID:
        return
    vips = db.list_vips()
    text = f"<b>👑 VIP User List ({len(vips)}):</b>\n\n"
    for v in vips:
        role = "👑 Admin" if v == ADMIN_ID else "⭐ VIP"
        text += f"• <code>{v}</code> - {role}\n"
    bot.send_message(message.chat.id, text)


@bot.message_handler(commands=['broadcast'])
def handle_broadcast_command(message):
    if message.from_user.id != ADMIN_ID:
        return

    # Check if replying to a message or has text
    if message.reply_to_message:
        b_msg = message.reply_to_message
        is_reply = True
    else:
        parts = message.text.split(maxsplit=1)
        if len(parts) < 2:
            bot.send_message(
                message.chat.id,
                "📢 <b>Broadcast Usage:</b>\n"
                "• <code>/broadcast Your message text here</code>\n"
                "• Or reply to any photo/text message with <code>/broadcast</code>"
            )
            return
        b_text = parts[1]
        is_reply = False

    user_ids = db.get_all_user_ids()
    bot.send_message(message.chat.id, f"⏳ <b>Starting Broadcast to {len(user_ids)} users...</b>")

    success = 0
    failed = 0

    for uid in user_ids:
        try:
            if is_reply:
                bot.copy_message(chat_id=uid, from_chat_id=message.chat.id, message_id=b_msg.message_id)
            else:
                bot.send_message(uid, f"📢 <b>Announcement:</b>\n\n{b_text}")
            success += 1
            time.sleep(0.05)  # Telegram API rate limit protection
        except Exception:
            failed += 1

    bot.send_message(
        message.chat.id,
        f"✅ <b>Broadcast Completed!</b>\n"
        f"• Successful: <b>{success}</b>\n"
        f"• Failed / Blocked: <b>{failed}</b>"
    )


def show_admin_panel(chat_id):
    stats = db.get_stats()
    text = (
        "<b>👑 Admin Management Panel</b>\n"
        "<i>by w4simg & tsukiziro</i>\n\n"
        f"📊 <b>Total Process Runs:</b> {stats['total_runs']}\n"
        f"🔄 <b>Total PFP Changes:</b> {stats['total_changes']}\n"
        f"👥 <b>Total Bot Users:</b> {stats['total_users']}\n"
        f"⭐ <b>VIP Users:</b> {stats['total_vips']}\n"
        f"💾 <b>Database Engine:</b> {stats['storage']}\n\n"
        "Select an administrative action below:"
    )

    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_grant = types.InlineKeyboardButton("➕ Grant VIP", callback_data="admin_grant_prompt")
    btn_revoke = types.InlineKeyboardButton("➖ Revoke VIP", callback_data="admin_revoke_prompt")
    btn_list = types.InlineKeyboardButton("📋 VIP List", callback_data="admin_list_vips")
    btn_bc = types.InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast_prompt")
    btn_close = types.InlineKeyboardButton("❌ Close", callback_data="admin_close")

    markup.add(btn_grant, btn_revoke)
    markup.add(btn_list, btn_bc)
    markup.add(btn_close)

    bot.send_message(chat_id, text, reply_markup=markup)


# --- CALLBACK QUERY HANDLER ---

@bot.callback_query_handler(func=lambda call: True)
def handle_all_callbacks(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    data = call.data

    if data == "cmd_prices":
        bot.answer_callback_query(call.id)
        show_prices_card(chat_id, message_id=call.message.message_id)

    elif data == "cmd_info":
        bot.answer_callback_query(call.id)
        show_info_card(chat_id, message_id=call.message.message_id)

    elif data == "cmd_back_main":
        bot.answer_callback_query(call.id)
        send_welcome_card(
            chat_id,
            user_id,
            call.from_user.first_name or "User",
            call.from_user.username or "N/A",
            message_id=call.message.message_id
        )

    elif data == "cmd_start_remover":
        bot.answer_callback_query(call.id)
        initiate_remover_flow(chat_id, user_id)

    elif data == "cmd_cancel_flow":
        USER_STATE.pop(chat_id, None)
        bot.answer_callback_query(call.id, "Session cancelled.", show_alert=True)
        bot.send_message(
            chat_id,
            "🔒 <b>Session Cancelled & Logout Completed.</b>\n"
            "<i>Your sessionid was NOT stored or saved in any database.</i>"
        )

    elif data == "cmd_stop":
        if chat_id in RUNNING_JOBS:
            STOP_FLAGS[chat_id] = True
            bot.answer_callback_query(call.id, "⏹ Stop signal sent!", show_alert=True)
            bot.send_message(chat_id, "⏳ Stopping active task... Please wait.")
        else:
            bot.answer_callback_query(call.id, "No active job.", show_alert=True)

    elif data == "cmd_admin":
        if user_id == ADMIN_ID:
            bot.answer_callback_query(call.id)
            show_admin_panel(chat_id)

    elif data == "admin_list_vips":
        if user_id == ADMIN_ID:
            bot.answer_callback_query(call.id)
            vips = db.list_vips()
            text = f"<b>👑 VIP User List ({len(vips)}):</b>\n\n"
            for v in vips:
                role = "👑 Admin" if v == ADMIN_ID else "⭐ VIP"
                text += f"• <code>{v}</code> - {role}\n"
            bot.send_message(chat_id, text)

    elif data == "admin_grant_prompt":
        if user_id == ADMIN_ID:
            bot.answer_callback_query(call.id)
            bot.send_message(chat_id, "Reply with: <code>/grant &lt;user_id&gt;</code> to add a VIP user.")

    elif data == "admin_revoke_prompt":
        if user_id == ADMIN_ID:
            bot.answer_callback_query(call.id)
            bot.send_message(chat_id, "Reply with: <code>/revoke &lt;user_id&gt;</code> to remove a VIP user.")

    elif data == "admin_broadcast_prompt":
        if user_id == ADMIN_ID:
            bot.answer_callback_query(call.id)
            bot.send_message(
                chat_id,
                "📢 To broadcast a message, send:\n<code>/broadcast Your message text</code>\nOr reply to any photo/message with <code>/broadcast</code>"
            )

    elif data == "admin_close":
        bot.answer_callback_query(call.id)
        try:
            bot.delete_message(chat_id, call.message.message_id)
        except Exception:
            pass

    elif data.startswith("count_"):
        state = USER_STATE.get(chat_id, {})
        if state.get("step") != "AWAITING_COUNT":
            bot.answer_callback_query(call.id, "Session expired. Run /start again.")
            return

        val = data.replace("count_", "")
        if val == "custom":
            USER_STATE[chat_id]["step"] = "AWAITING_CUSTOM_COUNT"
            bot.answer_callback_query(call.id)
            bot.send_message(chat_id, "🔢 Please enter a custom number of changes (e.g. <code>10</code> to <code>500</code>):")
            return

        try:
            count = int(val)
            bot.answer_callback_query(call.id)
            start_remover_job(chat_id, user_id, state["sessionid"], count)
        except ValueError:
            bot.answer_callback_query(call.id, "Invalid count.", show_alert=True)


# --- FLOW & REMOVER EXECUTION ---

@bot.message_handler(commands=['run'])
def handle_run_command(message):
    initiate_remover_flow(message.chat.id, message.from_user.id)


def initiate_remover_flow(chat_id, user_id):
    if RUNNING_JOBS.get(chat_id):
        bot.send_message(chat_id, "⚠️ You already have an active job running! Use /stop to halt it.")
        return

    # Check daily limits
    used, remaining = db.get_daily_usage(user_id)
    if remaining <= 0:
        markup = types.InlineKeyboardMarkup()
        btn = types.InlineKeyboardButton("💰 View VIP Prices", callback_data="cmd_prices")
        markup.add(btn)
        bot.send_message(
            chat_id,
            "❌ <b>Daily Limit Reached!</b>\n\n"
            f"Free users get <b>2 free uses per day</b>. You have used <code>{used}/2</code> free runs today.\n\n"
            "Upgrade to 👑 <b>VIP Membership</b> for unlimited daily access and priority processing!",
            reply_markup=markup
        )
        return

    USER_STATE[chat_id] = {"step": "AWAITING_SESSIONID"}
    markup = types.InlineKeyboardMarkup()
    btn_cancel = types.InlineKeyboardButton("❌ Cancel / Abort", callback_data="cmd_cancel_flow")
    markup.add(btn_cancel)

    bot.send_message(
        chat_id,
        "🔑 <b>Step 1/2: Enter your Instagram <code>sessionid</code> cookie</b>\n\n"
        "<i>How to get it:</i> Open Instagram on Web browser -> Inspect -> Application/Storage -> Cookies -> <code>sessionid</code>.\n\n"
        "Send your <code>sessionid</code> below:",
        reply_markup=markup
    )


@bot.message_handler(commands=['stop', 'cancel'])
def handle_stop_command(message):
    chat_id = message.chat.id
    if chat_id in RUNNING_JOBS:
        STOP_FLAGS[chat_id] = True
        bot.send_message(chat_id, "⏳ Stop signal sent! Halting process and restoring DP...")
    elif chat_id in USER_STATE:
        USER_STATE.pop(chat_id, None)
        bot.send_message(chat_id, "🔒 <b>Session Cancelled & Cleared.</b> Your sessionid was not saved.")
    else:
        bot.send_message(chat_id, "ℹ️ No active process or session running.")


@bot.message_handler(func=lambda m: USER_STATE.get(m.chat.id, {}).get("step") in ["AWAITING_SESSIONID", "AWAITING_CUSTOM_COUNT"])
def handle_user_input(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    state = USER_STATE.get(chat_id, {})
    step = state.get("step")
    text = message.text.strip()

    if step == "AWAITING_SESSIONID":
        if not text:
            bot.send_message(chat_id, "❌ Session ID cannot be empty.")
            return

        remover = UsernameRemover(total_changes=1)
        bot.send_message(chat_id, "🔍 Validating session ID with Instagram...")
        valid, username, csrf = remover.check_session(text)

        if not valid:
            bot.send_message(
                chat_id,
                "❌ <b>Invalid sessionid or login failed!</b>\nPlease double check your sessionid cookie and try again using /run."
            )
            USER_STATE.pop(chat_id, None)
            return

        USER_STATE[chat_id] = {
            "step": "AWAITING_COUNT",
            "sessionid": text,
            "username": username
        }

        user_disp = f"@{username}" if username else "Verified Account"
        markup = types.InlineKeyboardMarkup(row_width=2)
        btn1 = types.InlineKeyboardButton("20 Changes (~3 mins)", callback_data="count_20")
        btn2 = types.InlineKeyboardButton("50 Changes (~8 mins)", callback_data="count_50")
        btn3 = types.InlineKeyboardButton("100 Changes (~16 mins)", callback_data="count_100")
        btn4 = types.InlineKeyboardButton("150 Changes (~25 mins)", callback_data="count_150")
        btn_custom = types.InlineKeyboardButton("🔢 Custom Amount", callback_data="count_custom")
        btn_cancel = types.InlineKeyboardButton("❌ Cancel / Logout", callback_data="cmd_cancel_flow")

        markup.add(btn1, btn2)
        markup.add(btn3, btn4)
        markup.add(btn_custom)
        markup.add(btn_cancel)

        bot.send_message(
            chat_id,
            f"✅ <b>Login Successful!</b> ({user_disp})\n\n"
            f"🎯 <b>Step 2/2: Select how many profile picture changes to perform:</b>\n"
            f"<i>Original PFP will be automatically backed up and restored!</i>",
            reply_markup=markup
        )

    elif step == "AWAITING_CUSTOM_COUNT":
        if not text.isdigit() or int(text) <= 0 or int(text) > 1000:
            bot.send_message(chat_id, "❌ Please enter a valid number between 1 and 1000:")
            return

        count = int(text)
        sessionid = state.get("sessionid")
        start_remover_job(chat_id, user_id, sessionid, count)


def start_remover_job(chat_id, user_id, sessionid, count):
    USER_STATE.pop(chat_id, None)
    STOP_FLAGS[chat_id] = False

    msg = bot.send_message(
        chat_id,
        f"🚀 <b>Starting Process...</b>\nTarget Changes: <code>{count}</code>\nPreparing rotation images and backing up original PFP..."
    )

    thread = threading.Thread(
        target=run_background_worker,
        args=(chat_id, user_id, sessionid, count, msg.message_id),
        daemon=True
    )
    RUNNING_JOBS[chat_id] = thread
    thread.start()


def run_background_worker(chat_id, user_id, sessionid, total_changes, progress_msg_id):
    remover = UsernameRemover(total_changes=total_changes)

    bot.edit_message_text(
        "🔄 <b>Pre-downloading images into memory...</b>",
        chat_id=chat_id,
        message_id=progress_msg_id
    )

    if not remover.preload_images():
        bot.edit_message_text(
            "❌ <b>Error:</b> Failed to download rotation images. Process aborted.",
            chat_id=chat_id,
            message_id=progress_msg_id
        )
        RUNNING_JOBS.pop(chat_id, None)
        return

    last_update_time = [0]

    def progress_callback(change, total, errors, username):
        now = time.time()
        if now - last_update_time[0] < 12 and change < total:
            return

        last_update_time[0] = now
        percent = int((change / total) * 100)
        bar = get_progress_bar(change, total)
        user_str = f"@{username}" if username else "Account"
        time_left = max(0, (total - change) * 10 // 60)

        text = (
            f"⚡ <b>Former Username Removal in Progress</b>\n"
            f"👤 User: <b>{user_str}</b>\n\n"
            f"<code>[{bar}] {percent}%</code>\n\n"
            f"✅ Completed Changes: <b>{change} / {total}</b>\n"
            f"❌ Errors / Retries: <b>{errors}</b>\n"
            f"📸 Auto-Restore: <b>Enabled</b>\n"
            f"⏱️ Est. Time Left: ~<b>{time_left} mins</b>\n\n"
            f"<i>Send /stop at any time to cancel.</i>"
        )

        try:
            markup = types.InlineKeyboardMarkup()
            btn_stop = types.InlineKeyboardButton("🛑 Stop Job", callback_data="cmd_stop")
            markup.add(btn_stop)
            bot.edit_message_text(text, chat_id=chat_id, message_id=progress_msg_id, reply_markup=markup)
        except Exception:
            pass

    def stop_check():
        return STOP_FLAGS.get(chat_id, False)

    try:
        success = remover.change_profile_pictures(
            sessionid=sessionid,
            progress_callback=progress_callback,
            stop_check=stop_check,
            auto_restore=True
        )

        db.record_run(changes_completed=total_changes)
        db.increment_daily_usage(user_id)

        if STOP_FLAGS.get(chat_id):
            bot.send_message(chat_id, "⏹ <b>Job stopped by user. Original profile picture restored!</b>")
        elif success:
            bot.send_message(
                chat_id,
                f"🎉 <b>Completed Successfully!</b>\nPerformed total of <b>{total_changes}</b> changes.\nOriginal profile picture restored!"
            )
        else:
            bot.send_message(chat_id, "❌ <b>Job finished with errors.</b> Please verify your session ID.")

    except Exception as e:
        bot.send_message(chat_id, f"⚠️ <b>Unexpected Error:</b> {str(e)}")

    finally:
        RUNNING_JOBS.pop(chat_id, None)
        STOP_FLAGS.pop(chat_id, None)


# --- LIGHTWEIGHT HTTP KEEP-AWAKE SERVER FOR RENDER ---
try:
    from flask import Flask
    web_app = Flask(__name__)

    @web_app.route('/')
    def health_check():
        return {"status": "ok", "bot": "FurBot", "service": "Instagram Former Username Remover Bot"}, 200

    def run_web_server():
        port = int(os.getenv("PORT", 10000))
        print(f"[WEB] Starting keep-awake health server on port {port}...")
        web_app.run(host="0.0.0.0", port=port)
except ImportError:
    run_web_server = None


# --- MAIN POLLING LOOP WITH AUTO-RECONNECT ---

def main():
    print("====================================================")
    print("      INSTAGRAM USERNAME REMOVER TELEGRAM BOT       ")
    print("              by w4simg & tsukiziro                 ")
    print("====================================================")
    print(f"[BOT] Admin User ID: {ADMIN_ID}")

    if run_web_server:
        t = threading.Thread(target=run_web_server, daemon=True)
        t.start()

    setup_bot_commands()

    print("[BOT] Starting Telegram bot polling...")

    try:
        bot.remove_webhook()
    except Exception:
        pass

    while True:
        try:
            bot.polling(non_stop=True, timeout=60, skip_pending=True)
        except Exception as e:
            print(f"[BOT WARNING] Polling connection error: {e}")
        time.sleep(3)


if __name__ == "__main__":
    main()
