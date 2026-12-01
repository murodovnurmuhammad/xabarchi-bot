import telebot
from telebot import types
import requests
from bs4 import BeautifulSoup
import sqlite3
from datetime import datetime, timedelta
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading
import time
import re
import os

TOKEN = "9101366476:AAEPbGiPNqgGupumm4o2LUl77BLkxSLe6nk"
ADMIN_ID = 8453325464
KARTA_RAQAM = "9860 0366 8507 7806 (PAHLAVONJON M)"

NARX_OYLIK = 20000
NARX_YILLIK = 150000

bot = telebot.TeleBot(TOKEN)
user_sessions = {}

class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Xabarchi Bot 24/7 ishlamoqda!")
    def log_message(self, format, *args):
        pass

def start_web_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), KeepAliveHandler)
    server.serve_forever()

threading.Thread(target=start_web_server, daemon=True).start()

def init_db():
    conn = sqlite3.connect('xabarchi_baza.db', check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            full_name TEXT,
            username TEXT,
            joined_date TEXT,
            trial_end TEXT,
            paid_until TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS free_schools (
            school_id TEXT PRIMARY KEY,
            school_name TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS auto_groups (
            group_id INTEGER PRIMARY KEY,
            group_title TEXT,
            owner_id INTEGER,
            login TEXT,
            password TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def get_uz_time():
    return datetime.utcnow() + timedelta(hours=5)

def register_or_get_user(user):
    conn = sqlite3.connect('xabarchi_baza.db')
    cursor = conn.cursor()
    cursor.execute("SELECT trial_end, paid_until FROM users WHERE user_id = ?", (user.id,))
    row = cursor.fetchone()
    if not row:
        now = get_uz_time()
        joined_date = now.strftime("%d.%m.%Y %H:%M")
        trial_end = (now + timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")
        uname = f"@{user.username}" if user.username else "Yo'q"
        cursor.execute(
            "INSERT INTO users (user_id, full_name, username, joined_date, trial_end, paid_until) VALUES (?, ?, ?, ?, ?, ?)",
            (user.id, user.first_name, uname, joined_date, trial_end, None)
        )
        conn.commit()
        row = (trial_end, None)
        if user.id != ADMIN_ID:
            try:
                bot.send_message(ADMIN_ID, f"🆕 **Yangi foydalanuvchi!**\n👤 {user.first_name} ({uname})\n🆔 `{user.id}`", parse_mode="Markdown")
            except:
                pass
    conn.close()
    return row

def check_user_access(user_id):
    if user_id == ADMIN_ID:
        return True, "👑 Bot egasi (Cheksiz)"
    conn = sqlite3.connect('xabarchi_baza.db')
    cursor = conn.cursor()
    cursor.execute("SELECT trial_end, paid_until FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return True, "🎁 10 kunlik bepul sinov"
    trial_end_str, paid_until_str = row
    now = get_uz_time()
    if paid_until_str:
        paid_until = datetime.strptime(paid_until_str, "%Y-%m-%d %H:%M:%S")
        if now < paid_until:
            qolgan = (paid_until - now).days
            return True, f"💎 Pullik obuna ({qolgan} kun qoldi)"
    trial_end = datetime.strptime(trial_end_str, "%Y-%m-%d %H:%M:%S")
    if now < trial_end:
        qolgan = (trial_end - now).days
        return True, f"🎁 Bepul sinov ({qolgan} kun qoldi)"
    return False, "❌ Obuna muddati tugagan"

def is_school_free(school_id):
    conn = sqlite3.connect('xabarchi_baza.db')
    cursor = conn.cursor()
    cursor.execute("SELECT school_name FROM free_schools WHERE school_id = ?", (str(school_id),))
    row = cursor.fetchone()
    conn.close()
    return row if row else None

def get_main_keyboard(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("📊 Kirgan-kirmaganlar"),
        types.KeyboardButton("⚠️ Baho o'zgarishlari"),
        types.KeyboardButton("📋 Umumiy tahlil (Hammasi)"),
        types.KeyboardButton("👥 Guruhga qo'shish (08:00/20:00)"),
        types.KeyboardButton("💳 Obuna va Tariflar"),
        types.KeyboardButton("📜 Foydalanuvchi shartlari"),
        types.KeyboardButton("💡 Yordam")
    )
    if user_id == ADMIN_ID:
        markup.add(types.KeyboardButton("👑 Admin panel"))
    return markup

@bot.message_handler(commands=['start'])
def restart_bot(message):
    if message.chat.type != 'private':
        bot.reply_to(message, "👋 Salom! Ushbu guruhni avtomatik hisobotga ulash uchun guruhda `/ulash` buyrug'ini yozing.")
        return
    chat_id = message.chat.id
    user_sessions.pop(chat_id, None)
    register_or_get_user(message.from_user)
    has_access, status_text = check_user_access(chat_id)
    matn = (
        f"👋 Assalomu alaykum, **{message.from_user.first_name}**!\n\n"
        "🛡 **Xabarchi — Maktab Nazorat Tizimi**ga xush kelibsiz.\n"
        f"📌 **Holatingiz:** {status_text}\n\n"
        "Kerakli bo'limni tanlang:"
    )
    bot.send_message(chat_id, matn, parse_mode="Markdown", reply_markup=get_main_keyboard(chat_id))

@bot.message_handler(func=lambda m: m.text == "📜 Foydalanuvchi shartlari" and m.chat.type == 'private')
def terms_of_use(message):
    user_sessions.pop(message.chat.id, None)
    terms_text = (
        "📜 **FOYDALANUVCHI SHARTLARI VA MAXFIYLIK SIYOSATI**\n\n"
        "1️⃣ **Xizmat maqsadi:** Ushbu bot maktab ma'muriyati (zavuch) va sinf rahbarlariga eMaktab platformasidagi kirish faolligi hamda jurnal o'zgarishlarini tezkor tahlil qilish uchun mo'ljallangan.\n\n"
        "2️⃣ **Ma'lumotlar xavfsizligi:** Bir martalik tekshiruvda kiritilgan login va parollar bazada saqlanmaydi va tekshiruv yakunlanishi bilan tizimdan chiqiladi.\n\n"
        "3️⃣ **Obuna va to'lovlar:**\n"
        "   • Yangi foydalanuvchilarga **10 kunlik** bepul sinov muddati beriladi.\n"
        "   • 1 oy — 20 000 so'm, 1 o'quv yili (4 chorak) — 150 000 so'm.\n"
        "   • To'lov amalga oshirilgach, mablag' qaytarilmaydi.\n\n"
        "✅ *Botdan foydalanish orqali siz ushbu shartlarga rozilik bildirasiz.*"
    )
    bot.send_message(message.chat.id, terms_text, parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text == "💳 Obuna va Tariflar" and m.chat.type == 'private')
def subscription_info(message):
    chat_id = message.chat.id
    user_sessions.pop(chat_id, None)
    register_or_get_user(message.from_user)
    has_access, status_text = check_user_access(chat_id)
    txt = (
        f"💳 **OBUNA VA TARIFLAR BO'LIMI**\n\n"
        f"📌 **Joriy holatingiz:** {status_text}\n"
        f"🎁 **Yangi foydalanuvchilarga:** 10 kun mutlaqo bepul\n\n"
        f"💎 **Mavjud tariflar:**\n"
        f"1️⃣ **1 Oylik tarif (30 kun):** `{NARX_OYLIK:,} so'm`\n"
        f"2️⃣ **1 O'quv yili / 4 Chorak (270 kun):** `{NARX_YILLIK:,} so'm`\n\n"
        f"To'lov qilish uchun kerakli summani quyidagi kartaga o'tkazing va **chek rasmini** shu yerga yuboring:\n"
        f"💳 `{KARTA_RAQAM}`"
    )
    bot.send_message(chat_id, txt, parse_mode="Markdown")

@bot.message_handler(content_types=['photo'], func=lambda m: m.chat.type == 'private')
def handle_payment_receipt(message):
    chat_id = message.chat.id
    if chat_id == ADMIN_ID:
        return
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(f"✅ Tasdiqlash: 1 Oy ({NARX_OYLIK:,} so'm)", callback_data=f"app30_{chat_id}"),
        types.InlineKeyboardButton(f"🌟 Tasdiqlash: 1 O'quv yili ({NARX_YILLIK:,} so'm)", callback_data=f"app270_{chat_id}"),
        types.InlineKeyboardButton("❌ Rad etish", callback_data=f"reject_{chat_id}")
    )
    caption = f"💸 **YANGI TO'LOV CHEKI!**\n👤 {message.from_user.first_name}\n🆔 `{chat_id}`"
    bot.send_photo(ADMIN_ID, message.photo[-1].file_id, caption=caption, parse_mode="Markdown", reply_markup=markup)
    bot.send_message(chat_id, "✅ **Chek qabul qilindi!** Admin tasdiqlashini kuting.")

@bot.message_handler(func=lambda m: m.text == "👥 Guruhga qo'shish (08:00/20:00)" and m.chat.type == 'private')
def add_to_group_info(message):
    bot_username = bot.get_me().username
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("➕ Guruhga qo'shish", url=f"https://t.me{bot_username}?startgroup=true"))
    txt = (
        "👥 **GURUHGA AVTOMATIK HISOBOT (08:00 va 20:00) ULASH:**\n\n"
        "1️⃣ **➕ Guruhga qo'shish** tugmasini bosib maktab guruhingizni tanlang.\n"
        "2️⃣ Botni guruhda **Admin** qiling.\n"
        "3️⃣ Guruh ichida **`/ulash`** buyrug'ini yozing.\n"
        "4️⃣ Shaxsiy chatda zavuch login-parolini kiriting — shundan so'ng bot har kuni **08:00** va **20:00** da guruhga avtomatik ro'yxat tashlaydi!"
    )
    bot.send_message(message.chat.id, txt, parse_mode="Markdown", reply_markup=markup)

@bot.message_handler(commands=['ulash'])
def link_group_cmd(message):
    if message.chat.type == 'private':
        bot.send_message(message.chat.id, "ℹ️ Bu buyruqni bot qo'shilgan **guruh ichida** yozing!")
        return
    group_id = message.chat.id
    group_title = message.chat.title or "Maktab guruhi"
    user_id = message.from_user.id
    user_sessions[user_id] = {'state': 'GROUP_LINK_LOGIN', 'group_id': group_id, 'group_title': group_title}
    bot_username = bot.get_me().username
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔑 Login-parolni kiritish", url=f"https://t.me{bot_username}"))
    bot.reply_to(message, f"✅ **{group_title}** aniqlandi! Shaxsiy chatga o'tib zavuch login-parolini kiriting:", parse_mode="Markdown", reply_markup=markup)
    try:    
