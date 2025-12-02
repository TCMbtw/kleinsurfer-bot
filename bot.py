import os, time, aiosqlite
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from datetime import datetime
from dotenv import load_dotenv

from datetime import datetime

def format_elapsed(seconds: int) -> str:
    minutes = seconds // 60
    hours = minutes // 60
    days = hours // 24

    minutes = minutes % 60
    hours = hours % 24

    parts = []
    if days > 0:
        parts.append(f"{days} день{'дня' if days % 10 == 2 else 'ей' if days>1 else ''}")
    if hours > 0:
        parts.append(f"{hours} час{'а' if hours==1 else 'ов'}")
    if minutes > 0:
        parts.append(f"{minutes} минут{'а' if minutes==1 else ''}")

    if not parts:  
        return "меньше минуты назад"
    return ", ".join(parts) + " назад"

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")
DB_PATH = os.getenv("DB_PATH", "profits.db")

bot = Bot(TOKEN)
dp = Dispatcher()

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS profits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            thread_id INTEGER,
            profit REAL,
            timestamp INTEGER
        )
        """)
        await db.commit()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.reply("Online...")

@dp.message(Command("profit"))
async def cmd_profit(message: types.Message):
    if message.message_thread_id is None:
        return await message.reply("Эта команда работает только в теме Профиты.")

    parts = message.text.split()
    if len(parts) < 2:
        return await message.reply("Ошибка, используйте: /profit 123.")

    try:
        profit = float(parts[1])
    except ValueError:
        return await message.reply("Ошибка, используйте только цифры: /profit 200.")

    user = message.from_user
    thread = message.message_thread_id
    ts = int(time.time())

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO profits (user_id, username, thread_id, profit, timestamp) VALUES (?, ?, ?, ?, ?)",
            (user.id, user.username or user.full_name, thread, profit, ts)
        )
        await db.commit() 

    try:
        await message.delete()
    except:
        pass
    

    await message.answer(f"Записал {profit}$ для @{user.username or user.full_name}")

@dp.message(Command("top"))
async def cmd_top(message: types.Message):
    thread = message.message_thread_id
    if thread is None:
        return await message.reply("Команда работает в теме Профиты.")

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT username, SUM(profit), MAX(timestamp)
            FROM profits
            WHERE thread_id = ?
            GROUP BY user_id
            ORDER BY SUM(profit) DESC
        """, (thread,))
        rows = await cur.fetchall()
    
    import time
    now_ts = int(time.time())

    if not rows:
        return await message.reply("Данные отсутствуют или повреждены.")


    try:
        await message.delete()
    except Exception as e:
        print("Не удалось удалить сообщение:", e)


    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT username, SUM(profit), MAX(timestamp) FROM profits WHERE thread_id = ? GROUP BY user_id ORDER BY SUM(profit) DESC", (thread,))
        rows = await cur.fetchall()


    text = "🏆 Топ профитов:\n\n"
    now_ts = int(time.time())
    for username, total, last_ts in rows:
        dt_str = datetime.fromtimestamp(last_ts).strftime("%d.%m %H:%M")
        elapsed = format_elapsed(now_ts - last_ts)
        text += f"👤 @{username}\n💵 {total}\n⏱ (последний: {dt_str}, {elapsed})\n\n"



    if rows:
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT username, timestamp FROM profits WHERE thread_id = ? ORDER BY timestamp DESC LIMIT 1",
                (thread,)
            )
            last_row = await cur.fetchone()
            if last_row:
                last_username, last_ts = last_row
                elapsed_thread = format_elapsed(now_ts - last_ts)
                text += f"Последний профит: ({elapsed_thread}) — @{last_username}"

    await message.answer(text)

@dp.message(Command("topweek"))
async def cmd_topweek(message: types.Message):
    thread = message.message_thread_id
    if thread is None:
        return await message.reply("Команда работает в теме Профиты.")

    try:
        await message.delete()
    except Exception as e:
        print("Не удалось удалить сообщение:", e)

    now_ts = int(time.time())
    week_ago_ts = now_ts - 7*24*60*60 

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("""
            SELECT username, SUM(profit) as total
            FROM profits
            WHERE thread_id = ? AND timestamp >= ?
            GROUP BY user_id
            ORDER BY total DESC
        """, (thread, week_ago_ts))
        rows = await cur.fetchall()

    if not rows:
        return await message.answer("Данные за неделю отсутствуют.")

    text = "🏆⏱ Топ профитов за неделю:\n\n"
    for username, total in rows:
        text += f"👤 @{username}\n💵 {total}\n\n"

    best_username, best_total = rows[0]
    text += f"🥇 Лучший профит за неделю: @{best_username} — {best_total}$"

    await message.answer(text)


@dp.message(Command("clear"))
async def cmd_clear(message: types.Message):
    chat_id = message.chat.id
    thread_id = message.message_thread_id  

    try:
        async for msg in bot.get_chat_history(chat_id, limit=100, message_thread_id=thread_id):
            try:
                await msg.delete()
            except Exception as e:
                print(f"Не удалось удалить сообщение {msg.message_id}: {e}")
        await message.answer("Последние 100 сообщений удалены.")
    except Exception as e:
        await message.reply(f"Ошибка при удалении сообщений: {e}")



async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
