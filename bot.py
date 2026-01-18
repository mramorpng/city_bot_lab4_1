import requests
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext

logging.basicConfig(level=logging.INFO)

TOKEN = "введите токен"

user_favorites = {}
user_history = {}
last_city = {}

country_phone_codes = {
    'Россия': '+7', 'United States': '+1', 'United Kingdom': '+44',
    'Germany': '+49', 'France': '+33', 'Italy': '+39', 'Spain': '+34',
    'Ukraine': '+380', 'Belarus': '+375', 'Kazakhstan': '+7',
    'China': '+86', 'Japan': '+81', 'Turkey': '+90', 'Poland': '+48',
    'Iceland': '+354', 'Исландия': '+354'
}

def fetch_city_data(city_name):
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        'q': city_name,
        'format': 'json',
        'addressdetails': 1,
        'limit': 1,
        'accept-language': 'ru'
    }
    headers = {'User-Agent': 'CityInfoBot/1.0'}
    
    try:
        response = requests.get(url, params=params, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            return parse_city_data(data[0]) if data else None
    except:
        pass
    return None

def parse_city_data(raw_data):
    try:
        city_info = {
            'name': raw_data.get('display_name', '').split(',')[0],
            'country': raw_data.get('address', {}).get('country', 'Неизвестно'),
            'latitude': float(raw_data.get('lat', 0)),
            'longitude': float(raw_data.get('lon', 0)),
        }
        
        country = city_info['country']
        city_info['phone_code'] = country_phone_codes.get(country, 'неизвестно')
        
        lon = city_info['longitude']
        tz_offset = int(lon / 15)
        sign = '+' if tz_offset >= 0 else ''
        city_info['timezone'] = f"UTC{sign}{tz_offset}"
        
        utc_time = datetime.utcnow()
        local_time = utc_time.hour + tz_offset
        if local_time < 0:
            local_time += 24
        elif local_time >= 24:
            local_time -= 24
        city_info['local_time'] = f"{local_time:02d}:{utc_time.minute:02d}"
        
        return city_info
    except:
        return None

async def start(update: Update, context: CallbackContext):
    await update.message.reply_text("Отправь название города.")

async def city_info(update: Update, context: CallbackContext):
    city_name = update.message.text.strip()
    if not city_name:
        return
    
    city_data = fetch_city_data(city_name)
    
    if not city_data:
        await update.message.reply_text("Город не найден.")
        return
    
    user_id = update.effective_user.id
    last_city[user_id] = city_name
    
    if user_id not in user_history:
        user_history[user_id] = []
    if city_name not in user_history[user_id]:
        user_history[user_id].append(city_name)
    
    response = (
        f"{city_data['name']}\n"
        f"Страна: {city_data['country']}\n"
        f"Координаты: {city_data['latitude']:.4f}, {city_data['longitude']:.4f}\n"
        f"Телефонный код: {city_data['phone_code']}\n"
        f"Часовой пояс: {city_data['timezone']}\n"
        f"Местное время: {city_data['local_time']}\n\n"
        f"Сохранить: /save"
    )
    
    await update.message.reply_text(response)

async def save_city(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    
    if context.args:
        city_name = ' '.join(context.args).strip()
    elif user_id in last_city:
        city_name = last_city[user_id]
    else:
        await update.message.reply_text("Укажите город или сначала найдите город.")
        return
    
    city_data = fetch_city_data(city_name)
    if not city_data:
        await update.message.reply_text("Город не найден.")
        return
    
    if user_id not in user_favorites:
        user_favorites[user_id] = []
    
    city_name_normalized = city_data['name']
    
    if city_name_normalized not in user_favorites[user_id]:
        user_favorites[user_id].append(city_name_normalized)
        await update.message.reply_text(f"Город '{city_name_normalized}' сохранен в избранное.")
    else:
        await update.message.reply_text(f"Город '{city_name_normalized}' уже в избранном.")

async def show_favorites(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    if user_id not in user_favorites or not user_favorites[user_id]:
        await update.message.reply_text("Нет избранных городов.")
        return
    
    favorites = user_favorites[user_id]
    response = "Избранные города:\n" + "\n".join(f"• {city}" for city in favorites)
    await update.message.reply_text(response)

async def show_history(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    if user_id not in user_history or not user_history[user_id]:
        await update.message.reply_text("Нет истории поиска.")
        return
    
    history = user_history[user_id][-5:]
    response = "История поиска:\n" + "\n".join(f"• {city}" for city in reversed(history))
    await update.message.reply_text(response)

async def clear_history(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    if user_id in user_history:
        user_history[user_id] = []
    await update.message.reply_text("История поиска очищена.")

def main():
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("save", save_city))
    app.add_handler(CommandHandler("favorites", show_favorites))
    app.add_handler(CommandHandler("history", show_history))
    app.add_handler(CommandHandler("clear", clear_history))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, city_info))
    
    print("Бот запущен")
    app.run_polling()

if __name__ == "__main__":
    main()