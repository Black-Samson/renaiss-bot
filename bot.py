import logging
import os
import threading
from dotenv import load_dotenv
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters, ContextTypes
)
from ai import ask_collector_ai
from prices import smart_lookup, get_pokemon_card_price

load_dotenv()

logging.basicConfig(level=logging.INFO)
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

# Flask app for Render port binding
flask_app = Flask(__name__)

@flask_app.route('/')
def home():
    return "Renaiss Collector AI Bot is running!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    flask_app.run(host="0.0.0.0", port=port)

# Simple in-memory watchlist per user
watchlists = {}

TIPS = [
    "Always check PSA or BGS grading before buying expensive cards.",
    "First edition cards are almost always worth more than unlimited prints.",
    "Buy the card, not the hype. Research before you spend.",
    "Store cards in sleeves and top loaders to preserve condition.",
    "Check eBay sold listings for real market prices, not asking prices.",
    "Holographic cards from 1999-2000 Base Set are blue chip collectibles.",
    "Condition is everything. A PSA 10 can be worth 10x a PSA 7.",
    "Diversify your collection across sets and rarities.",
    "Never buy graded cards without verifying the cert number on PSA website.",
    "Trending cards spike fast and drop fast. Time your exits.",
]


def get_main_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("Card Price", callback_data="help_price"),
            InlineKeyboardButton("Crypto Price", callback_data="help_crypto"),
        ],
        [
            InlineKeyboardButton("Compare Cards", callback_data="help_compare"),
            InlineKeyboardButton("Get Advice", callback_data="help_advice"),
        ],
        [
            InlineKeyboardButton("Trending Now", callback_data="trending"),
            InlineKeyboardButton("Daily Tip", callback_data="tip"),
        ],
        [
            InlineKeyboardButton("My Watchlist", callback_data="watchlist_show"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to Renaiss Collector AI!\n\n"
        "Your AI-powered assistant for trading cards and crypto collectibles.\n\n"
        "Tap a button below or type any question:",
        reply_markup=get_main_keyboard()
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Renaiss Collector AI Commands\n\n"
        "/price <name> - Card or crypto price + AI analysis\n"
        "/advice <question> - Ask any collectibles question\n"
        "/compare <card1> vs <card2> - Compare two items\n"
        "/trending - See what is hot right now\n"
        "/watchlist add <name> - Add item to watchlist\n"
        "/watchlist show - View your watchlist\n"
        "/watchlist remove <name> - Remove from watchlist\n"
        "/tip - Get a random collector tip\n"
        "/help - Show this message\n\n"
        "You can also just type any question naturally!",
        reply_markup=get_main_keyboard()
    )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "Usage: /price <card or crypto name>\n"
            "Example: /price Charizard\n"
            "Example: /price Bitcoin"
        )
        return

    query = " ".join(context.args)
    await update.message.reply_text(f"Looking up {query}...")

    data = smart_lookup(query)

    if not data:
        ai_reply = ask_collector_ai(
            f"Tell me about the collectible or market value of {query}."
        )
        await update.message.reply_text(f"AI Analysis:\n{ai_reply}")
        return

    if data.get("type") == "crypto":
        info = (
            f"LIVE PRICE: {data['name']} ({data['symbol']})\n"
            f"Price: {data['price']}\n"
            f"24h Change: {data['change_24h']}\n"
            f"Market Cap: {data['market_cap']}\n"
        )
        ai_reply = ask_collector_ai(
            f"Is {data['name']} a good buy right now for collectors or traders?",
            context_data=str(data)
        )
    else:
        info = (
            f"CARD: {data.get('name', query)}\n"
            f"Set: {data.get('set', 'Unknown')}\n"
            f"Rarity: {data.get('rarity', 'Unknown')}\n"
            f"HP: {data.get('hp', 'N/A')}\n"
            f"Types: {data.get('types', 'Unknown')}\n"
        )
        ai_reply = ask_collector_ai(
            f"Is {query} a good card to collect or trade right now?",
            context_data=str(data)
        )

    await update.message.reply_text(f"{info}\nAI Analysis:\n{ai_reply}")


async def advice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "Usage: /advice <your question>\n"
            "Example: /advice Should I buy vintage Pokemon cards now?"
        )
        return

    question = " ".join(context.args)
    await update.message.reply_text("Thinking...")
    reply = ask_collector_ai(question)
    await update.message.reply_text(reply)


async def compare(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args or "vs" not in context.args:
        await update.message.reply_text(
            "Usage: /compare <card1> vs <card2>\n"
            "Example: /compare Charizard vs Pikachu"
        )
        return

    text = " ".join(context.args)
    parts = text.split(" vs ", 1)

    if len(parts) != 2:
        await update.message.reply_text("Please use format: /compare <card1> vs <card2>")
        return

    card1, card2 = parts[0].strip(), parts[1].strip()
    await update.message.reply_text(f"Comparing {card1} vs {card2}...")

    data1 = smart_lookup(card1)
    data2 = smart_lookup(card2)

    context_str = f"Card 1: {data1}\nCard 2: {data2}"
    reply = ask_collector_ai(
        f"Compare {card1} and {card2} as collectibles. Which is better to collect or trade and why?",
        context_data=context_str
    )

    await update.message.reply_text(f"{card1} vs {card2}\n\n{reply}")


async def trending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Fetching trending collectibles and crypto...")

    import requests
    try:
        res = requests.get("https://api.coingecko.com/api/v3/search/trending", timeout=8)
        data = res.json()
        coins = data.get("coins", [])[:5]

        lines = ["TRENDING CRYPTO RIGHT NOW\n"]
        for i, entry in enumerate(coins, 1):
            coin = entry.get("item", {})
            name = coin.get("name", "Unknown")
            symbol = coin.get("symbol", "").upper()
            rank = coin.get("market_cap_rank", "N/A")
            lines.append(f"{i}. {name} ({symbol}) - Rank #{rank}")

        lines.append("\nTRENDING CARDS TO WATCH")
        lines.append("1. Charizard ex - Scarlet & Violet")
        lines.append("2. Pikachu Illustrator - Base Set")
        lines.append("3. Black Lotus - Magic the Gathering")
        lines.append("4. Lugia - Neo Genesis")
        lines.append("5. Mewtwo - Base Set 1st Edition")

        await update.message.reply_text("\n".join(lines))

    except Exception as e:
        await update.message.reply_text(f"Could not fetch trending data: {e}")


async def tip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    import random
    selected_tip = random.choice(TIPS)
    await update.message.reply_text(f"Collector Tip of the Day:\n\n{selected_tip}")


async def watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id

    if user_id not in watchlists:
        watchlists[user_id] = []

    if not context.args:
        await update.message.reply_text(
            "Usage:\n"
            "/watchlist add <name> - Add item\n"
            "/watchlist show - View your list\n"
            "/watchlist remove <name> - Remove item"
        )
        return

    action = context.args[0].lower()

    if action == "show":
        items = watchlists.get(user_id, [])
        if not items:
            await update.message.reply_text("Your watchlist is empty. Add items with /watchlist add <name>")
        else:
            await update.message.reply_text("Your Watchlist:\n\n" + "\n".join(f"- {item}" for item in items))

    elif action == "add":
        if len(context.args) < 2:
            await update.message.reply_text("Usage: /watchlist add <name>")
            return
        item = " ".join(context.args[1:])
        if item not in watchlists[user_id]:
            watchlists[user_id].append(item)
            await update.message.reply_text(f"Added {item} to your watchlist!")
        else:
            await update.message.reply_text(f"{item} is already in your watchlist.")

    elif action == "remove":
        if len(context.args) < 2:
            await update.message.reply_text("Usage: /watchlist remove <name>")
            return
        item = " ".join(context.args[1:])
        if item in watchlists[user_id]:
            watchlists[user_id].remove(item)
            await update.message.reply_text(f"Removed {item} from your watchlist.")
        else:
            await update.message.reply_text(f"{item} was not found in your watchlist.")

    else:
        await update.message.reply_text("Unknown action. Use add, show, or remove.")


async def button_handler(callback: Update, context: ContextTypes.DEFAULT_TYPE):
    query = callback.callback_query
    await query.answer()
    data = query.data

    if data == "help_price":
        await query.message.reply_text(
            "To look up a card price, type:\n/price <card name>\n\nExample: /price Charizard"
        )

    elif data == "help_crypto":
        await query.message.reply_text(
            "To look up a crypto price, type:\n/price <coin name>\n\nExample: /price Bitcoin"
        )

    elif data == "help_compare":
        await query.message.reply_text(
            "To compare two cards, type:\n/compare <card1> vs <card2>\n\nExample: /compare Charizard vs Pikachu"
        )

    elif data == "help_advice":
        await query.message.reply_text(
            "To get AI collector advice, type:\n/advice <your question>\n\nExample: /advice Is now a good time to buy vintage cards?"
        )

    elif data == "trending":
        import requests
        try:
            res = requests.get("https://api.coingecko.com/api/v3/search/trending", timeout=8)
            trend_data = res.json()
            coins = trend_data.get("coins", [])[:5]

            lines = ["TRENDING CRYPTO RIGHT NOW\n"]
            for i, entry in enumerate(coins, 1):
                coin = entry.get("item", {})
                name = coin.get("name", "Unknown")
                symbol = coin.get("symbol", "").upper()
                rank = coin.get("market_cap_rank", "N/A")
                lines.append(f"{i}. {name} ({symbol}) - Rank #{rank}")

            lines.append("\nTRENDING CARDS TO WATCH")
            lines.append("1. Charizard ex - Scarlet & Violet")
            lines.append("2. Pikachu Illustrator - Base Set")
            lines.append("3. Black Lotus - Magic the Gathering")
            lines.append("4. Lugia - Neo Genesis")
            lines.append("5. Mewtwo - Base Set 1st Edition")

            await query.message.reply_text("\n".join(lines))
        except Exception as e:
            await query.message.reply_text(f"Could not fetch trending data: {e}")

    elif data == "tip":
        import random
        selected_tip = random.choice(TIPS)
        await query.message.reply_text(f"Collector Tip of the Day:\n\n{selected_tip}")

    elif data == "watchlist_show":
        user_id = query.from_user.id
        items = watchlists.get(user_id, [])
        if not items:
            await query.message.reply_text(
                "Your watchlist is empty.\nAdd items with /watchlist add <name>"
            )
        else:
            await query.message.reply_text(
                "Your Watchlist:\n\n" + "\n".join(f"- {item}" for item in items)
            )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    await update.message.reply_text("Thinking...")
    reply = ask_collector_ai(user_text)
    await update.message.reply_text(reply)


def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("advice", advice))
    app.add_handler(CommandHandler("compare", compare))
    app.add_handler(CommandHandler("trending", trending))
    app.add_handler(CommandHandler("tip", tip))
    app.add_handler(CommandHandler("watchlist", watchlist))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    threading.Thread(target=run_flask, daemon=True).start()
    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()