import os
import logging
import aiosqlite
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters, CallbackQueryHandler
from openai import AsyncOpenAI

# Настройки
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
KODIK_API_KEY = os.environ.get("KODIK_API_KEY")
MODEL_NAME = os.environ.get("MODEL_NAME", "recursive/flint-v1.1:free")

client = AsyncOpenAI(api_key=KODIK_API_KEY, base_url="https://api.kodikrouter.ru/v1")

# --- РАБОТА С БАЗОЙ ДАННЫХ ---
DB_NAME = "book_data.db"

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''CREATE TABLE IF NOT EXISTS characters 
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, description TEXT)''')
        await db.commit()

async def add_character_to_db(name: str, description: str):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO characters (name, description) VALUES (?, ?)", (name, description))
        await db.commit()

async def get_characters_from_db():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT name, description FROM characters") as cursor:
            return await cursor.fetchall()

# --- МЕНЮ ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("👤 Персонажи", callback_data='menu_characters')],
        [InlineKeyboardButton("📖 О книге", callback_data='menu_book')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Привет! Я твой помощник по писательству. Выбери, что будем делать:", reply_markup=reply_markup)

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == 'menu_characters':
        keyboard = [
            [InlineKeyboardButton("➕ Добавить персонажа", callback_data='add_char')],
            [InlineKeyboardButton("📋 Список персонажей", callback_data='list_chars')],
            [InlineKeyboardButton("🔙 Назад", callback_data='menu_main')]
        ]
        await query.edit_message_text("Управление персонажами:", reply_markup=InlineKeyboardMarkup(keyboard))
    
    elif query.data == 'menu_main':
        keyboard = [
            [InlineKeyboardButton("👤 Персонажи", callback_data='menu_characters')],
            [InlineKeyboardButton("📖 О книге", callback_data='menu_book')]
        ]
        await query.edit_message_text("Главное меню:", reply_markup=InlineKeyboardMarkup(keyboard))
        
    elif query.data == 'add_char':
        await query.edit_message_text("Напиши в чат: Имя персонажа = Описание персонажа\nНапример: Ария = принцесса, скрывающая магию.")
        context.user_data['state'] = 'WAITING_FOR_CHAR'
        
    elif query.data == 'list_chars':
        chars = await get_characters_from_db()
        if not chars:
            text = "Пока нет сохраненных персонажей."
        else:
            text = "Твои персонажи:\n\n" + "\n\n".join([f"🔹 {name}\n{desc}" for name, desc in chars])
        
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='menu_characters')]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

# --- ОБРАБОТКА ТЕКСТА ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    
    if context.user_data.get('state') == 'WAITING_FOR_CHAR':
        if "=" in user_text:
            name, desc = user_text.split("=", 1)
            await add_character_to_db(name.strip(), desc.strip())
            await update.message.reply_text(f"✅ Персонаж '{name.strip()}' сохранен в твою книгу!")
            context.user_data['state'] = None
            return
        else:
            await update.message.reply_text("Ой, я не понял. Напиши в формате: Имя = Описание")
            return

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    system_prompt = "Ты — талантливый помощник писателя. Придумывай персонажей, сюжеты, развивай идеи."
    try:
        response = await client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_text}]
        )
        await update.message.reply_text(response.choices[0].message.content)
    except Exception as e:
        logging.error(f"Ошибка API: {e}")
        await update.message.reply_text("Ой, нейросеть задумалась. Попробуй позже.")

if __name__ == '__main__':
    import asyncio
    asyncio.run(init_db())
    
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(menu_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    application.run_polling()
