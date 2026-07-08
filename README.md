# 🤖 Telegram Booking Backend

Telegram-бот для записи клиентов в образовательном центре, учета оплат, управления расписанием специалистов и автоматических напоминаний.

Это backend-проект: вся логика работает на сервере, хранит данные в SQLite и общается с Telegram через `python-telegram-bot`.

## Live Demo & Screenshots

**Bot:** Available on request  
**Video Demo:** Available on request  

### Core Features Screenshots

#### Client Booking Flow
![Booking Flow](assets/booking-flow.png)
*Client-side booking process: selecting specialist, service, date, time, and entering contact information with multi-participant support*

#### Admin Dashboard
![Admin Panel](assets/admin-panel.png)
*Administrator panel: viewing new bookings with full details, managing statuses, and confirming appointments*

#### Financial Integration
![Google Sheets Integration](assets/sheets-integration.png)
*Automatic income tracking: bookings sync to Google Sheets for financial reporting and expense management*

## Что умеет проект

- Запись клиентов на услуги через Telegram
- Выбор специалиста, услуги, даты и времени
- Поддержка семейных записей и нескольких участников
- Отмена и перенос записи клиентом
- Учет предоплаты и статусов бронирования
- Автоматические напоминания за 1 день до визита
- Админ-панель для управления записями, сотрудниками и расписанием
- Интеграция с Google Sheets для учета доходов и расходов

## Технологии

- Python 3.8+
- python-telegram-bot
- SQLAlchemy
- SQLite
- APScheduler
- python-dotenv
- Google Sheets API

## Структура проекта

- `main.py` - основная логика бота
- `models.py` - модели базы данных
- `config.py` - загрузка настроек из `.env`
- `keyboards.py` - клавиатуры Telegram
- `google_sheets.py` - интеграция с Google Sheets
- `requirements.txt` - зависимости

## Быстрый старт

1. Создайте файл `.env` на основе `.env.example`.
2. Заполните `BOT_TOKEN` и `ADMIN_IDS`.
3. Установите зависимости:

```bash
pip install -r requirements.txt
```

4. Запустите бота:

```bash
python main.py
```

## Deploy

Простой путь для портфолио: Render или Railway.

1. Создайте новый Web Service из этого репозитория.
2. Укажите команду установки: `pip install -r requirements.txt`
3. Укажите стартовую команду: `python main.py`
4. Добавьте переменные окружения:
	- `BOT_TOKEN`
	- `ADMIN_IDS`
	- `GOOGLE_SHEETS_ID` (optional)
	- `PAYMENT_TOKEN` (optional)

После деплоя добавьте ссылку на бота и короткое видео-демо в секцию Live Demo.

## Безопасная публикация на GitHub

Перед выкладкой в публичный репозиторий проверьте, что в нем нет:

- `.env`
- `bot_data.db`
- `bot.log`
- `credentials.json`
- `venv/`

Для этого проекта уже подготовлен шаблон [`.env.example`](.env.example).

### Текущая проверка репозитория

- `.env` не отслеживается
- `bot_data.db` не отслеживается
- `credentials.json` не отслеживается
- `venv/` не отслеживается

## Как подать в портфолио

Краткое описание для GitHub можно использовать такое:

> Backend Telegram-бот для записи клиентов в образовательный центр. Поддерживает расписание специалистов, семейные записи, отмену и перенос визитов, автоматические напоминания и учет предоплаты.
