import os
import sqlite3
from flask import Flask, request
from threading import Thread

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

TOKEN = os.getenv("BOT_TOKEN")

ADMIN = "@gummmoshop"

BANK_NAME = "MB BANK"
BANK_NUMBER = "212119"

# ================= DATABASE =================

conn = sqlite3.connect("shop.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product TEXT,
    email TEXT,
    password TEXT,
    sold INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    product TEXT,
    amount INTEGER,
    code TEXT,
    paid INTEGER DEFAULT 0
)
""")

conn.commit()

# ================= PRODUCTS =================

products = {
    "chatgpt": {
        "name": "CAPCUT PRO",
        "price": 50000,
    },
    "netflix": {
        "name": "NETFLIX PREMIUM",
        "price": 70000,
    }
}

# ================= BOT =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    keyboard = [
        [
            InlineKeyboardButton("CAPCUT", callback_data="buy_capcut"),
            InlineKeyboardButton("NETFLIX", callback_data="buy_netflix"),
        ]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "📦 DANH MỤC SẢN PHẨM",
        reply_markup=reply_markup
    )

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("buy_"):

        product_key = data.replace("buy_", "")

        product = products[product_key]

        code = f"DH{query.from_user.id}"

        cursor.execute("""
        INSERT INTO orders(user_id, product, amount, code)
        VALUES (?, ?, ?, ?)
        """, (
            query.from_user.id,
            product_key,
            product["price"],
            code
        ))

        conn.commit()

        text = f"""
📦 {product["name"]}

💰 Giá: {product["price"]:,}đ

🏦 Ngân hàng: {BANK_NAME}
💳 STK: {BANK_NUMBER}

📌 Nội dung CK:
{code}

⚠️ Chuyển đúng nội dung để nhận hàng tự động.
"""

        await query.message.reply_text(text)

# ================= AUTO DELIVERY =================

def deliver_account(user_id, product):

    cursor.execute("""
    SELECT id, email, password
    FROM accounts
    WHERE product=? AND sold=0
    LIMIT 1
    """, (product,))

    account = cursor.fetchone()

    if not account:
        return None

    acc_id, email, password = account

    cursor.execute("""
    UPDATE accounts
    SET sold=1
    WHERE id=?
    """, (acc_id,))

    conn.commit()

    return f"""
✅ THANH TOÁN THÀNH CÔNG

📦 {product.upper()}

📧 Email:
{email}

🔑 Password:
{password}

👤 Admin:
{ADMIN}
"""

# ================= WEBHOOK =================

app_flask = Flask(__name__)

@app_flask.route("/webhook", methods=["POST"])
def webhook():

    data = request.json

    amount = data.get("amount")
    content = data.get("content")

    cursor.execute("""
    SELECT id, user_id, product
    FROM orders
    WHERE code=? AND paid=0
    """, (content,))

    order = cursor.fetchone()

    if not order:
        return "NOT FOUND"

    order_id, user_id, product = order

    cursor.execute("""
    UPDATE orders
    SET paid=1
    WHERE id=?
    """, (order_id,))

    conn.commit()

    result = deliver_account(user_id, product)

    if result:

        import asyncio

        asyncio.run(bot.bot.send_message(
            chat_id=user_id,
            text=result
        ))

    return "OK"

# ================= RUN =================

bot = ApplicationBuilder().token(TOKEN).build()

bot.add_handler(CommandHandler("start", start))
bot.add_handler(CallbackQueryHandler(button))

def run_bot():
    bot.run_polling()

def run_web():
    app_flask.run(host="0.0.0.0", port=10000)

Thread(target=run_bot).start()

run_web()