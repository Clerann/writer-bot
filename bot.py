import os
import logging
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters
from openai import AsyncOpenAI

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
KODIK_API_KEY = os.environ.get("KODIK_API_KEY")
MODEL_NAME = os.environ.get("MODEL_NAME", "recursive/flint-1.1-free")

client = AsyncOpenAI(
    api_key=KODIK_API_KEY,
    base_url="https://api.kodikrouter.ru/v1"
)

SYSTEM_PROMPT = """
Ты — талантливый и креативный помощник писателя. Твоя специализация — придумывание персонажей, 
проработка их характеров, мотиваций и предысторий, а также развитие сюжетных линий и конфликтов. 
Отвечай на русском языке, вдохновляй пользователя и предлагай неожиданные, но логичные идеи.
"""

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    
    try:
        response = await client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text}
            ]
        )
        bot_reply = response.choices[0].message.content
        await update.message.reply_text(bot_reply)
    except Exception as e:
        logging.error(f"Ошибка при запросе к API: {e}")
        await update.message.reply_text("Ой, кажется, у меня что-то сломалось. Попробуйте позже.")

if __name__ == '__main__':
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()
