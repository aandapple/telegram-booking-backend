# 🔧 Примеры расширение функционала

Этот документ содержит примеры кода для добавления новых функций.

## 📅 Добавление функции выбора даты через календарь

```python
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from datetime import datetime, timedelta
import calendar

async def show_month_calendar(update: Update, context: ContextTypes.DEFAULT_TYPE, year: int, month: int):
    """Показать календарь на месяц"""
    query = update.callback_query
    
    cal = calendar.monthcalendar(year, month)
    keyboard = []
    
    # Заголовок с месяцем
    month_name = calendar.month_name[month]
    header = [[
        InlineKeyboardButton(f"{month_name} {year}", callback_data="noop")
    ]]
    keyboard.extend(header)
    
    # Дни недели
    days = [["ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС"]]
    keyboard.extend([[InlineKeyboardButton(day, callback_data="noop") for day in days[0]]])
    
    # Дни месяца
    for week in cal:
        week_row = []
        for day in week:
            if day == 0:
                week_row.append(InlineKeyboardButton(" ", callback_data="noop"))
            else:
                week_row.append(InlineKeyboardButton(
                    str(day),
                    callback_data=f"calendar_{year}_{month}_{day}"
                ))
        keyboard.append(week_row)
    
    # Навигация
    prev_month = month - 1 if month > 1 else 12
    next_month = month + 1 if month < 12 else 1
    prev_year = year if month > 1 else year - 1
    next_year = year if month < 12 else year + 1
    
    nav = [[
        InlineKeyboardButton("◀️", callback_data=f"month_{prev_year}_{prev_month}"),
        InlineKeyboardButton("✓", callback_data="confirm_date"),
        InlineKeyboardButton("▶️", callback_data=f"month_{next_year}_{next_month}")
    ]]
    keyboard.extend(nav)
    
    await query.edit_message_text(
        "Выберите дату:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
```

## 💳 Интеграция с платежной системой YooKassa

```python
from yookassa import Configuration, Payment

# Настройка YooKassa
Configuration.account_id = "YOUR_SHOP_ID"
Configuration.secret_key = "YOUR_SECRET_KEY"

async def create_payment(order_id: int, amount: float, description: str):
    """Создать платеж в YooKassa"""
    payment = Payment.create({
        "amount": {
            "value": str(amount),
            "currency": "RUB"
        },
        "confirmation": {
            "type": "redirect",
            "return_url": "https://yoursite.com/payment_result"
        },
        "capture": True,
        "description": description
    })
    return payment

async def check_payment_status(payment_id: str):
    """Проверить статус платежа"""
    payment = Payment.find_one(payment_id)
    return payment.status == "succeeded"
```

## 📊 Генерация отчета в Excel

```python
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from datetime import datetime

async def export_to_excel(month: int, year: int):
    """Экспортировать финансовые данные в Excel"""
    wb = Workbook()
    ws = wb.active
    ws.title = f"Отчет {month}/{year}"
    
    # Заголовок
    ws['A1'] = f"Финансовый отчет за {calendar.month_name[month]} {year}"
    ws['A1'].font = Font(bold=True, size=14)
    
    # Доходы
    ws['A3'] = "ДОХОДЫ"
    ws['A3'].font = Font(bold=True)
    
    db = SessionLocal()
    incomes = db.query(Income).filter(
        extract('month', Income.created_at) == month,
        extract('year', Income.created_at) == year
    ).all()
    
    row = 4
    total_income = 0
    for income in incomes:
        ws[f'A{row}'] = income.client.name
        ws[f'B{row}'] = income.amount
        total_income += income.amount
        row += 1
    
    ws[f'A{row}'] = "ИТОГО:"
    ws[f'B{row}'] = total_income
    ws[f'B{row}'].font = Font(bold=True)
    
    # Расходы (аналогично)
    
    # Сохранение
    filename = f"report_{month}_{year}.xlsx"
    wb.save(filename)
    return filename
```

## 🔔 Отправка напоминаний

```python
from telegram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import logging

scheduler = AsyncIOScheduler()

async def send_reminder(chat_id: int, message: str):
    """Отправить напоминание пользователю"""
    bot = Bot(BOT_TOKEN)
    await bot.send_message(chat_id=chat_id, text=message)

async def schedule_reminders():
    """Расписание напоминаний"""
    db = SessionLocal()
    
    # Получить завтрашние записи
    tomorrow = datetime.now() + timedelta(days=1)
    reminders = db.query(WaitlistItem).filter(
        WaitlistItem.visit_date.between(tomorrow, tomorrow + timedelta(days=1))
    ).all()
    
    for item in reminders:
        message = f"📋 Напоминаем! Ваша запись завтра на {item.service.name}"
        sender = asyncio.create_task(send_reminder(item.client.telegram_id, message))

# В main.py при создании приложения:
scheduler.add_job(schedule_reminders, "cron", hour=9, minute=0)
scheduler.start()
```

## 📧 Email уведомления

```python
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

async def send_email_notification(to_email: str, subject: str, body: str):
    """Отправить email уведомление"""
    sender_email = "your_email@gmail.com"
    sender_password = "your_app_password"
    
    message = MIMEMultipart()
    message["From"] = sender_email
    message["To"] = to_email
    message["Subject"] = subject
    message.attach(MIMEText(body, "html"))
    
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, to_email, message.as_string())
```

## 🌐 Мультиязычный интерфейс (i18n)

```python
# locales/ru.json
{
  "main_menu": "Главное меню",
  "income": "💰 Доходы",
  "expenses": "💸 Расходы",
  "waitlist": "📋 Лист ожидания",
  ...
}

# locales/en.json
{
  "main_menu": "Main Menu",
  "income": "💰 Income",
  "expenses": "💸 Expenses",
  "waitlist": "📋 Waitlist",
  ...
}

import json

def load_translations(language: str = "ru"):
    """Загрузить переводы"""
    with open(f"locales/{language}.json", "r", encoding="utf-8") as f:
        return json.load(f)

# Использование
i18n = load_translations("ru")
text = i18n["main_menu"]
```

## 🔐 Аутентификация администратора

```python
async def admin_login(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Вход администратора с пароль"""
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "Введите пароль администратора:"
    )
    return ADMIN_PASSWORD

async def verify_admin_password(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Проверить пароль"""
    password = update.message.text
    
    if password == os.getenv("ADMIN_PASSWORD"):
        context.user_data['admin_verified'] = True
        await update.message.reply_text("✅ Добро пожаловать, администратор!")
    else:
        await update.message.reply_text("❌ Неверный пароль")
```

## 📈 Статистика по услугам

```python
from sqlalchemy import func

async def get_service_statistics():
    """Получить статистику по услугам"""
    db = SessionLocal()
    
    stats = db.query(
        Service.name,
        func.count(WaitlistItem.id).label('total_bookings'),
        func.sum(Income.amount).label('total_income')
    ).join(WaitlistItem).join(Income).group_by(Service.id).all()
    
    return stats
```

## 🛠️ Система логирования

```python
import logging
from logging.handlers import RotatingFileHandler

# Создать logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

# Handler с ротацией файлов
handler = RotatingFileHandler(
    'bot.log',
    maxBytes=10485760,  # 10MB
    backupCount=5
)

# Формат
formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
handler.setFormatter(formatter)
logger.addHandler(handler)

# Логирование
logger.info("Пользователь вошел")
logger.error("Ошибка БД")
```

---

## 🚀 Рекомендуемый порядок реализации

1. ✅ Базовая структура (уже сделана)
2. ⬜ Полная реализация листа ожидания
3. ⬜ Календарь для выбора даты
4. ⬜ Уведомления администратору
5. ⬜ Платежная интеграция
6. ⬜ Экспорт в Excel
7. ⬜ Расширенная статистика
8. ⬜ Email уведомления
9. ⬜ Мультиязычный интерфейс
10. ⬜ Система логирования

---

Для вопросов или помощи при реализации обратитесь к документации или GitHub issues!
