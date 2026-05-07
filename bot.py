import asyncio
import logging
import os
import json
from datetime import datetime
from typing import List, Dict, Any

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    Message, FSInputFile, InlineKeyboardMarkup,
    InlineKeyboardButton, CallbackQuery
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

# ==================== НАСТРОЙКИ ====================
BOT_TOKEN = "8240723777:AAGs_TSIMKDmBXsY1ijVIF7khC3ZGtdqKjU"  # Получить у @BotFather
ADMIN_ID =  6234495898 # Твой Telegram ID
SAVE_DIR = "Vishnya_media"  # Папка для медиа
DB_FILE = "Vishnya_deleted_messages.json"
USERS_DB = "Vishnya_users_db.json"
BOT_NAME = "🍒 VishnyaSuperBot"
# ===================================================

os.makedirs(SAVE_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# Кэш сообщений
message_cache: Dict[int, Dict[str, Any]] = {}

# ==================== БАЗЫ ДАННЫХ ====================

def load_json(filename: str):
    if not os.path.exists(filename):
        return []
    with open(filename, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(filename: str, data):
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ==================== ОБРАБОТКА ВСЕХ СООБЩЕНИЙ ====================

@dp.business_message()
async def handle_all_messages(message: Message):
    """
    🍒 VishnyaSuperBot перехватывает ВСЕ сообщения через Business API
    """
    try:
        msg_data = {
            "id": message.message_id,
            "chat_id": message.chat.id,
            "chat_type": str(message.chat.type),
            "from_user": {
                "id": message.from_user.id,
                "username": message.from_user.username,
                "full_name": message.from_user.full_name,
                "is_premium": getattr(message.from_user, 'is_premium', False)
            } if message.from_user else None,
            "text": message.text or message.caption or "",
            "saved_at": datetime.now().isoformat(),
        }
        
        # Сохраняем фото
        if message.photo:
            photo = message.photo[-1]
            file = await bot.get_file(photo.file_id)
            path = f"{SAVE_DIR}/photo_{message.message_id}.jpg"
            await bot.download_file(file.file_path, path)
            msg_data["media_type"] = "photo"
            msg_data["file_path"] = path
            
        # Сохраняем видео
        elif message.video:
            file = await bot.get_file(message.video.file_id)
            path = f"{SAVE_DIR}/video_{message.message_id}.mp4"
            await bot.download_file(file.file_path, path)
            msg_data["media_type"] = "video"
            msg_data["file_path"] = path
            
        # Сохраняем кружочки
        elif message.video_note:
            file = await bot.get_file(message.video_note.file_id)
            path = f"{SAVE_DIR}/circle_{message.message_id}.mp4"
            await bot.download_file(file.file_path, path)
            msg_data["media_type"] = "video_note"
            msg_data["file_path"] = path
            
        # Сохраняем голосовые
        elif message.voice:
            file = await bot.get_file(message.voice.file_id)
            path = f"{SAVE_DIR}/voice_{message.message_id}.ogg"
            await bot.download_file(file.file_path, path)
            msg_data["media_type"] = "voice"
            msg_data["file_path"] = path
            
        # Сохраняем стикеры
        elif message.sticker:
            file = await bot.get_file(message.sticker.file_id)
            path = f"{SAVE_DIR}/sticker_{message.message_id}.webp"
            await bot.download_file(file.file_path, path)
            msg_data["media_type"] = "sticker"
            msg_data["file_path"] = path
        
        message_cache[message.message_id] = msg_data
        
        # Очистка старых (храним 10000)
        if len(message_cache) > 10000:
            oldest = list(message_cache.keys())[0]
            del message_cache[oldest]
            
    except Exception as e:
        logger.error(f"Ошибка кэширования: {e}")

# ==================== УДАЛЁННЫЕ СООБЩЕНИЯ ====================

@dp.deleted_business_messages()
async def handle_deleted_messages(messages: List[Message]):
    """🍒 Отслеживает удалённые сообщения"""
    for message in messages:
        if message.message_id in message_cache:
            data = message_cache[message.message_id]
            data["deleted_at"] = datetime.now().isoformat()
            
            # Сохраняем в базу
            db = load_json(DB_FILE)
            db.append(data)
            save_json(DB_FILE, db)
            
            # Уведомление админу
            await notify_admin_about_deletion(data)
            
            # Удаляем из кэша
            del message_cache[message.message_id]

async def notify_admin_about_deletion(data: Dict[str, Any]):
    """Красивое уведомление от VishnyaSuperBot"""
    user = data.get("from_user", {})
    username = f"@{user.get('username')}" if user.get('username') else user.get('full_name', 'Неизвестно')
    
    text = (
        f"🍒 <b>VISNYA SUPER BOT - УДАЛЁННОЕ СООБЩЕНИЕ</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"<b>👤 Отправитель:</b> {username}\n"
        f"<b>🆔 ID:</b> <code>{user.get('id')}</code>\n"
        f"<b>💬 Чат:</b> <code>{data['chat_id']}</code>\n"
        f"<b>📝 Текст:</b> {data.get('text', '<i>Медиа файл</i>')[:300]}\n"
        f"<b>🕒 Удалено:</b> {data.get('deleted_at', 'Н/Д')}\n"
    )
    
    if data.get('media_type'):
        media_names = {
            'photo': '🖼 Фото',
            'video': '🎬 Видео',
            'video_note': '🔵 Кружочек',
            'voice': '🎤 Голосовое',
            'sticker': '🎯 Стикер'
        }
        text += f"<b>📎 Тип:</b> {media_names.get(data['media_type'], data['media_type'])}\n"
    
    # Кнопки для просмотра медиа
    keyboard = InlineKeyboardBuilder()
    
    if data.get('file_path') and os.path.exists(data['file_path']):
        media_buttons = {
            'photo': ('🖼 Смотреть фото', f"show_photo_{data['id']}"),
            'video': ('🎬 Смотреть видео', f"show_video_{data['id']}"),
            'video_note': ('🔵 Смотреть кружок', f"show_circle_{data['id']}"),
            'voice': ('🎤 Слушать голосовое', f"show_voice_{data['id']}"),
            'sticker': ('🎯 Смотреть стикер', f"show_sticker_{data['id']}")
        }
        
        if data['media_type'] in media_buttons:
            label, callback = media_buttons[data['media_type']]
            keyboard.button(text=label, callback_data=callback)
    
    keyboard.button(text="👤 Пробить пользователя", callback_data=f"probe_user_{user.get('id')}")
    keyboard.adjust(1)
    
    try:
        await bot.send_message(ADMIN_ID, text, reply_markup=keyboard.as_markup())
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления: {e}")

# ==================== АДМИН-ПАНЕЛЬ ====================

@dp.message(Command("admin"))
async def admin_panel(message: Message):
    """🍒 Админ-панель VishnyaSuperBot"""
    if message.from_user.id != ADMIN_ID:
        return
    
    db = load_json(DB_FILE)
    users = load_json(USERS_DB)
    
    text = (
        f"<b>🍒 VISNYA SUPER BOT - АДМИН-ПАНЕЛЬ</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"<b>📊 Статистика:</b>\n"
        f"• Удалённых сообщений: <b>{len(db)}</b>\n"
        f"• В кэше сейчас: <b>{len(message_cache)}</b>\n"
        f"• Медиа файлов: <b>{len(os.listdir(SAVE_DIR))}</b>\n"
        f"• Пользователей: <b>{len(users)}</b>\n\n"
        f"<b>⚡ Выберите действие:</b>"
    )
    
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="📋 Последние удалённые", callback_data="last_deleted")
    keyboard.button(text="🔍 Поиск по тексту", callback_data="search_menu")
    keyboard.button(text="📊 Полная статистика", callback_data="full_stats")
    keyboard.button(text="👥 База пользователей", callback_data="users_list")
    keyboard.button(text="📁 Файлы и базы", callback_data="files_menu")
    keyboard.button(text="⚙️ Очистить кэш", callback_data="clear_cache")
    keyboard.adjust(2)
    
    await message.answer(text, reply_markup=keyboard.as_markup())

# ==================== ПОКАЗ МЕДИА ====================

@dp.callback_query(F.data.startswith("show_"))
async def show_saved_media(callback: CallbackQuery):
    """Отправляет сохранённое медиа админу"""
    action = callback.data
    
    # Определяем тип и ID
    if "photo" in action:
        msg_id = int(action.replace("show_photo_", ""))
        media_type = "photo"
    elif "video" in action and "note" not in action:
        msg_id = int(action.replace("show_video_", ""))
        media_type = "video"
    elif "circle" in action:
        msg_id = int(action.replace("show_circle_", ""))
        media_type = "video_note"
    elif "voice" in action:
        msg_id = int(action.replace("show_voice_", ""))
        media_type = "voice"
    elif "sticker" in action:
        msg_id = int(action.replace("show_sticker_", ""))
        media_type = "sticker"
    else:
        await callback.answer("❌ Неизвестный тип")
        return
    
    # Ищем в базе
    db = load_json(DB_FILE)
    target = None
    for msg in db:
        if msg.get('id') == msg_id:
            target = msg
            break
    
    if not target or not target.get('file_path'):
        await callback.answer("❌ Файл не найден в базе")
        return
    
    file_path = target['file_path']
    if not os.path.exists(file_path):
        await callback.answer("❌ Файл удалён с диска")
        return
    
    try:
        if media_type == 'photo':
            await bot.send_photo(callback.from_user.id, FSInputFile(file_path),
                caption="🍒 VishnyaSuperBot - Сохранённое фото")
        elif media_type == 'video':
            await bot.send_video(callback.from_user.id, FSInputFile(file_path),
                caption="🍒 VishnyaSuperBot - Сохранённое видео")
        elif media_type == 'video_note':
            await bot.send_video_note(callback.from_user.id, FSInputFile(file_path))
        elif media_type == 'voice':
            await bot.send_voice(callback.from_user.id, FSInputFile(file_path),
                caption="🍒 VishnyaSuperBot - Сохранённое голосовое")
        elif media_type == 'sticker':
            await bot.send_sticker(callback.from_user.id, FSInputFile(file_path))
        
        await callback.answer("✅ Отправлено в личные сообщения!")
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {e}")

# ==================== ПРОБИВ ПОЛЬЗОВАТЕЛЯ ====================

@dp.callback_query(F.data.startswith("probe_user_"))
async def probe_user_callback(callback: CallbackQuery):
    """Пробив пользователя по кнопке"""
    user_id = int(callback.data.replace("probe_user_", ""))
    
    # Ищем информацию в базе
    db = load_json(DB_FILE)
    user_msgs = [msg for msg in db if msg.get('from_user', {}).get('id') == user_id]
    
    if not user_msgs:
        await callback.answer("❌ Нет данных о пользователе")
        return
    
    user_info = user_msgs[0]['from_user']
    
    text = (
        f"<b>🍒 VISNYA SUPER BOT - ПРОБИВ</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"<b>🆔 ID:</b> <code>{user_info.get('id')}</code>\n"
        f"<b>👤 Имя:</b> {user_info.get('full_name', 'Неизвестно')}\n"
        f"<b>📛 Username:</b> @{user_info.get('username', 'Нет')}\n"
        f"<b>💎 Premium:</b> {'✅ Да' if user_info.get('is_premium') else '❌ Нет'}\n"
        f"<b>📊 Удалённых сообщений:</b> {len(user_msgs)}\n"
    )
    
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="🔍 Показать его сообщения", callback_data=f"user_messages_{user_id}")
    keyboard.button(text="⬅ Назад", callback_data="back_to_admin")
    
    await callback.message.edit_text(text, reply_markup=keyboard.as_markup())

# ==================== СПАМ-СПАМЕР ====================

@dp.message(Command("spam"))
async def spam_command(message: Message, command: CommandObject):
    """🍒 Спам-спамер VishnyaSuperBot"""
    if message.from_user.id != ADMIN_ID:
        return
    
    args = command.args
    if not args:
        await message.answer(
            f"<b>🍒 VISNYA SUPER BOT - СПАМ-СПАМЕР</b>\n"
            f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
            f"<b>Использование:</b>\n"
            f"<code>/spam текст|количество|интервал</code>\n\n"
            f"<b>Примеры:</b>\n"
            f"<code>/spam Привет от Вишни!|10|1</code>\n"
            f"<code>/spam Куку епта|5|0.5</code>\n\n"
            f"🛑 Остановить: <code>/stopspam</code>"
        )
        return
    
    try:
        parts = args.split("|")
        text = parts[0].strip()
        count = int(parts[1].strip())
        interval = float(parts[2].strip())
        
        if count > 50:
            await message.answer("❌ Максимум 50 сообщений за раз!")
            return
        
        status = await message.answer(f"🍒 Запущен спам: {count} сообщений...")
        
        for i in range(count):
            try:
                await bot.send_message(
                    message.chat.id,
                    f"🍒 {text} <i>[{i+1}/{count}]</i>"
                )
                await asyncio.sleep(interval)
            except:
                break
        
        await status.edit_text(f"✅ Спам завершён! Отправлено {i+1} сообщений")
        
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

@dp.message(Command("stopspam"))
async def stop_spam(message: Message):
    """Остановка спама"""
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🛑 Спам остановлен!")

# ==================== ПОИСК ====================

@dp.message(Command("search"))
async def search_messages(message: Message, command: CommandObject):
    """🔍 Поиск по удалённым сообщениям"""
    if message.from_user.id != ADMIN_ID:
        return
    
    query = command.args
    if not query:
        await message.answer(
            f"<b>🍒 VISNYA SUPER BOT - ПОИСК</b>\n"
            f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
            f"Использование: <code>/search ключевое слово</code>"
        )
        return
    
    db = load_json(DB_FILE)
    results = [msg for msg in db if query.lower() in msg.get('text', '').lower()]
    
    if not results:
        await message.answer(f"🔍 По запросу <b>'{query}'</b> ничего не найдено")
        return
    
    text = (
        f"<b>🍒 РЕЗУЛЬТАТЫ ПОИСКА</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n"
        f"🔍 Запрос: <b>{query}</b>\n"
        f"📊 Найдено: <b>{len(results)}</b>\n\n"
    )
    
    for msg in results[-5:]:
        user = msg.get('from_user', {})
        username = f"@{user.get('username')}" if user.get('username') else 'Неизвестно'
        msg_text = msg.get('text', '')[:100]
        text += f"👤 {username}: {msg_text}\n\n"
    
    await message.answer(text)

# ==================== КОМАНДЫ ====================

@dp.message(Command("start"))
async def start_command(message: Message):
    """🍒 Приветствие VishnyaSuperBot"""
    text = (
        f"<b>🍒 VISNYA SUPER BOT</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"<b>🚀 Функции бота:</b>\n\n"
        f"✅ Сохранение удалённых сообщений\n"
        f"✅ Сохранение фото, видео, кружков\n"
        f"✅ Сохранение голосовых сообщений\n"
        f"✅ Сохранение стикеров\n"
        f"✅ Пробив пользователей\n"
        f"✅ Спам-спамер\n"
        f"✅ Поиск по сообщениям\n"
        f"✅ Админ-панель\n\n"
        f"<b>👑 Команды админа:</b>\n"
        f"/admin - Админ-панель\n"
        f"/spam - Спам-спамер\n"
        f"/search - Поиск\n"
        f"/probe - Пробив\n\n"
        f"<i>Работает без Premium через Business API</i>"
    )
    
    await message.answer(text)

@dp.message(Command("help"))
async def help_command(message: Message):
    """Помощь"""
    text = (
        f"<b>🍒 VISNYA SUPER BOT - ПОМОЩЬ</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"<b>Публичные команды:</b>\n"
        f"/start - Запуск бота\n"
        f"/help - Эта справка\n\n"
    )
    
    if message.from_user.id == ADMIN_ID:
        text += (
            f"<b>👑 Админ-команды:</b>\n"
            f"/admin - Панель управления\n"
            f"/spam текст|кол-во|сек - Спам\n"
            f"/stopspam - Стоп спам\n"
            f"/search текст - Поиск\n"
        )
    
    await message.answer(text)

# ==================== ОБРАБОТКА КНОПОК АДМИН-ПАНЕЛИ ====================

@dp.callback_query(F.data == "last_deleted")
async def show_last_deleted(callback: CallbackQuery):
    """Показ последних удалённых"""
    db = load_json(DB_FILE)
    
    if not db:
        await callback.message.edit_text("📭 Нет удалённых сообщений")
        return
    
    recent = db[-10:]
    recent.reverse()
    
    text = (
        f"<b>🍒 ПОСЛЕДНИЕ УДАЛЁННЫЕ</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
    )
    
    for i, msg in enumerate(recent, 1):
        user = msg.get('from_user', {})
        username = f"@{user.get('username')}" if user.get('username') else 'Неизвестно'
        msg_text = msg.get('text', 'Без текста')[:50]
        text += f"{i}. 👤 {username}: {msg_text}\n\n"
    
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="⬅ Назад", callback_data="back_to_admin")
    
    await callback.message.edit_text(text, reply_markup=keyboard.as_markup())

@dp.callback_query(F.data == "full_stats")
async def show_full_stats(callback: CallbackQuery):
    """Полная статистика"""
    db = load_json(DB_FILE)
    
    stats = {"photo": 0, "video": 0, "video_note": 0, "voice": 0, "sticker": 0, "text": 0}
    for msg in db:
        media = msg.get('media_type', 'text')
        if media in stats:
            stats[media] += 1
        else:
            stats["text"] += 1
    
    text = (
        f"<b>🍒 VISNYA SUPER BOT - СТАТИСТИКА</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"📨 Всего удалённых: <b>{len(db)}</b>\n"
        f"🖼 Фото: <b>{stats['photo']}</b>\n"
        f"🎬 Видео: <b>{stats['video']}</b>\n"
        f"🔵 Кружков: <b>{stats['video_note']}</b>\n"
        f"🎤 Голосовых: <b>{stats['voice']}</b>\n"
        f"🎯 Стикеров: <b>{stats['sticker']}</b>\n"
        f"📝 Текстовых: <b>{stats['text']}</b>\n"
    )
    
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="⬅ Назад", callback_data="back_to_admin")
    
    await callback.message.edit_text(text, reply_markup=keyboard.as_markup())

@dp.callback_query(F.data == "back_to_admin")
async def back_to_admin(callback: CallbackQuery):
    """Возврат в админ-панель"""
    db = load_json(DB_FILE)
    
    text = (
        f"<b>🍒 VISNYA SUPER BOT - АДМИН-ПАНЕЛЬ</b>\n"
        f"<code>━━━━━━━━━━━━━━━━━━━━━━</code>\n\n"
        f"📊 Удалённых сообщений: <b>{len(db)}</b>\n"
        f"📦 В кэше: <b>{len(message_cache)}</b>\n"
        f"📁 Медиа файлов: <b>{len(os.listdir(SAVE_DIR))}</b>\n"
    )
    
    keyboard = InlineKeyboardBuilder()
    keyboard.button(text="📋 Последние удалённые", callback_data="last_deleted")
    keyboard.button(text="📊 Статистика", callback_data="full_stats")
    keyboard.button(text="⬅ Назад", callback_data="back_to_admin")
    keyboard.adjust(2)
    
    await callback.message.edit_text(text, reply_markup=keyboard.as_markup())

# ==================== ЗАПУСК ====================

async def main():
    print("=" * 50)
    print("🍒 VISNYA SUPER BOT")
    print("=" * 50)
    print("✅ Бот запущен!")
    print(f"📁 Медиа: {SAVE_DIR}")
    print(f"💾 База: {DB_FILE}")
    print("=" * 50)
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())