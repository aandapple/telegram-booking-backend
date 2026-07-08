import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN = os.getenv('BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')

# Database
DATABASE_URL = 'sqlite:///./bot_data.db'

# Admin IDs (список ID администраторов)
ADMIN_IDS_STR = os.getenv('ADMIN_IDS', '').strip()
ADMIN_IDS = [int(id.strip()) for id in ADMIN_IDS_STR.split(',') if id.strip()] if ADMIN_IDS_STR else []

# Google Sheets
GOOGLE_SHEETS_ID = os.getenv('GOOGLE_SHEETS_ID', '')  # ID таблицы Google Sheets
GOOGLE_SHEETS_ENABLED = bool(GOOGLE_SHEETS_ID)  # Включена ли синхронизация

# Платежи (YooKassa)
PAYMENT_TOKEN = os.getenv('PAYMENT_TOKEN', '')  # Токен от YooKassa (или тестовый токен)
PAYMENT_ENABLED = bool(PAYMENT_TOKEN)  # Включены ли автоматические платежи
PAYMENT_TIMEOUT_MINUTES = 15  # Время на оплату в минутах
PAYMENT_CURRENCY = 'CLP'  # Валюта для платежей (Chilean Peso)

# Версия
VERSION = '1.0.0'
