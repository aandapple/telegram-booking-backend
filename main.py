import logging
import re
import json
from telegram import Update, BotCommand, InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ConversationHandler, ContextTypes, PreCheckoutQueryHandler
from datetime import datetime, timedelta, time
from config import BOT_TOKEN, ADMIN_IDS, GOOGLE_SHEETS_ID, GOOGLE_SHEETS_ENABLED, PAYMENT_TOKEN, PAYMENT_ENABLED, PAYMENT_TIMEOUT_MINUTES, PAYMENT_CURRENCY
from models import SessionLocal, Client, Booking, Income, IncomeCategory, Expense, ExpenseCategory, Service, PaymentStatus, Specialist, WorkingHours, DayOfWeek, Settings
from keyboards import (
    main_menu_keyboard, income_menu_keyboard, expenses_menu_keyboard,
    waitlist_menu_keyboard, yes_no_keyboard, payment_status_keyboard,
    expense_categories_keyboard, income_categories_keyboard,
    request_contact_keyboard, remove_keyboard, staff_menu_keyboard
)
from google_sheets import add_expense_to_sheets, add_income_to_sheets, init_sheets_headers

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

PREPAY_PERCENT = 0.5

# Состояния для ConversationHandler
MAIN_MENU, \
    INCOME_NEW, INCOME_HISTORY, INCOME_CATEGORY, INCOME_AMOUNT, INCOME_CATEGORIES, INCOME_CAT_NAME, \
    EXPENSE_NEW, EXPENSE_CATEGORY, EXPENSE_AMOUNT, EXPENSE_QUANTITY, EXPENSE_DESCRIPTION, \
    EXPENSE_HISTORY, EXPENSE_CATEGORIES, EXPENSE_CAT_NAME, \
    WAITLIST_BOOK, WAITLIST_WHO, WAITLIST_SPECIALIST, WAITLIST_SERVICE, WAITLIST_DATE, WAITLIST_TIME, WAITLIST_PREPAY, \
    WAITLIST_PARTICIPANTS, WAITLIST_PARTICIPANT_NAME, WAITLIST_PARTICIPANT_AGE, \
    WAITLIST_MY, WAITLIST_ALL, WAITLIST_APPROVE, \
    CLIENT_NAME, CLIENT_CONTACT, WAITLIST_CHILD_NAME, WAITLIST_CHILD_AGE, WAITLIST_CONTACT, \
    STAFF_MENU, STAFF_SELECT_SPECIALIST, STAFF_SELECT_DAY, STAFF_SET_TIME, \
    STAFF_ADD_NAME, STAFF_ADD_POSITION, STAFF_DELETE_SELECT = range(40)


# ============= КОМАНДЫ =============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Команда старта"""
    user = update.effective_user
    is_admin = user.id in ADMIN_IDS
    db = SessionLocal()
    
    try:
        client = db.query(Client).filter(Client.telegram_id == user.id).first()
        if not client:
            client = Client(telegram_id=user.id, name=user.first_name or "Пользователь")
            db.add(client)
            db.commit()
        
        welcome_text = f"👋 Добро пожаловать, {user.first_name}!\n\n"
        if is_admin:
            welcome_text += "🔐 Вы вошли как администратор\n\n"
            welcome_text += "Выберите действие:"
        else:
            welcome_text += (
                "📚 Онлайн-запись к специалистам образовательного центра\n\n"
                "Здесь вы можете:\n"
                "• 📝 Записаться на консультацию к логопеду, нейропсихологу или другим специалистам\n"
                "• 📅 Выбрать удобное время для занятий\n"
                "• 📊 Посмотреть свои записи\n\n"
                "Нажмите кнопку ниже, чтобы начать:"
            )
        
        await update.message.reply_text(
            welcome_text,
            reply_markup=main_menu_keyboard(is_admin=is_admin)
        )
    finally:
        db.close()
    
    return MAIN_MENU


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Команда помощи"""
    help_text = """
🤖 *Справка по боту:*

*Основные функции:*
• 💰 *Доходы* - Управление доходами от клиентов
• 💸 *Расходы* - Учет финансовых расходов
• 📋 *Лист ожидания* - Управление записями клиентов

*Для администраторов:*
Вы можете управлять всеми записями, изменять статус оплаты и отслеживать доходы.

Используйте /start для возврата в главное меню.
    """
    await update.message.reply_text(help_text, parse_mode='Markdown')


# ============= ОБРАБОТЧИКИ МЕNUS =============

async def menu_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработчик кнопок меню"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    is_admin = user_id in ADMIN_IDS
    
    if query.data == "menu_income":
        if not is_admin:
            await query.answer("❌ Только для администраторов", show_alert=True)
            return MAIN_MENU
            
        await query.edit_message_text(
            "💰 *Управление доходами*\n\n"
            "Выберите действие:",
            reply_markup=income_menu_keyboard(),
            parse_mode='Markdown'
        )
        return INCOME_NEW
    
    elif query.data == "menu_expenses":
        if not is_admin:
            await query.answer("❌ Только для администраторов", show_alert=True)
            return MAIN_MENU
            
        await query.edit_message_text(
            "💸 *Управление расходами*\n\n"
            "Выберите действие:",
            reply_markup=expenses_menu_keyboard(),
            parse_mode='Markdown'
        )
        return EXPENSE_NEW
    
    elif query.data == "menu_waitlist":
        await query.edit_message_text(
            "📋 *Лист ожидания*\n\n"
            "Выберите действие:",
            reply_markup=waitlist_menu_keyboard(is_admin=is_admin),
            parse_mode='Markdown'
        )
        return WAITLIST_BOOK
    
    elif query.data == "menu_staff":
        if not is_admin:
            await query.answer("❌ Только для администраторов", show_alert=True)
            return MAIN_MENU
            
        await query.edit_message_text(
            "👥 *Управление сотрудниками*\n\n"
            "Здесь вы можете настроить рабочее расписание специалистов.\n\n"
            "Выберите действие:",
            reply_markup=staff_menu_keyboard(),
            parse_mode='Markdown'
        )
        # Не возвращаем состоя конкретное состояние - позволяем ConversationHandler перехватить следующие действия
        return ConversationHandler.END
    
    elif query.data == "back_to_main":
        user_id = query.from_user.id
        is_admin = user_id in ADMIN_IDS
        user_name = query.from_user.first_name or "Пользователь"
        
        if is_admin:
            text = f"👋 {user_name}!\n\n🔐 Вы вошли как администратор\n\nВыберите действие:"
        else:
            text = (
                f"👋 {user_name}!\n\n"
                "📚 Онлайн-запись к специалистам образовательного центра\n\n"
                "Здесь вы можете:\n"
                "• 📝 Записаться на консультацию к логопеду, нейропсихологу или другим специалистам\n"
                "• 📅 Выбрать удобное время для занятий\n"
                "• 📊 Посмотреть свои записи\n\n"
                "Нажмите кнопку ниже, чтобы начать:"
            )
        
        await query.edit_message_text(
            text,
            reply_markup=main_menu_keyboard(is_admin=is_admin)
        )
        return MAIN_MENU
    
    return MAIN_MENU


# ============= ОБРАБОТЧИКИ ДОХОДОВ =============

def get_or_create_income_category(db, name: str) -> IncomeCategory:
    """Получить категорию дохода или создать новую"""
    category = db.query(IncomeCategory).filter(IncomeCategory.name == name).first()
    if category:
        return category
    category = IncomeCategory(name=name)
    db.add(category)
    db.commit()
    return category

async def income_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Просмотр информации о доходах"""
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "ℹ️ *Управление доходами*\n\n"
        "Доходы создаются автоматически, когда вы отмечаете запись как оплаченную в листе ожидания.\n"
        "Также вы можете добавлять прочие доходы вручную и вести категории.\n\n"
        "Выберите действие ниже:",
        reply_markup=income_menu_keyboard(),
        parse_mode='Markdown'
    )
    
    return INCOME_NEW


async def income_add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Добавление нового дохода (выбор категории)"""
    query = update.callback_query
    await query.answer()
    
    db = SessionLocal()
    try:
        categories = db.query(IncomeCategory).all()
        
        keyboard = []
        for cat in categories:
            keyboard.append([
                InlineKeyboardButton(f"💰 {cat.name}", callback_data=f"inc_cat_{cat.id}")
            ])
        keyboard.append([
            InlineKeyboardButton("➕ Новая категория", callback_data="inc_cat_add_new")
        ])
        keyboard.append([
            InlineKeyboardButton("◀️ Назад", callback_data="back_to_income")
        ])
        
        await query.edit_message_text(
            "📌 Выберите категорию дохода:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    finally:
        db.close()
    
    return INCOME_CATEGORY


async def income_category_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Категория дохода выбрана, запрос суммы"""
    query = update.callback_query
    await query.answer()
    
    category_id = int(query.data.split("_")[2])
    context.user_data['income_category_id'] = category_id
    context.user_data['state'] = 'income_amount'
    
    await query.edit_message_text(
        "Введите сумму дохода (в рублях):",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Отмена", callback_data="back_to_income")
        ]])
    )
    
    return INCOME_AMOUNT


async def income_amount_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение суммы дохода и сохранение"""
    try:
        amount = float(update.message.text)
        category_id = context.user_data.get('income_category_id')
        
        db = SessionLocal()
        try:
            category = db.query(IncomeCategory).filter(IncomeCategory.id == category_id).first()
            category_name = category.name if category else "Без категории"
            
            income = Income(
                category_id=category_id,
                amount=amount
            )
            db.add(income)
            db.commit()
            
            if GOOGLE_SHEETS_ENABLED and GOOGLE_SHEETS_ID:
                try:
                    add_income_to_sheets(
                        GOOGLE_SHEETS_ID,
                        "Прочий доход",
                        f"Категория: {category_name}",
                        amount,
                        datetime.now().strftime('%Y-%m-%d')
                    )
                except Exception as sheet_error:
                    logger.error(f"Ошибка при синхронизации с Google Sheets: {sheet_error}")
            
            context.user_data['state'] = None
            
            await update.message.reply_text(
                f"✅ Доход добавлен!\n\n"
                f"📌 Категория: {category_name}\n"
                f"💰 Сумма: {amount}₽",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад в меню доходов", callback_data="back_to_income")
                ]])
            )
        finally:
            db.close()
    except ValueError:
        await update.message.reply_text("❌ Пожалуйста, введите корректную сумму")
        return INCOME_AMOUNT
    
    return INCOME_NEW


async def income_categories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Управление категориями доходов"""
    query = update.callback_query
    await query.answer()
    
    db = SessionLocal()
    try:
        categories = db.query(IncomeCategory).all()
        
        await query.edit_message_text(
            "⚙️ *Управление категориями доходов:*",
            reply_markup=income_categories_keyboard(categories),
            parse_mode='Markdown'
        )
    finally:
        db.close()
    
    return INCOME_CATEGORIES


async def income_category_add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Добавление новой категории доходов"""
    query = update.callback_query
    await query.answer()
    
    context.user_data['state'] = 'income_cat_name'
    
    await query.edit_message_text(
        "Введите название новой категории дохода:"
    )
    return INCOME_CAT_NAME


async def income_cat_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение названия категории дохода и сохранение"""
    name = update.message.text.strip()
    
    db = SessionLocal()
    try:
        existing = db.query(IncomeCategory).filter(IncomeCategory.name == name).first()
        if existing:
            await update.message.reply_text(
                "❌ Категория с таким названием уже существует!"
            )
            return INCOME_CAT_NAME
        
        category = IncomeCategory(name=name)
        db.add(category)
        db.commit()
        
        context.user_data['state'] = None
        
        await update.message.reply_text(
            "✅ Категория добавлена!",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⚙️ Вернуться к категориям", callback_data="income_categories")
            ]])
        )
    finally:
        db.close()
    
    return INCOME_NEW


async def income_category_select(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Категория выбрана из списка категорий, запрос суммы"""
    query = update.callback_query
    await query.answer()
    
    category_id = int(query.data.split("_")[3])
    context.user_data['income_category_id'] = category_id
    context.user_data['state'] = 'income_amount'
    
    db = SessionLocal()
    try:
        category = db.query(IncomeCategory).filter(IncomeCategory.id == category_id).first()
        category_name = category.name if category else "Неизвестно"
    finally:
        db.close()
    
    await query.edit_message_text(
        f"💰 Добавление дохода в категорию \"{category_name}\"\n\n"
        "Введите сумму дохода (в рублях):",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Отмена", callback_data="income_categories")
        ]])
    )
    
    return INCOME_AMOUNT


async def income_category_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Удаление категории дохода"""
    query = update.callback_query
    await query.answer()
    
    category_id = int(query.data.split("_")[3])
    
    db = SessionLocal()
    try:
        category = db.query(IncomeCategory).filter(IncomeCategory.id == category_id).first()
        
        if not category:
            await query.edit_message_text("❌ Категория не найдена")
            return INCOME_CATEGORIES
        
        incomes_count = db.query(Income).filter(Income.category_id == category_id).count()
        if incomes_count > 0:
            await query.edit_message_text(
                f"❌ Невозможно удалить категорию \"{category.name}\"!\n\n"
                f"В этой категории {incomes_count} доходов.\n"
                "Удалите их или перенесите в другую категорию.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться к категориям", callback_data="income_categories")
                ]])
            )
            return INCOME_CATEGORIES
        
        category_name = category.name
        db.delete(category)
        db.commit()
        
        await query.edit_message_text(
            f"✅ Категория \"{category_name}\" удалена!",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⚙️ Вернуться к категориям", callback_data="income_categories")
            ]])
        )
    finally:
        db.close()
    
    return INCOME_CATEGORIES


async def income_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """История доходов - показывает текущий месяц"""
    query = update.callback_query
    await query.answer()
    
    # Инициализируем месяц как текущий
    if 'income_month' not in context.user_data:
        context.user_data['income_month'] = datetime.now()
    
    return await show_incomes_for_month(update, context)


async def show_incomes_for_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает доходы за выбранный месяц"""
    query = update.callback_query
    
    if query:
        await query.answer()
    
    month_date = context.user_data.get('income_month', datetime.now())
    
    db = SessionLocal()
    try:
        # Получаем первый день месяца
        first_day = month_date.replace(day=1)
        
        # Получаем первый день следующего месяца (для фильтрации)
        if month_date.month == 12:
            last_day = datetime(month_date.year + 1, 1, 1)
        else:
            last_day = datetime(month_date.year, month_date.month + 1, 1)
        
        # Получаем доходы за этот месяц
        incomes = db.query(Income).filter(
            Income.created_at >= first_day,
            Income.created_at < last_day
        ).all()
        
        # Ручное преобразование месяца на русский
        months_ru = {
            'January': 'Январь', 'February': 'Февраль', 'March': 'Март',
            'April': 'Апрель', 'May': 'Май', 'June': 'Июнь',
            'July': 'Июль', 'August': 'Август', 'September': 'Сентябрь',
            'October': 'Октябрь', 'November': 'Ноябрь', 'December': 'Декабрь'
        }
        month_en = first_day.strftime('%B')
        month_ru = months_ru.get(month_en, month_en)
        year = first_day.strftime('%Y')
        
        if not incomes:
            text = f"💰 *История доходов за {month_ru} {year}:*\n\nДоходов нет"
        else:
            text = f"💰 *История доходов за {month_ru} {year}:*\n\n"
            total = 0
            for income in incomes:
                category_name = income.category.name if income.category else "Без категории"
                if income.booking and income.booking.service:
                    source_text = income.booking.service.name
                    client_name = income.client.name if income.client else "Unknown"
                    item_text = f"{client_name} - {source_text}"
                else:
                    item_text = category_name
                text += f"• {item_text}: {income.amount}₽ ({income.created_at.strftime('%d.%m')})\n"
                total += income.amount
            text += f"\n*Всего за месяц: {total}₽*"
        
        # Кнопки навигации
        keyboard = [
            [
                InlineKeyboardButton("◀️ Пред. месяц", callback_data="income_prev_month"),
                InlineKeyboardButton("📅 Текущий", callback_data="income_current_month"),
                InlineKeyboardButton("Сл. месяц ▶️", callback_data="income_next_month"),
            ],
            [
                InlineKeyboardButton("◀️ Назад", callback_data="back_to_income")
            ]
        ]
        
        if query:
            await query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        else:
            # Если это первый вызов из income_history
            await update.callback_query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
    finally:
        db.close()
    
    return INCOME_HISTORY


async def back_to_income(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Возврат в меню доходов"""
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "💰 *Управление доходами*\n\n"
        "Выберите действие:",
        reply_markup=income_menu_keyboard(),
        parse_mode='Markdown'
    )
    return INCOME_NEW


async def income_prev_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает доходы предыдущего месяца"""
    query = update.callback_query
    
    current_month = context.user_data.get('income_month', datetime.now())
    
    # Вычисляем предыдущий месяц
    if current_month.month == 1:
        prev_month = datetime(current_month.year - 1, 12, 1)
    else:
        prev_month = datetime(current_month.year, current_month.month - 1, 1)
    
    context.user_data['income_month'] = prev_month
    
    return await show_incomes_for_month(update, context)


async def income_next_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает доходы следующего месяца"""
    query = update.callback_query
    
    current_month = context.user_data.get('income_month', datetime.now())
    
    # Вычисляем следующий месяц
    if current_month.month == 12:
        next_month = datetime(current_month.year + 1, 1, 1)
    else:
        next_month = datetime(current_month.year, current_month.month + 1, 1)
    
    context.user_data['income_month'] = next_month
    
    return await show_incomes_for_month(update, context)


async def income_current_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает доходы текущего месяца"""
    query = update.callback_query
    
    # Устанавливаем текущий месяц
    context.user_data['income_month'] = datetime.now()
    
    return await show_incomes_for_month(update, context)


async def expense_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """История расходов - показывает текущий месяц"""
    query = update.callback_query
    await query.answer()
    
    # Инициализируем месяц как текущий
    if 'expense_month' not in context.user_data:
        context.user_data['expense_month'] = datetime.now()
    
    return await show_expenses_for_month(update, context)


async def show_expenses_for_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает расходы за выбранный месяц"""
    query = update.callback_query
    
    if query:
        await query.answer()
    
    month_date = context.user_data.get('expense_month', datetime.now())
    
    db = SessionLocal()
    try:
        # Получаем первый день месяца
        first_day = month_date.replace(day=1)
        
        # Получаем первый день следующего месяца (для фильтрации)
        if month_date.month == 12:
            last_day = datetime(month_date.year + 1, 1, 1)
        else:
            last_day = datetime(month_date.year, month_date.month + 1, 1)
        
        # Получаем расходы за этот месяц
        expenses = db.query(Expense).filter(
            Expense.created_at >= first_day,
            Expense.created_at < last_day
        ).all()
        
        month_name = first_day.strftime('%B %Y')  # Например, "February 2026"
        month_ru = first_day.strftime('%B').replace('February', 'Февраль').replace('January', 'Январь').replace('March', 'Март')
        month_ru = first_day.strftime('%B %Y')
        
        # Ручное преобразование на русский
        months_ru = {
            'January': 'Январь', 'February': 'Февраль', 'March': 'Март',
            'April': 'Апрель', 'May': 'Май', 'June': 'Июнь',
            'July': 'Июль', 'August': 'Август', 'September': 'Сентябрь',
            'October': 'Октябрь', 'November': 'Ноябрь', 'December': 'Декабрь'
        }
        month_en = first_day.strftime('%B')
        month_ru = months_ru.get(month_en, month_en)
        year = first_day.strftime('%Y')
        
        if not expenses:
            text = f"📊 *История расходов за {month_ru} {year}:*\n\nРасходов нет"
        else:
            text = f"📊 *История расходов за {month_ru} {year}:*\n\n"
            total = 0
            for expense in expenses:
                cat_name = expense.category.name if expense.category else "Unknown"
                amount_total = expense.amount * expense.quantity
                text += f"• {cat_name}: {amount_total}₽ ({expense.created_at.strftime('%d.%m')})\n"
                total += amount_total
            text += f"\n*Всего за месяц: {total}₽*"
        
        # Кнопки навигации
        keyboard = [
            [
                InlineKeyboardButton("◀️ Пред. месяц", callback_data="expense_prev_month"),
                InlineKeyboardButton("📅 Текущий", callback_data="expense_current_month"),
                InlineKeyboardButton("Сл. месяц ▶️", callback_data="expense_next_month"),
            ],
            [
                InlineKeyboardButton("◀️ Назад", callback_data="back_to_expenses")
            ]
        ]
        
        if query:
            await query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        else:
            # Если это первый вызов из expense_history
            await update.callback_query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
    finally:
        db.close()
    
    return EXPENSE_HISTORY


async def expense_prev_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает расходы предыдущего месяца"""
    query = update.callback_query
    
    current_month = context.user_data.get('expense_month', datetime.now())
    
    # Вычисляем предыдущий месяц
    if current_month.month == 1:
        prev_month = datetime(current_month.year - 1, 12, 1)
    else:
        prev_month = datetime(current_month.year, current_month.month - 1, 1)
    
    context.user_data['expense_month'] = prev_month
    
    return await show_expenses_for_month(update, context)


async def expense_next_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает расходы следующего месяца"""
    query = update.callback_query
    
    current_month = context.user_data.get('expense_month', datetime.now())
    
    # Вычисляем следующий месяц
    if current_month.month == 12:
        next_month = datetime(current_month.year + 1, 1, 1)
    else:
        next_month = datetime(current_month.year, current_month.month + 1, 1)
    
    context.user_data['expense_month'] = next_month
    
    return await show_expenses_for_month(update, context)


async def expense_current_month(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Показывает расходы текущего месяца"""
    query = update.callback_query
    
    # Устанавливаем текущий месяц
    context.user_data['expense_month'] = datetime.now()
    
    return await show_expenses_for_month(update, context)


# ============= ОБРАБОТЧИКИ РАСХОДОВ =============

async def expense_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начало добавления новой траты"""
    query = update.callback_query
    await query.answer()
    
    db = SessionLocal()
    try:
        categories = db.query(ExpenseCategory).all()
        
        keyboard = []
        for cat in categories:
            # Убираем лишние пробелы для более компактного отображения
            keyboard.append([
                InlineKeyboardButton(f"📍 {cat.name}", callback_data=f"exp_cat_{cat.id}")
            ])
        keyboard.append([
            InlineKeyboardButton("➕ Новая категория", callback_data="exp_cat_new")
        ])
        keyboard.append([
            InlineKeyboardButton("◀️ Назад", callback_data="back_to_expenses")
        ])
        
        await query.edit_message_text(
            "📌 Выберите категорию расхода:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    finally:
        db.close()
    
    return EXPENSE_CATEGORY


async def expense_category_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Категория выбрана, запрос суммы"""
    query = update.callback_query
    await query.answer()
    
    category_id = int(query.data.split("_")[2])
    context.user_data['expense_category_id'] = category_id
    context.user_data['state'] = 'expense_amount'
    
    await query.edit_message_text(
        "Введите сумму расхода (в рублях):",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Отмена", callback_data="back_to_expenses")
        ]])
    )
    
    return EXPENSE_AMOUNT


async def expense_amount(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение суммы"""
    try:
        amount = float(update.message.text)
        context.user_data['expense_amount'] = amount
        context.user_data['state'] = 'expense_quantity'
        
        await update.message.reply_text(
            "Укажите количество (по умолчанию 1):\n"
            "(или нажмите /skip для пропуска)"
        )
        return EXPENSE_QUANTITY
    except ValueError:
        await update.message.reply_text("❌ Пожалуйста, введите корректную сумму")
        return EXPENSE_AMOUNT


async def expense_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение количества"""
    if update.message.text == "/skip":
        quantity = 1
    else:
        try:
            quantity = float(update.message.text)
        except ValueError:
            await update.message.reply_text("❌ Пожалуйста, введите корректное количество")
            return EXPENSE_QUANTITY
    
    context.user_data['expense_quantity'] = quantity
    context.user_data['state'] = 'expense_description'
    
    await update.message.reply_text(
        "Добавьте описание расхода (или нажмите /skip):"
    )
    return EXPENSE_DESCRIPTION


async def expense_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение описания и сохранение расхода"""
    try:
        if update.message.text == "/skip":
            description = ""
        else:
            description = update.message.text
        
        db = SessionLocal()
        try:
            expense = Expense(
                category_id=context.user_data['expense_category_id'],
                amount=context.user_data['expense_amount'],
                quantity=context.user_data['expense_quantity'],
                description=description
            )
            db.add(expense)
            db.commit()
            
            # Получаем информацию для подтверждения
            category_name = expense.category.name if expense.category else "Unknown"
            total_amount = expense.amount * expense.quantity
            
            # Синхронизируем с Google Sheets если включено
            if GOOGLE_SHEETS_ENABLED and GOOGLE_SHEETS_ID:
                try:
                    add_expense_to_sheets(
                        GOOGLE_SHEETS_ID,
                        category_name,
                        expense.amount,
                        expense.quantity,
                        description,
                        datetime.now().strftime('%Y-%m-%d')
                    )
                except Exception as sheet_error:
                    logger.error(f"Ошибка при синхронизации с Google Sheets: {sheet_error}")
            
            context.user_data['state'] = None
            
            confirmation_text = (
                f"✅ *Расход успешно добавлен!*\n\n"
                f"📌 Категория: {category_name}\n"
                f"💰 Сумма: {expense.amount}₽\n"
                f"📊 Количество: {expense.quantity}\n"
                f"💵 Итого: {total_amount}₽"
            )
            if description:
                confirmation_text += f"\n📝 Описание: {description}"
            
            await update.message.reply_text(
                confirmation_text,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад в меню расходов", callback_data="back_to_expenses")
                ]]),
                parse_mode='Markdown'
            )
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Ошибка при добавлении расхода: {e}")
        await update.message.reply_text(
            f"❌ Ошибка при добавлении расхода: {e}"
        )
    
    return EXPENSE_NEW


async def expense_categories(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Управление категориями расходов"""
    query = update.callback_query
    await query.answer()
    
    db = SessionLocal()
    try:
        categories = db.query(ExpenseCategory).all()
        
        await query.edit_message_text(
            "⚙️ *Управление категориями:*",
            reply_markup=expense_categories_keyboard(categories),
            parse_mode='Markdown'
        )
    finally:
        db.close()
    
    return EXPENSE_CATEGORIES


async def expense_category_add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Добавление новой категории"""
    query = update.callback_query
    await query.answer()
    
    context.user_data['state'] = 'expense_cat_name'
    
    await query.edit_message_text(
        "Введите название новой категории:"
    )
    return EXPENSE_CAT_NAME


async def expense_cat_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение названия категории и сохранение"""
    name = update.message.text.strip()
    
    db = SessionLocal()
    try:
        # Проверка существования
        existing = db.query(ExpenseCategory).filter(ExpenseCategory.name == name).first()
        if existing:
            await update.message.reply_text(
                "❌ Категория с таким названием уже существует!"
            )
            return EXPENSE_CAT_NAME
        
        category = ExpenseCategory(name=name)
        db.add(category)
        db.commit()
        
        context.user_data['state'] = None
        
        await update.message.reply_text(
            "✅ Категория добавлена!",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⚙️ Вернуться к категориям", callback_data="expense_categories")
            ]])
        )
    finally:
        db.close()
    
    return EXPENSE_NEW


async def expense_category_select(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Категория выбрана, запрос суммы для добавления расхода"""
    query = update.callback_query
    await query.answer()
    
    category_id = int(query.data.split("_")[2])
    context.user_data['expense_category_id'] = category_id
    context.user_data['state'] = 'expense_amount'
    
    db = SessionLocal()
    try:
        category = db.query(ExpenseCategory).filter(ExpenseCategory.id == category_id).first()
        category_name = category.name if category else "Неизвестно"
    finally:
        db.close()
    
    await query.edit_message_text(
        f"💰 Добавление расхода в категорию \"{category_name}\"\n\n"
        "Введите сумму расхода (в рублях):",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ Отмена", callback_data="expense_categories")
        ]])
    )
    
    return EXPENSE_AMOUNT


async def expense_category_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Удаление категории"""
    query = update.callback_query
    await query.answer()
    
    category_id = int(query.data.split("_")[2])
    
    db = SessionLocal()
    try:
        category = db.query(ExpenseCategory).filter(ExpenseCategory.id == category_id).first()
        
        if not category:
            await query.edit_message_text("❌ Категория не найдена")
            return EXPENSE_CATEGORIES
        
        # Проверяем есть ли расходы в этой категории
        expenses_count = db.query(Expense).filter(Expense.category_id == category_id).count()
        
        if expenses_count > 0:
            await query.edit_message_text(
                f"❌ Невозможно удалить категорию \"{category.name}\"!\n\n"
                f"В этой категории {expenses_count} расходов.\n"
                f"Удалите их или переместите в другую категорию.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться к категориям", callback_data="expense_categories")
                ]])
            )
            return EXPENSE_CATEGORIES
        
        # Удаляем категорию
        category_name = category.name
        db.delete(category)
        db.commit()
        
        await query.edit_message_text(
            f"✅ Категория \"{category_name}\" удалена!",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⚙️ Вернуться к категориям", callback_data="expense_categories")
            ]])
        )
    finally:
        db.close()
    
    return EXPENSE_CATEGORIES


async def back_to_expenses(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Возврат в меню расходов"""
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "💸 *Управление расходами*\n\n"
        "Выберите действие:",
        reply_markup=expenses_menu_keyboard(),
        parse_mode='Markdown'
    )
    return EXPENSE_NEW


# ============= ОБРАБОТЧИКИ ЛИСТА ОЖИДАНИЯ =============

def get_available_dates(days_ahead=14):
    """Генерирует список доступных дат для записи (следующие N дней)"""
    today = datetime.now().date()
    dates = []
    for i in range(1, days_ahead + 1):  # Начинаем с завтрашнего дня
        date = today + timedelta(days=i)
        dates.append(date)
    return dates


def get_available_time_slots(specialist_id, service_duration, selected_date):
    """
    Возвращает список свободных временных слотов для специалиста на конкретную дату
    
    Args:
        specialist_id: ID специалиста
        service_duration: Длительность услуги в минутах
        selected_date: Выбранная дата (date object)
    
    Returns:
        list: Список доступных временных слотов (time objects)
    """
    db = SessionLocal()
    try:
        # Получаем день недели (0 = Monday, 6 = Sunday)
        weekday = selected_date.weekday()
        
        # Маппинг Python weekday на DayOfWeek enum
        day_mapping = {
            0: DayOfWeek.MONDAY,
            1: DayOfWeek.TUESDAY,
            2: DayOfWeek.WEDNESDAY,
            3: DayOfWeek.THURSDAY,
            4: DayOfWeek.FRIDAY,
            5: DayOfWeek.SATURDAY,
            6: DayOfWeek.SUNDAY
        }
        day_of_week = day_mapping.get(weekday)
        
        # Получаем рабочие часы специалиста на этот день
        working_hours = db.query(WorkingHours).filter(
            WorkingHours.specialist_id == specialist_id,
            WorkingHours.day_of_week == day_of_week
        ).first()
        
        if not working_hours:
            return []  # Специалист не работает в этот день
        
        # Генерируем все возможные слоты с интервалом 30 минут
        slots = []
        current_time = datetime.combine(selected_date, working_hours.start_time)
        end_time = datetime.combine(selected_date, working_hours.end_time)
        
        while current_time + timedelta(minutes=service_duration) <= end_time:
            slots.append(current_time.time())
            current_time += timedelta(minutes=30)  # Интервал между слотами
        
        # Проверяем занятые слоты
        bookings = db.query(Booking).filter(
            Booking.specialist_id == specialist_id,
            Booking.start_datetime >= datetime.combine(selected_date, time.min),
            Booking.start_datetime < datetime.combine(selected_date + timedelta(days=1), time.min),
            Booking.status != PaymentStatus.CANCELLED
        ).all()
        
       # Удаляем занятые слоты
        available_slots = []
        for slot in slots:
            slot_start = datetime.combine(selected_date, slot)
            slot_end = slot_start + timedelta(minutes=service_duration)
            
            # Проверяем, не пересекается ли этот слот с существующими бронированиями
            is_available = True
            for booking in bookings:
                if not (slot_end <= booking.start_datetime or slot_start >= booking.end_datetime):
                    is_available = False
                    break
            
            if is_available:
                available_slots.append(slot)
        
        return available_slots
        
    finally:
        db.close()


# ============= УПРАВЛЕНИЕ РАСПИСАНИЕМ СОТРУДНИКОВ =============

async def staff_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Выбор специалиста для настройки расписания"""
    query = update.callback_query
    await query.answer()
    
    session = SessionLocal()
    try:
        specialists = session.query(Specialist).all()
        
        if not specialists:
            await query.edit_message_text(
                "⚠️ Нет специалистов в базе данных.\n\n"
                "Сначала добавьте специалистов через базу данных.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
                ]])
            )
            return STAFF_MENU
        
        keyboard = []
        for spec in specialists:
            keyboard.append([
                InlineKeyboardButton(
                    f"👤 {spec.name}",
                    callback_data=f"staff_spec_{spec.id}"
                )
            ])
        
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")])
        
        await query.edit_message_text(
            "👥 *Выберите специалиста*\n\n"
            "Для кого хотите настроить расписание?",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
        return STAFF_SELECT_SPECIALIST
    finally:
        session.close()


async def staff_view_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Просмотр текущего расписания всех специалистов"""
    query = update.callback_query
    await query.answer()
    
    session = SessionLocal()
    try:
        specialists = session.query(Specialist).all()
        
        if not specialists:
            await query.edit_message_text(
                "⚠️ Нет специалистов в базе данных.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
                ]])
            )
            return STAFF_MENU
        
        schedule_text = "📋 *Расписание специалистов*\n\n"
        
        day_names = {
            DayOfWeek.MONDAY: "Понедельник",
            DayOfWeek.TUESDAY: "Вторник",
            DayOfWeek.WEDNESDAY: "Среда",
            DayOfWeek.THURSDAY: "Четверг",
            DayOfWeek.FRIDAY: "Пятница",
            DayOfWeek.SATURDAY: "Суббота",
            DayOfWeek.SUNDAY: "Воскресенье"
        }
        
        for spec in specialists:
            # Отображаем имя и должность
            if spec.position:
                schedule_text += f"👤 *{spec.name}* ({spec.position})\n"
            else:
                schedule_text += f"👤 *{spec.name}*\n"
            
            hours = session.query(WorkingHours).filter(
                WorkingHours.specialist_id == spec.id,
                WorkingHours.active == True
            ).all()
            
            # Сортируем по значению дня недели (0=Пн, 1=Вт, ..., 6=Вс)
            hours = sorted(hours, key=lambda h: h.day_of_week.value)
            
            if not hours:
                schedule_text += "   _Расписание не настроено_\n\n"
            else:
                for h in hours:
                    day_name = day_names.get(h.day_of_week, "???")
                    start = h.start_time.strftime("%H:%M")
                    end = h.end_time.strftime("%H:%M")
                    schedule_text += f"   • {day_name}: {start} - {end}\n"
                schedule_text += "\n"
        
        await query.edit_message_text(
            schedule_text,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
            ]]),
            parse_mode='Markdown'
        )
        
        return STAFF_MENU
    finally:
        session.close()


async def staff_specialist_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Выбор дня недели для настройки расписания"""
    query = update.callback_query
    await query.answer()
    
    specialist_id = int(query.data.split("_")[-1])
    context.user_data['staff_specialist_id'] = specialist_id
    
    session = SessionLocal()
    try:
        specialist = session.query(Specialist).get(specialist_id)
        
        if not specialist:
            await query.edit_message_text("❌ Специалист не найден")
            return STAFF_MENU
        
        context.user_data['staff_specialist_name'] = specialist.name
        
        days = [
            ("Понедельник", DayOfWeek.MONDAY),
            ("Вторник", DayOfWeek.TUESDAY),
            ("Среда", DayOfWeek.WEDNESDAY),
            ("Четверг", DayOfWeek.THURSDAY),
            ("Пятница", DayOfWeek.FRIDAY),
            ("Суббота", DayOfWeek.SATURDAY),
            ("Воскресенье", DayOfWeek.SUNDAY),
        ]
        
        keyboard = []
        for day_name, day_value in days:
            # Проверяем, есть ли уже расписание на этот день
            existing = session.query(WorkingHours).filter(
                WorkingHours.specialist_id == specialist_id,
                WorkingHours.day_of_week == day_value,
                WorkingHours.active == True
            ).first()
            
            if existing:
                label = f"{day_name} ✅ ({existing.start_time.strftime('%H:%M')}-{existing.end_time.strftime('%H:%M')})"
            else:
                label = f"{day_name}"
            
            keyboard.append([
                InlineKeyboardButton(label, callback_data=f"staff_day_{day_value.value}")
            ])
        
        keyboard.append([
            InlineKeyboardButton("✅ Автозаполнение (пн-пт 9:00-18:00)", callback_data="staff_auto_weekdays")
        ])
        keyboard.append([
            InlineKeyboardButton("◀️ Назад", callback_data="staff_schedule")
        ])
        
        await query.edit_message_text(
            f"📅 *Настройка расписания: {specialist.name}*\n\n"
            "Выберите день недели для настройки или используйте автозаполнение:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
        return STAFF_SELECT_DAY
    finally:
        session.close()


async def staff_day_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка выбора дня недели"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "staff_auto_weekdays":
        # Автозаполнение пн-пт 9:00-18:00
        specialist_id = context.user_data.get('staff_specialist_id')
        specialist_name = context.user_data.get('staff_specialist_name')
        
        session = SessionLocal()
        try:
            # Удаляем старые записи
            session.query(WorkingHours).filter(
                WorkingHours.specialist_id == specialist_id
            ).delete()
            
            # Добавляем пн-пт
            weekdays = [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, 
                       DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]
            
            for day in weekdays:
                wh = WorkingHours(
                    specialist_id=specialist_id,
                    day_of_week=day,
                    start_time=time(9, 0),
                    end_time=time(18, 0),
                    active=True
                )
                session.add(wh)
            
            session.commit()
            
            await query.edit_message_text(
                f"✅ *Расписание настроено!*\n\n"
                f"👤 {specialist_name}\n"
                f"Понедельник-Пятница: 09:00 - 18:00",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ К списку специалистов", callback_data="staff_schedule")
                ], [
                    InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_main")
                ]]),
                parse_mode='Markdown'
            )
            
            return STAFF_MENU
        finally:
            session.close()
    
    else:
        # Ручной выбор дня
        day_value = int(query.data.split("_")[-1])
        context.user_data['staff_day'] = day_value
        
        await query.edit_message_text(
            "⏰ *Введите время работы*\n\n"
            "Формат: ЧЧ:ММ-ЧЧ:ММ\n"
            "Например: 09:00-18:00\n\n"
            "Или отправьте 'удалить' чтобы удалить расписание на этот день.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data=f"staff_spec_{context.user_data.get('staff_specialist_id')}")
            ]]),
            parse_mode='Markdown'
        )
        
        return STAFF_SET_TIME


async def staff_time_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка введенного времени работы"""
    text = update.message.text.strip().lower()
    
    specialist_id = context.user_data.get('staff_specialist_id')
    specialist_name = context.user_data.get('staff_specialist_name')
    day_value = context.user_data.get('staff_day')
    day_enum = DayOfWeek(day_value)
    
    day_names = {
        DayOfWeek.MONDAY: "Понедельник",
        DayOfWeek.TUESDAY: "Вторник",
        DayOfWeek.WEDNESDAY: "Среда",
        DayOfWeek.THURSDAY: "Четверг",
        DayOfWeek.FRIDAY: "Пятница",
        DayOfWeek.SATURDAY: "Суббота",
        DayOfWeek.SUNDAY: "Воскресенье"
    }
    day_name = day_names.get(day_enum, "???")
    
    session = SessionLocal()
    try:
        if text == "удалить":
            # Удаление расписания
            session.query(WorkingHours).filter(
                WorkingHours.specialist_id == specialist_id,
                WorkingHours.day_of_week == day_enum
            ).delete()
            session.commit()
            
            await update.message.reply_text(
                f"✅ Расписание на {day_name} удалено!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ К списку специалистов", callback_data="staff_schedule")
                ], [
                    InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_main")
                ]])
            )
            
            return STAFF_MENU
        
        # Парсинг времени
        if "-" not in text:
            await update.message.reply_text(
                "❌ Неверный формат!\n\n"
                "Используйте формат: ЧЧ:ММ-ЧЧ:ММ\n"
                "Например: 09:00-18:00"
            )
            return STAFF_SET_TIME
        
        start_str, end_str = text.split("-")
        start_str = start_str.strip()
        end_str = end_str.strip()
        
        try:
            start_h, start_m = map(int, start_str.split(":"))
            end_h, end_m = map(int, end_str.split(":"))
            
            start_time_obj = time(start_h, start_m)
            end_time_obj = time(end_h, end_m)
        except:
            await update.message.reply_text(
                "❌ Неверный формат времени!\n\n"
                "Используйте формат: ЧЧ:ММ-ЧЧ:ММ\n"
                "Например: 09:00-18:00"
            )
            return STAFF_SET_TIME
        
        # Удаляем старую запись если есть
        session.query(WorkingHours).filter(
            WorkingHours.specialist_id == specialist_id,
            WorkingHours.day_of_week == day_enum
        ).delete()
        
        # Добавляем новую
        wh = WorkingHours(
            specialist_id=specialist_id,
            day_of_week=day_enum,
            start_time=start_time_obj,
            end_time=end_time_obj,
            active=True
        )
        session.add(wh)
        session.commit()
        
        await update.message.reply_text(
            f"✅ *Расписание сохранено!*\n\n"
            f"👤 {specialist_name}\n"
            f"{day_name}: {start_time_obj.strftime('%H:%M')} - {end_time_obj.strftime('%H:%M')}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("➕ Добавить еще день", callback_data=f"staff_spec_{specialist_id}")
            ], [
                InlineKeyboardButton("◀️ К списку специалистов", callback_data="staff_schedule")
            ], [
                InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_main")
            ]]),
            parse_mode='Markdown'
        )
        
        return STAFF_MENU
    finally:
        session.close()


async def staff_add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начало добавления нового сотрудника"""
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "➕ *Добавление нового сотрудника*\n\n"
        "Введите ФИО сотрудника:",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
        ]]),
        parse_mode='Markdown'
    )
    
    return STAFF_ADD_NAME


async def staff_add_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка введенного имени нового сотрудника"""
    name = update.message.text.strip()
    
    if not name or len(name) < 2:
        await update.message.reply_text(
            "❌ Имя слишком короткое. Пожалуйста, введите корректное ФИО:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
            ]])
        )
        return STAFF_ADD_NAME
    
    # Сохраняем имя и спрашиваем должность
    context.user_data['new_staff_name'] = name
    
    await update.message.reply_text(
        f"👤 *Добавление сотрудника*\n\n"
        f"ФИО: {name}\n\n"
        f"Теперь укажите должность/специализацию:\n"
        f"(например: Логопед, Нейропсихолог, Преподаватель, Педагог-психолог и т.д.)",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
        ]]),
        parse_mode='Markdown'
    )
    
    return STAFF_ADD_POSITION


async def staff_add_position_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка введенной должности нового сотрудника"""
    position = update.message.text.strip()
    name = context.user_data.get('new_staff_name')
    
    if not position or len(position) < 2:
        await update.message.reply_text(
            "❌ Должность слишком короткая. Пожалуйста, введите корректную должность:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
            ]])
        )
        return STAFF_ADD_POSITION
    
    session = SessionLocal()
    try:
        # Проверяем, нет ли уже такого сотрудника
        existing = session.query(Specialist).filter(Specialist.name == name).first()
        if existing:
            await update.message.reply_text(
                f"⚠️ Сотрудник с именем '{name}' уже существует!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ В меню сотрудников", callback_data="menu_staff")
                ], [
                    InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_main")
                ]])
            )
            return STAFF_MENU
        
        # Создаем нового сотрудника
        new_specialist = Specialist(name=name, position=position)
        session.add(new_specialist)
        session.commit()
        session.refresh(new_specialist)
        
        await update.message.reply_text(
            f"✅ *Сотрудник добавлен!*\n\n"
            f"👤 {name}\n"
            f"💼 {position}\n"
            f"ID: {new_specialist.id}\n\n"
            f"Теперь можно настроить расписание для этого сотрудника.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⏰ Настроить расписание", callback_data=f"staff_spec_{new_specialist.id}")
            ], [
                InlineKeyboardButton("◀️ В меню сотрудников", callback_data="menu_staff")
            ], [
                InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_main")
            ]]),
            parse_mode='Markdown'
        )
        
        # Очищаем временные данные
        context.user_data.pop('new_staff_name', None)
        
        return STAFF_MENU
    except Exception as e:
        session.rollback()
        await update.message.reply_text(
            f"❌ Ошибка при добавлении сотрудника: {str(e)}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
            ]])
        )
        return STAFF_MENU
    finally:
        session.close()


async def staff_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Выбор сотрудника для удаления"""
    query = update.callback_query
    await query.answer()
    
    session = SessionLocal()
    try:
        specialists = session.query(Specialist).all()
        
        if not specialists:
            await query.edit_message_text(
                "⚠️ Нет сотрудников в базе данных.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
                ]])
            )
            return STAFF_MENU
        
        keyboard = []
        for spec in specialists:
            # Подсчитываем количество записей
            bookings_count = session.query(Booking).filter(
                Booking.specialist_id == spec.id
            ).count()
            
            # Формируем метку с должностью
            if spec.position:
                label = f"🗑️ {spec.name} ({spec.position})"
            else:
                label = f"🗑️ {spec.name}"
            
            if bookings_count > 0:
                label += f" - {bookings_count} записей"
            
            keyboard.append([
                InlineKeyboardButton(label, callback_data=f"staff_del_{spec.id}")
            ])
        
        keyboard.append([
            InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
        ])
        
        await query.edit_message_text(
            "🗑️ *Удаление сотрудника*\n\n"
            "⚠️ Внимание! При удалении сотрудника будут также удалены:\n"
            "• Расписание работы\n"
            "• Все записи клиентов к этому специалисту\n\n"
            "Выберите сотрудника для удаления:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
        return STAFF_DELETE_SELECT
    finally:
        session.close()


async def staff_delete_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Подтверждение удаления сотрудника"""
    query = update.callback_query
    await query.answer()
    
    specialist_id = int(query.data.split("_")[-1])
    
    session = SessionLocal()
    try:
        specialist = session.query(Specialist).get(specialist_id)
        
        if not specialist:
            await query.edit_message_text(
                "❌ Сотрудник не найден.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
                ]])
            )
            return STAFF_MENU
        
        # Подсчитываем связанные данные
        bookings_count = session.query(Booking).filter(Booking.specialist_id == specialist_id).count()
        hours_count = session.query(WorkingHours).filter(WorkingHours.specialist_id == specialist_id).count()
        
        # Формируем текст с должностью
        specialist_info = f"👤 Сотрудник: {specialist.name}"
        if specialist.position:
            specialist_info += f"\n💼 Должность: {specialist.position}"
        
        await query.edit_message_text(
            f"⚠️ *Подтверждение удаления*\n\n"
            f"{specialist_info}\n\n"
            f"Будет удалено:\n"
            f"• Расписаний: {hours_count}\n"
            f"• Записей клиентов: {bookings_count}\n\n"
            f"Вы уверены?",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Да, удалить", callback_data=f"staff_del_confirm_{specialist_id}"),
                InlineKeyboardButton("❌ Отмена", callback_data="staff_delete")
            ]]),
            parse_mode='Markdown'
        )
        
        return STAFF_DELETE_SELECT
    finally:
        session.close()


async def staff_delete_execute(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Выполнение удаления сотрудника"""
    query = update.callback_query
    await query.answer()
    
    specialist_id = int(query.data.split("_")[-1])
    
    session = SessionLocal()
    try:
        specialist = session.query(Specialist).get(specialist_id)
        
        if not specialist:
            await query.edit_message_text(
                "❌ Сотрудник не найден.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
                ]])
            )
            return STAFF_MENU
        
        name = specialist.name
        
        # Удаляем все связанные записи
        session.query(WorkingHours).filter(WorkingHours.specialist_id == specialist_id).delete()
        session.query(Booking).filter(Booking.specialist_id == specialist_id).delete()
        
        # Удаляем самого сотрудника
        session.delete(specialist)
        session.commit()
        
        await query.edit_message_text(
            f"✅ *Сотрудник удален*\n\n"
            f"👤 {name}\n\n"
            f"Все связанные данные (расписание и записи) также удалены.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ В меню сотрудников", callback_data="menu_staff")
            ], [
                InlineKeyboardButton("🏠 В главное меню", callback_data="back_to_main")
            ]]),
            parse_mode='Markdown'
        )
        
        return STAFF_MENU
    except Exception as e:
        session.rollback()
        await query.edit_message_text(
            f"❌ Ошибка при удалении сотрудника: {str(e)}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад", callback_data="menu_staff")
            ]])
        )
        return STAFF_MENU
    finally:
        session.close()


async def waitlist_book(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Запись в лист ожидания - вопрос кто записывается"""
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("👤 Записываюсь сам(а)", callback_data="wait_who_self")],
        [InlineKeyboardButton("👶 Записываю ребенка", callback_data="wait_who_child")],
        [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
    ]
    
    await query.edit_message_text(
        "🎯 Выберите, кто будет посещать занятия:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    
    return WAITLIST_WHO


async def waitlist_who_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка выбора: сам или ребенок"""
    query = update.callback_query
    await query.answer()
    
    is_for_child = query.data == "wait_who_child"
    context.user_data['is_for_child'] = is_for_child
    
    if is_for_child:
        context.user_data['state'] = 'waitlist_child_name'
        await query.edit_message_text(
            "👶 Как зовут ребенка? (Укажите ФИО)"
        )
        return WAITLIST_CHILD_NAME
    else:
        context.user_data['state'] = 'waitlist_name'
        await query.edit_message_text(
            "👤 Укажите ваше ФИО:"
        )
        return CLIENT_NAME


async def waitlist_child_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение имени ребенка"""
    child_name = update.message.text.strip()
    
    if not child_name or len(child_name) < 2:
        await update.message.reply_text(
            "❌ Пожалуйста, введите корректное ФИО ребенка (минимум 2 символа)"
        )
        return WAITLIST_CHILD_NAME
    
    context.user_data['child_name'] = child_name
    context.user_data['state'] = 'waitlist_child_age'
    
    await update.message.reply_text(
        f"✅ Ребенок: {child_name}\n\n"
        "🎂 Укажите возраст ребенка (целое число, например: 5):"
    )
    
    return WAITLIST_CHILD_AGE


async def waitlist_child_age_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение возраста ребенка"""
    try:
        age = int(update.message.text.strip())
        if age < 0 or age > 18:
            raise ValueError()
    except ValueError:
        await update.message.reply_text(
            "❌ Пожалуйста, введите корректный возраст (от 0 до 18 лет)"
        )
        return WAITLIST_CHILD_AGE
    
    context.user_data['child_age'] = age
    
    # Теперь запрашиваем ФИО родителя для контакта
    context.user_data['state'] = 'waitlist_name'
    await update.message.reply_text(
        "👤 Укажите ФИО родителя/представителя (как к вам обращаться):"
    )
    
    return CLIENT_NAME


async def waitlist_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение ФИО и запрос контакта"""
    client_name = update.message.text.strip()
    
    if not client_name or len(client_name) < 2:
        await update.message.reply_text(
            "❌ Пожалуйста, введите корректное ФИО (минимум 2 символа)"
        )
        return CLIENT_NAME
    
    context.user_data['waitlist_client_name'] = client_name
    context.user_data['state'] = 'waitlist_contact'
    
    await update.message.reply_text(
        "📱 Укажите контактный телефон для подтверждения записи.\n"
        "Можно нажать кнопку ниже или ввести вручную:",
        reply_markup=request_contact_keyboard()
    )
    
    return WAITLIST_CONTACT


async def waitlist_contact_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение контакта для подтверждения записи"""
    contact_phone = None
    if update.message.contact and update.message.contact.phone_number:
        contact_phone = update.message.contact.phone_number
    else:
        contact_phone = (update.message.text or "").strip()
    
    digits = re.sub(r"\D", "", contact_phone or "")
    if not contact_phone or len(digits) < 6:
        await update.message.reply_text(
            "❌ Пожалуйста, укажите корректный номер телефона."
        )
        return WAITLIST_CONTACT
    
    context.user_data['contact_phone'] = contact_phone
    context.user_data['state'] = None
    
    await update.message.reply_text(
        "✅ Контакт сохранен.",
        reply_markup=remove_keyboard()
    )
    
    client_name = context.user_data.get('waitlist_client_name', update.effective_user.first_name or "Пользователь")
    
    # Если запись для ребенка, предложить добавить других участников
    is_for_child = context.user_data.get('is_for_child', False)
    if is_for_child:
        return await ask_more_participants(update, context)
    
    return await send_specialist_selection(update, context, client_name)


async def ask_more_participants(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Предложить добавить других участников (детей, взрослых)"""
    keyboard = [
        [InlineKeyboardButton("➕ Добавить ещё участников", callback_data="add_participants_yes")],
        [InlineKeyboardButton("❌ Нет, только этот ребенок", callback_data="add_participants_no")],
        [InlineKeyboardButton("◀️ Отмена", callback_data="back_to_waitlist")]
    ]
    
    await update.message.reply_text(
        "👨‍👩‍👧‍👦 Записывается группа? Можно добавить других детей или взрослых (например, брата, маму).\n\n"
        "Добавить других участников?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    
    return WAITLIST_PARTICIPANTS


async def handle_add_participants(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка выбора добавления участников"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "add_participants_no":
        client_name = context.user_data.get('waitlist_client_name', query.from_user.first_name or "Пользователь")
        return await send_specialist_selection(update, context, client_name)
    
    # add_participants_yes
    context.user_data['additional_participants'] = {"adults": [], "children": []}
    context.user_data['state'] = 'participant_name'
    
    await query.edit_message_text(
        "👤 Укажите ФИ участника (введите имя или 'Готово' чтобы закончить):"
    )
    
    return WAITLIST_PARTICIPANT_NAME


async def participant_name_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение имени участника"""
    name = update.message.text.strip()
    
    if name.lower() == "готово":
        context.user_data['state'] = None
        client_name = context.user_data.get('waitlist_client_name', update.effective_user.first_name or "Пользователь")
        return await send_specialist_selection(update, context, client_name)
    
    if not name or len(name) < 2:
        await update.message.reply_text("❌ Пожалуйста, введите корректное имя")
        return WAITLIST_PARTICIPANT_NAME
    
    context.user_data['current_participant_name'] = name
    context.user_data['state'] = 'participant_age'
    
    await update.message.reply_text(
        f"🎂 Укажите возраст {name} (только число, или 'н' если взрослый):"
    )
    
    return WAITLIST_PARTICIPANT_AGE


async def participant_age_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение возраста участника"""
    age_input = update.message.text.strip().lower()
    name = context.user_data.get('current_participant_name', 'Участник')
    
    if age_input == 'н':
        # Это взрослый
        context.user_data['additional_participants']['adults'].append(name)
        added_text = f"✅ Добавлен взрослый: {name}"
    else:
        try:
            age = int(age_input)
            if age < 0 or age > 18:
                raise ValueError()
            context.user_data['additional_participants']['children'].append({"name": name, "age": age})
            added_text = f"✅ Добавлен ребенок: {name}, {age} лет"
        except ValueError:
            await update.message.reply_text("❌ Укажите корректный возраст или 'н' для взрослого")
            return WAITLIST_PARTICIPANT_AGE
    
    context.user_data['state'] = 'participant_name'
    
    keyboard = [
        [InlineKeyboardButton("➕ Добавить ещё одного", callback_data="participant_continue")],
        [InlineKeyboardButton("✅ Готово", callback_data="participant_done")]
    ]
    
    await update.message.reply_text(
        f"{added_text}\n\n"
        "Добавить ещё участников?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    
    return WAITLIST_PARTICIPANT_NAME


async def handle_participant_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Завершение добавления участников и переход к выбору специалиста"""
    query = update.callback_query
    await query.answer()
    
    context.user_data['state'] = None
    client_name = context.user_data.get('waitlist_client_name', query.from_user.first_name or "Пользователь")
    
    return await send_specialist_selection(update, context, client_name)


async def handle_participant_continue(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Продолжить добавлять участников"""
    query = update.callback_query
    await query.answer()
    
    context.user_data['state'] = 'participant_name'
    
    await query.edit_message_text(
        "👤 Укажите ФИ следующего участника (или 'Готово'):"
    )
    
    return WAITLIST_PARTICIPANT_NAME



async def send_specialist_selection(update: Update, context: ContextTypes.DEFAULT_TYPE, client_name: str) -> int:
    """Показать список специалистов после ввода данных клиента"""
    db = SessionLocal()
    try:
        specialists = db.query(Specialist).filter(Specialist.active == True).all()
        
        if not specialists:
            if update.callback_query:
                await update.callback_query.answer("❌ Специалисты не найдены.")
            else:
                await update.message.reply_text("❌ Специалисты не найдены.")
            return WAITLIST_SPECIALIST
        
        keyboard = []
        for specialist in specialists:
            if specialist.position:
                label = f"👤 {specialist.name} ({specialist.position})"
            else:
                label = f"👤 {specialist.name}"
            
            keyboard.append([
                InlineKeyboardButton(
                    label,
                    callback_data=f"wait_specialist_{specialist.id}"
                )
            ])
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")])
        
        message_text = (
            f"✅ Спасибо, {client_name}!\n\n"
            "👥 Выберите специалиста:"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                message_text,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.message.reply_text(
                message_text,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
    finally:
        db.close()
    
    return WAITLIST_SPECIALIST




async def waitlist_specialist_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Специалист выбран, запрашиваем услугу"""
    query = update.callback_query
    await query.answer()
    
    specialist_id = int(query.data.split("_")[2])
    context.user_data['waitlist_specialist_id'] = specialist_id
    
    db = SessionLocal()
    try:
        specialist = db.query(Specialist).filter(Specialist.id == specialist_id).first()
        context.user_data['waitlist_specialist_name'] = specialist.name
        
        services = db.query(Service).all()
        
        if not services:
            await query.edit_message_text(
                "❌ Услуги не найдены."
            )
            return WAITLIST_SPECIALIST
        
        keyboard = []
        for service in services:
            keyboard.append([
                InlineKeyboardButton(
                    f"{service.name} ({service.price}₽, {service.duration_minutes}мин)",
                    callback_data=f"wait_service_{service.id}"
                )
            ])
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")])
        
        await query.edit_message_text(
            f"✅ Специалист: {specialist.name}\n\n"
            "Выберите услугу:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    finally:
        db.close()
    
    return WAITLIST_SERVICE


async def waitlist_service_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Услуга выбрана, показываем доступные даты"""
    query = update.callback_query
    await query.answer()
    
    service_id = int(query.data.split("_")[2])
    context.user_data['waitlist_service_id'] = service_id
    
    db = SessionLocal()
    try:
        service = db.query(Service).filter(Service.id == service_id).first()
        context.user_data['waitlist_service_name'] = service.name
        context.user_data['waitlist_service_duration'] = service.duration_minutes
        context.user_data['waitlist_service_price'] = service.price
        
        # Генерируем кнопки с доступными датами
        available_dates = get_available_dates(days_ahead=14)
        
        keyboard = []
        # Показываем по 2 даты в ряд
        for i in range(0, len(available_dates), 2):
            row = []
            for j in range(2):
                if i + j < len(available_dates):
                    date = available_dates[i + j]
                    # Форматируем дату: "Пн 22.02"
                    days_ru = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
                    day_name = days_ru[date.weekday()]
                    date_str = date.strftime('%d.%m')
                    
                    row.append(InlineKeyboardButton(
                        f"{day_name} {date_str}",
                        callback_data=f"wait_date_{date.strftime('%Y%m%d')}"
                    ))
            keyboard.append(row)
        
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")])
        
        await query.edit_message_text(
            f"✅ Вы выбрали: {service.name}\n\n"
            f"📅 Выберите дату для записи:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    finally:
        db.close()
    
    return WAITLIST_DATE


async def waitlist_date_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Дата выбрана, показываем доступные временные слоты"""
    query = update.callback_query
    await query.answer()
    
    # Извлекаем дату из callback_data: "wait_date_20260222"
    date_str = query.data.split("_")[2]  # "20260222"
    selected_date = datetime.strptime(date_str, "%Y%m%d").date()
    
    # Сохраняем выбранную дату
    context.user_data['waitlist_date'] = selected_date
    
    # Получаем доступные слоты
    specialist_id = context.user_data.get('waitlist_specialist_id')
    service_duration = context.user_data.get('waitlist_service_duration', 60)
    
    available_slots = get_available_time_slots(specialist_id, service_duration, selected_date)
    
    if not available_slots:
        await query.edit_message_text(
            f"❌ К сожалению, на {selected_date.strftime('%d.%m.%Y')} нет свободных слотов.\n\n"
            "Пожалуйста, выберите другую дату.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Назад к датам", callback_data=f"wait_service_{context.user_data.get('waitlist_service_id')}")
            ]])
        )
        return WAITLIST_DATE
    
    # Формируем кнопки со временными слотами (по 3 в ряд)
    keyboard = []
    for i in range(0, len(available_slots), 3):
        row = []
        for j in range(3):
            if i + j < len(available_slots):
                slot = available_slots[i + j]
                time_str = slot.strftime('%H:%M')
                row.append(InlineKeyboardButton(
                    f"🕐 {time_str}",
                    callback_data=f"wait_time_{time_str.replace(':', '')}"
                ))
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton("◀️ Назад к датам", callback_data=f"wait_service_{context.user_data.get('waitlist_service_id')}")])
    
    # Форматируем дату по-русски
    days_ru = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    day_name = days_ru[selected_date.weekday()]
    
    await query.edit_message_text(
        f"📅 Дата: {day_name}, {selected_date.strftime('%d.%m.%Y')}\n\n"
        f"🕐 Выберите удобное время:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    
    return WAITLIST_TIME


async def ask_prepay(update: Update, context: ContextTypes.DEFAULT_TYPE, start_datetime: datetime, end_datetime: datetime, time_str: str) -> int:
    """Запрос предоплаты перед созданием записи"""
    context.user_data['waitlist_start_datetime'] = start_datetime
    context.user_data['waitlist_end_datetime'] = end_datetime
    context.user_data['waitlist_time_str'] = time_str
    context.user_data['state'] = None
    
    service_price = context.user_data.get('waitlist_service_price') or 0
    prepay_amount = int(round(service_price * PREPAY_PERCENT)) if service_price else 0
    context.user_data['waitlist_prepay_amount'] = prepay_amount
    
    percent_text = f"{int(PREPAY_PERCENT * 100)}%"
    if prepay_amount > 0:
        amount_text = f"{prepay_amount} CLP"
    else:
        amount_text = "сумма уточняется"
    
    text = (
        "💳 Для подтверждения записи требуется предоплата.\n"
        f"Размер: {percent_text} от стоимости услуги.\n"
        f"Сумма: {amount_text}.\n\n"
        "Готовы внести предоплату?"
    )
    
    keyboard = [
        [InlineKeyboardButton("✅ Да", callback_data="prepay_yes"), InlineKeyboardButton("❌ Нет", callback_data="prepay_no")],
        [InlineKeyboardButton("◀️ Отмена", callback_data="back_to_waitlist")]
    ]
    markup = InlineKeyboardMarkup(keyboard)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)
    
    return WAITLIST_PREPAY


async def waitlist_prepay_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработка ответа по предоплате и создание записи"""
    query = update.callback_query
    await query.answer()
    
    prepayment_required = query.data == "prepay_yes"
    
    # Если выбрана предоплата и включены автоматические платежи - отправляем инвойс
    if prepayment_required and PAYMENT_ENABLED and PAYMENT_TOKEN:
        return await send_payment_invoice(update, context)
    
    # Иначе используем старый процесс
    return await finalize_booking(update, context, prepayment_required)


async def finalize_booking(update: Update, context: ContextTypes.DEFAULT_TYPE, prepayment_required: bool) -> int:
    """Создание записи после выбора предоплаты"""
    start_datetime = context.user_data.get('waitlist_start_datetime')
    end_datetime = context.user_data.get('waitlist_end_datetime')
    time_str = context.user_data.get('waitlist_time_str')
    
    if not start_datetime or not end_datetime or not time_str:
        if update.callback_query:
            await update.callback_query.edit_message_text("❌ Не вижу выбранное время. Начните запись заново.")
        else:
            await update.message.reply_text("❌ Не вижу выбранное время. Начните запись заново.")
        return ConversationHandler.END
    
    duration_minutes = context.user_data.get('waitlist_service_duration', 60)
    service_price = context.user_data.get('waitlist_service_price') or 0
    prepay_amount = int(round(service_price * PREPAY_PERCENT)) if service_price else None
    prepayment_paid = False
    
    db = SessionLocal()
    try:
        client_name = context.user_data.get('waitlist_client_name', update.effective_user.first_name or "Пользователь")
        contact_phone = context.user_data.get('contact_phone')
        is_for_child = context.user_data.get('is_for_child', False)
        child_name = context.user_data.get('child_name') if is_for_child else None
        child_age = context.user_data.get('child_age') if is_for_child else None
        
        client = db.query(Client).filter(
            Client.telegram_id == update.effective_user.id
        ).first()
        
        if not client:
            client = Client(
                telegram_id=update.effective_user.id,
                name=client_name,
                phone=contact_phone
            )
            db.add(client)
            db.commit()
        else:
            if client_name and client_name != client.name:
                client.name = client_name
            if contact_phone and contact_phone != client.phone:
                client.phone = contact_phone
            db.commit()
        
        booking = Booking(
            client_id=client.id,
            specialist_id=context.user_data.get('waitlist_specialist_id'),
            service_id=context.user_data.get('waitlist_service_id'),
            start_datetime=start_datetime,
            end_datetime=end_datetime,
            status=PaymentStatus.PENDING,
            is_for_child=is_for_child,
            child_name=child_name,
            child_age=child_age,
            contact_phone=contact_phone,
            prepayment_required=prepayment_required,
            prepayment_amount=prepay_amount if prepayment_required else None,
            prepayment_paid=prepayment_paid if prepayment_required else False,
            additional_participants=json.dumps(context.user_data.get('additional_participants')) if context.user_data.get('additional_participants') else None
        )
        db.add(booking)
        db.commit()
        
        if is_for_child and child_name:
            age_text = f"{child_age} лет" if child_age is not None else "возраст не указан"
            client_line = f"👤 Представитель: {client_name}\n"
            child_line = f"👶 Ребенок: {child_name} ({age_text})\n"
        else:
            client_line = f"👤 Клиент: {client_name}\n"
            child_line = ""
        
        # Добавляем других участников 
        participants_line = ""
        if context.user_data.get('additional_participants'):
            participants = context.user_data.get('additional_participants')
            for child in participants.get('children', []):
                child_age_text = f"{child.get('age')} лет" if child.get('age') is not None else "возраст не указан"
                participants_line += f"👶 {child.get('name')} ({child_age_text})\n"
            for adult in participants.get('adults', []):
                participants_line += f"👨 {adult}\n"
        
        contact_line = f"📞 Контакт: {contact_phone}\n" if contact_phone else ""
        
        if prepayment_required:
            amount_text = f"{prepay_amount} CLP" if prepay_amount is not None else "сумма не указана"
            prepay_line = f"💳 Предоплата: {amount_text} — ожидается\n"
        else:
            prepay_line = "💳 Предоплата: не требуется\n"
        
        admin_message = (
            f"🔔 *НОВАЯ ЗАПИСЬ*\n\n"
            f"{client_line}"
            f"{child_line}"
            f"{participants_line}"
            f"{contact_line}"
            f"{prepay_line}"
            f"📌 Услуга: {context.user_data.get('waitlist_service_name', 'Неизвестно')}\n"
            f"👨‍💼 Специалист: {context.user_data.get('waitlist_specialist_name', 'Unknown')}\n"
            f"🕐 {start_datetime.strftime('%d.%m.%Y %H:%M')} - {end_datetime.strftime('%H:%M')}\n"
            f"⏳ Статус: Ожидает подтверждения\n\n"
            f"💡 Откройте админ-панель чтобы подтвердить или отклонить запись"
        )
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=admin_message,
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Ошибка при отправке уведомления администратору {admin_id}: {e}")
        
        if prepayment_required:
            amount_text = f"{prepay_amount} CLP" if prepay_amount is not None else "сумма уточняется"
            prepay_client_text = f"💳 Предоплата: {amount_text} — ожидается\n"
        else:
            prepay_client_text = "💳 Предоплата: не требуется\n"
        
        success_text = (
            f"✅ Запись успешно создана!\n\n"
            f"📋 Детали:\n"
            f"Услуга: {context.user_data.get('waitlist_service_name', 'Неизвестно')}\n"
            f"Дата: {start_datetime.strftime('%d.%m.%Y')}\n"
            f"Время: {time_str}\n"
            f"Длительность: {duration_minutes} минут\n"
            f"{prepay_client_text}\n"
            f"⏳ Статус: Ожидание подтверждения\n"
            f"Администратор уведомлен о вашей записи!"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                success_text,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться в меню", callback_data="back_to_main")
                ]])
            )
        else:
            await update.message.reply_text(
                success_text,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться в меню", callback_data="back_to_main")
                ]])
            )
    except Exception as db_error:
        logger.error(f"Ошибка при создании записи: {db_error}")
        error_text = (
            f"❌ Ошибка при создании записи: {db_error}\n"
            "Пожалуйста, попробуйте позже."
        )
        if update.callback_query:
            await update.callback_query.edit_message_text(
                error_text,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться в меню", callback_data="back_to_main")
                ]])
            )
        else:
            await update.message.reply_text(error_text)
    finally:
        db.close()
    
    return ConversationHandler.END


async def send_payment_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отправка платежного инвойса для предоплаты"""
    service_price = context.user_data.get('waitlist_service_price') or 0
    prepay_amount = int(round(service_price * PREPAY_PERCENT)) if service_price else 0
    
    if prepay_amount <= 0:
        await update.callback_query.edit_message_text(
            "❌ Ошибка: сумма предоплаты не определена. Начните запись заново."
        )
        return ConversationHandler.END
    
    # Создаем временное бронирование со статусом ожидания оплаты
    start_datetime = context.user_data.get('waitlist_start_datetime')
    end_datetime = context.user_data.get('waitlist_end_datetime')
    
    if not start_datetime or not end_datetime:
        await update.callback_query.edit_message_text(
            "❌ Не вижу выбранное время. Начните запись заново."
        )
        return ConversationHandler.END
    
    db = SessionLocal()
    try:
        client_name = context.user_data.get('waitlist_client_name', update.effective_user.first_name or "Пользователь")
        contact_phone = context.user_data.get('contact_phone')
        is_for_child = context.user_data.get('is_for_child', False)
        child_name = context.user_data.get('child_name') if is_for_child else None
        child_age = context.user_data.get('child_age') if is_for_child else None
        
        client = db.query(Client).filter(
            Client.telegram_id == update.effective_user.id
        ).first()
        
        if not client:
            client = Client(
                telegram_id=update.effective_user.id,
                name=client_name,
                phone=contact_phone
            )
            db.add(client)
            db.commit()
        else:
            if client_name and client_name != client.name:
                client.name = client_name
            if contact_phone and contact_phone != client.phone:
                client.phone = contact_phone
            db.commit()
        
        # Создаем бронирование со статусом ожидания оплаты
        payment_expires_at = datetime.now() + timedelta(minutes=PAYMENT_TIMEOUT_MINUTES)
        
        booking = Booking(
            client_id=client.id,
            specialist_id=context.user_data.get('waitlist_specialist_id'),
            service_id=context.user_data.get('waitlist_service_id'),
            start_datetime=start_datetime,
            end_datetime=end_datetime,
            status=PaymentStatus.PENDING,
            is_for_child=is_for_child,
            child_name=child_name,
            child_age=child_age,
            contact_phone=contact_phone,
            prepayment_required=True,
            prepayment_amount=prepay_amount,
            prepayment_paid=False,
            payment_pending=True,
            payment_expires_at=payment_expires_at,
            additional_participants=json.dumps(context.user_data.get('additional_participants')) if context.user_data.get('additional_participants') else None
        )
        db.add(booking)
        db.commit()
        
        # Сохраняем ID бронирования
        booking_id = booking.id
        context.user_data['pending_booking_id'] = booking_id
        
        # Формируем описание платежа
        service_name = context.user_data.get('waitlist_service_name', 'Услуга')
        time_str = context.user_data.get('waitlist_time_str', '')
        date_str = start_datetime.strftime('%d.%m.%Y')
        
        title = f"Предоплата за {service_name}"
        description = f"Запись на {date_str} {time_str}"
        payload = f"booking_{booking_id}"
        
        # Отправляем инвойс
        prices = [LabeledPrice(label=f"Предоплата", amount=prepay_amount * 100)]  # Сумма в копейках
        
        await context.bot.send_invoice(
            chat_id=update.effective_user.id,
            title=title,
            description=description,
            payload=payload,
            provider_token=PAYMENT_TOKEN,
            currency=PAYMENT_CURRENCY,
            prices=prices,
            start_parameter='booking-payment'
        )
        
        # Сообщение с таймером
        await update.callback_query.edit_message_text(
            f"💳 *Оплата предоплаты*\n\n"
            f"Сумма: {prepay_amount} {PAYMENT_CURRENCY}\n"
            f"⏰ У вас есть {PAYMENT_TIMEOUT_MINUTES} минут для оплаты.\n\n"
            f"⚠️ Если оплата не будет получена в течение {PAYMENT_TIMEOUT_MINUTES} минут, "
            f"бронирование будет автоматически отменено.",
            parse_mode='Markdown'
        )
        
    except Exception as e:
        logger.error(f"Ошибка при отправке инвойса: {e}")
        await update.callback_query.edit_message_text(
            f"❌ Ошибка при создании платежа: {e}\n"
            "Пожалуйста, попробуйте позже."
        )
        if 'booking_id' in locals():
            # Удаляем незавершенное бронирование
            try:
                booking_to_delete = db.query(Booking).filter(Booking.id == booking_id).first()
                if booking_to_delete:
                    db.delete(booking_to_delete)
                    db.commit()
            except Exception as del_error:
                logger.error(f"Ошибка при удалении бронирования: {del_error}")
    finally:
        db.close()
    
    return ConversationHandler.END


async def waitlist_time_selected(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Время выбрано, запрашиваем предоплату"""
    query = update.callback_query
    await query.answer()
    
    # Извлекаем время из callback_data: "wait_time_1430"
    time_str = query.data.split("_")[2]  # "1430"
    time_obj = datetime.strptime(time_str, "%H%M").time()
    
    visit_date = context.user_data.get('waitlist_date')
    if isinstance(visit_date, datetime):
        visit_date = visit_date.date()
    if visit_date is None:
        await query.edit_message_text(
            "❌ Не вижу выбранную дату. Пожалуйста, начните запись заново."
        )
        return ConversationHandler.END
    
    # Объединяем дату и время
    start_datetime = datetime.combine(visit_date, time_obj)
    
    # Вычисляем время окончания на основе длительности услуги
    duration_minutes = context.user_data.get('waitlist_service_duration', 60)
    end_datetime = start_datetime + timedelta(minutes=duration_minutes)
    
    return await ask_prepay(update, context, start_datetime, end_datetime, time_obj.strftime("%H:%M"))


async def waitlist_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение даты посещения"""
    try:
        if not context.user_data.get('waitlist_service_id') or not context.user_data.get('waitlist_specialist_id'):
            await update.message.reply_text(
                "❌ Сессия записи сбросилась. Пожалуйста, нажмите \"Записаться\" и начните заново."
            )
            return ConversationHandler.END

        if not update.message or not update.message.text:
            await update.message.reply_text("❌ Пожалуйста, введите дату текстом")
            return WAITLIST_DATE
        
        date_str = update.message.text.strip()
        logger.info(f"📅 Попытка парсить дату: '{date_str}'")
        
        visit_date = datetime.strptime(date_str, "%d.%m.%Y").date()
        logger.info(f"✅ Дата успешно спарсена: {visit_date}")
        
        context.user_data['waitlist_date'] = visit_date
        context.user_data['state'] = 'waitlist_time'
        
        await update.message.reply_text(
            "✅ Дата принята!\n\n"
            "Введите время посещения (формат: ЧЧ:МММ):\n"
            "Например: 14:30",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("❌ Отмена", callback_data="back_to_waitlist")
            ]])
        )
        return WAITLIST_TIME
        
    except ValueError as e:
        logger.error(f"❌ Ошибка формата даты: {e}")
        await update.message.reply_text(
            "❌ Неверный формат даты!\n"
            "Используйте формат: ДД.MM.ГГГГ\n"
            "Например: 25.02.2026"
        )
        return WAITLIST_DATE
    except Exception as e:
        logger.error(f"❌ Необработанная ошибка в waitlist_date: {e}")
        await update.message.reply_text(
            f"❌ Ошибка при обработке даты: {e}\n"
            "Пожалуйста, попробуйте ещё раз"
        )
        return WAITLIST_DATE


async def waitlist_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получение времени и запрос предоплаты"""
    try:
        time_str = update.message.text
        time_obj = datetime.strptime(time_str, "%H:%M").time()
        
        visit_date = context.user_data.get('waitlist_date')
        if isinstance(visit_date, datetime):
            visit_date = visit_date.date()
        if visit_date is None:
            await update.message.reply_text(
                "❌ Не вижу выбранную дату. Пожалуйста, начните запись заново."
            )
            return ConversationHandler.END

        # Объединяем дату и время
        start_datetime = datetime.combine(
            visit_date,
            time_obj
        )
        
        # Вычисляем время окончания на основе длительности услуги
        duration_minutes = context.user_data.get('waitlist_service_duration', 60)
        end_datetime = start_datetime + timedelta(minutes=duration_minutes)
        
        return await ask_prepay(update, context, start_datetime, end_datetime, time_str)
        
    except ValueError as e:
        logger.error(f"Ошибка в формате времени: {e}")
        await update.message.reply_text(
            "❌ Неверный формат времени!\n"
            "Используйте формат: ЧЧ:МММ\n"
            "Например: 14:30"
        )
        return WAITLIST_TIME
    except Exception as e:
        logger.error(f"Неожиданная ошибка в waitlist_time: {e}")
        await update.message.reply_text(
            f"❌ Произошла ошибка: {e}\n"
            "Пожалуйста, попробуйте снова."
        )
        return WAITLIST_TIME


async def back_to_waitlist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Возврат в главное меню (exit из ConversationHandler)"""
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    await query.edit_message_text(
        f"👋 Добро пожаловать, {user.first_name}!\n\n"
        "Выберите действие:",
        reply_markup=main_menu_keyboard(is_admin=user.id in ADMIN_IDS),
        parse_mode='Markdown'
    )
    return ConversationHandler.END


async def waitlist_my(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Просмотр своих записей (для клиента) - постраничный просмотр"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    # Инициализируем индекс если его нет
    if 'booking_view_index' not in context.user_data:
        context.user_data['booking_view_index'] = 0
    
    db = SessionLocal()
    try:
        client = db.query(Client).filter(Client.telegram_id == user_id).first()
        
        if not client:
            text = "❌ Профиль не найден"
            await query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")
                ]])
            )
            return WAITLIST_MY
        
        bookings = db.query(Booking).filter(Booking.client_id == client.id).order_by(Booking.start_datetime.desc()).all()
        
        if not bookings:
            text = "📋 У вас нет записей"
            await query.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")
                ]])
            )
            return WAITLIST_MY
        
        # Получаем текущую запись
        current_index = context.user_data['booking_view_index']
        if current_index >= len(bookings):
            current_index = 0
            context.user_data['booking_view_index'] = 0
        
        booking = bookings[current_index]
        
        specialist_name = booking.specialist.name if booking.specialist else "Unknown"
        service_name = booking.service.name if booking.service else "Unknown"
        start_time = booking.start_datetime.strftime('%d.%m.%Y %H:%M')
        end_time = booking.end_datetime.strftime('%H:%M')
        
        # Показываем всех участников
        child_info = ""
        if booking.is_for_child and booking.child_name:
            age_text = f"{booking.child_age} лет" if booking.child_age is not None else "возраст не указан"
            child_info = f"   👶 Ребенок: {booking.child_name} ({age_text})\n"
        
        # Добавляем дополнительных участников
        if booking.additional_participants:
            try:
                participants = json.loads(booking.additional_participants)
                for child in participants.get('children', []):
                    child_age_text = f"{child.get('age')} лет" if child.get('age') is not None else "возраст не указан"
                    child_info += f"   👶 {child.get('name')} ({child_age_text})\n"
                for adult in participants.get('adults', []):
                    child_info += f"   👨 {adult}\n"
            except (json.JSONDecodeError, TypeError):
                pass
        
        contact_line = f"   📞 Контакт: {booking.contact_phone}\n" if booking.contact_phone else ""
        
        if booking.prepayment_required:
            amount_text = f"{int(booking.prepayment_amount)} CLP" if booking.prepayment_amount is not None else "сумма не указана"
            prepay_status = "внесена" if booking.prepayment_paid else "ожидается"
            prepay_info = f"   💳 Предоплата: {amount_text} — {prepay_status}\n"
        else:
            prepay_info = "   💳 Предоплата: не требуется\n"
        
        status_emoji = "✅" if booking.status == PaymentStatus.PAID else "⏳" if booking.status == PaymentStatus.PENDING else "❌"
        status_text = "Оплачено" if booking.status == PaymentStatus.PAID else "Ожидание" if booking.status == PaymentStatus.PENDING else "Отменено"
        
        text = (
            f"📋 *Запись {current_index + 1} из {len(bookings)}*\n\n"
            f"👨‍💼 *{specialist_name}*\n"
            f"   📌 {service_name}\n"
            f"   🕐 {start_time} - {end_time}\n"
            f"{child_info}"
            f"{contact_line}"
            f"{prepay_info}"
            f"   {status_emoji} {status_text}\n"
        )
        
        # Кнопки управления
        keyboard = []
        
        # Кнопки только если запись еще не отменена
        if booking.status != PaymentStatus.CANCELLED:
            keyboard.append([
                InlineKeyboardButton("📅 Перенести", callback_data=f"reschedule_booking_{booking.id}"),
                InlineKeyboardButton("❌ Отменить", callback_data=f"cancel_booking_{booking.id}")
            ])
        
        # Кнопки навигации
        nav_buttons = []
        if current_index > 0:
            nav_buttons.append(InlineKeyboardButton("◀️ Предыдущая", callback_data="booking_prev_client"))
        if current_index < len(bookings) - 1:
            nav_buttons.append(InlineKeyboardButton("Следующая ▶️", callback_data="booking_next_client"))
        if nav_buttons:
            keyboard.append(nav_buttons)
        
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")])
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    finally:
        db.close()
    
    return WAITLIST_MY


async def booking_prev_client(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Переход к предыдущей записи для клиента"""
    query = update.callback_query
    await query.answer()
    
    if 'booking_view_index' in context.user_data and context.user_data['booking_view_index'] > 0:
        context.user_data['booking_view_index'] -= 1
    
    return await waitlist_my(update, context)


async def booking_next_client(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Переход к следующей записи для клиента"""
    query = update.callback_query
    await query.answer()
    
    context.user_data['booking_view_index'] = context.user_data.get('booking_view_index', 0) + 1
    
    return await waitlist_my(update, context)


async def reschedule_booking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начать процесс переноса записи"""
    query = update.callback_query
    await query.answer()
    
    try:
        booking_id = int(query.data.split("_")[2])
        context.user_data['reschedule_booking_id'] = booking_id
        
        db = SessionLocal()
        try:
            booking = db.query(Booking).filter(Booking.id == booking_id).first()
            
            if not booking:
                await query.edit_message_text("❌ Запись не найдена")
                return WAITLIST_MY
            
            prepay_warning = ""
            if booking.prepayment_required and booking.prepayment_paid:
                prepay_warning = (
                    "\n\n⚠️ *ВАЖНО:*\n"
                    "Предоплата за старую запись не возвращается. "
                    "При переносе запись будет отменена, а предоплата останется в системе."
                )
            
            await query.edit_message_text(
                f"📅 Перенос записи:\n"
                f"*{booking.specialist.name if booking.specialist else 'Unknown'}*\n"
                f"Услуга: {booking.service.name if booking.service else 'Unknown'}\n"
                f"Дата: {booking.start_datetime.strftime('%d.%m.%Y %H:%M')}"
                f"{prepay_warning}\n\n"
                f"Выберите новую дату и время:",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")
                ]]),
                parse_mode='Markdown'
            )
            
            # Переходим к выбору даты как при обычной записи
            context.user_data['waitlist_specialist_id'] = booking.specialist_id
            context.user_data['waitlist_service_id'] = booking.service_id
            context.user_data['waitlist_specialist_name'] = booking.specialist.name if booking.specialist else 'Unknown'
            context.user_data['waitlist_service_name'] = booking.service.name if booking.service else 'Unknown'
            context.user_data['waitlist_service_duration'] = booking.service.duration if booking.service else 60
            context.user_data['waitlist_service_price'] = booking.service.price if booking.service else 0
            
        finally:
            db.close()
        
        # Сразу показываем выбор даты
        return await waitlist_service_selected(update, context)
    
    except Exception as e:
        logger.error(f"Ошибка при переносе записи: {e}")
        await query.edit_message_text(f"❌ Ошибка: {e}")
        return WAITLIST_MY


async def cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена записи клиентом"""
    query = update.callback_query
    await query.answer()
    
    try:
        booking_id = int(query.data.split("_")[2])
        
        db = SessionLocal()
        try:
            booking = db.query(Booking).filter(Booking.id == booking_id).first()
            
            if not booking:
                await query.edit_message_text("❌ Запись не найдена")
                return WAITLIST_MY
            
            # Показываем предупреждение о предоплате
            prepay_warning = ""
            if booking.prepayment_required and booking.prepayment_paid:
                prepay_warning = (
                    "\n\n⚠️ *ВНИМАНИЕ:* Предоплата не возвращается!\n"
                    "Сумма предоплаты будет зачислена как кредит в систему."
                )
            
            keyboard = [
                [
                    InlineKeyboardButton("✅ Да, отменить", callback_data=f"confirm_cancel_{booking_id}"),
                    InlineKeyboardButton("❌ Нет, отменить отмену", callback_data="back_to_waitlist")
                ]
            ]
            
            await query.edit_message_text(
                f"❌ Вы уверены, что хотите отменить эту запись?\n\n"
                f"*{booking.specialist.name if booking.specialist else 'Unknown'}*\n"
                f"Услуга: {booking.service.name if booking.service else 'Unknown'}\n"
                f"Дата: {booking.start_datetime.strftime('%d.%m.%Y %H:%M')}"
                f"{prepay_warning}",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
            
        finally:
            db.close()
    
    except Exception as e:
        logger.error(f"Ошибка при отмене записи: {e}")
        await query.edit_message_text(f"❌ Ошибка: {e}")
    
    return WAITLIST_MY


async def confirm_cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Подтверждение отмены записи"""
    query = update.callback_query
    await query.answer()
    
    try:
        booking_id = int(query.data.split("_")[2])
        
        db = SessionLocal()
        try:
            booking = db.query(Booking).filter(Booking.id == booking_id).first()
            
            if not booking:
                await query.edit_message_text("❌ Запись не найдена")
                return WAITLIST_MY
            
            # Меняем статус на отменённо
            booking.status = PaymentStatus.CANCELLED
            db.commit()
            
            # Уведомляем администратора
            admin_message = (
                f"🔔 *ОТМЕНА ЗАПИСИ КЛИЕНТОМ*\n\n"
                f"👤 Клиент: {booking.client.name if booking.client else 'Unknown'}\n"
                f"👨‍💼 Специалист: {booking.specialist.name if booking.specialist else 'Unknown'}\n"
                f"📌 Услуга: {booking.service.name if booking.service else 'Unknown'}\n"
                f"🕐 Дата/время: {booking.start_datetime.strftime('%d.%m.%Y %H:%M')}\n"
            )
            
            if booking.prepayment_required and booking.prepayment_paid:
                admin_message += (
                    f"\n💳 Была внесена предоплата: {int(booking.prepayment_amount)} CLP\n"
                    f"Предоплата не возвращается, кредит в системе."
                )
            
            for admin_id in ADMIN_IDS:
                try:
                    await context.bot.send_message(
                        chat_id=admin_id,
                        text=admin_message,
                        parse_mode='Markdown'
                    )
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления администратору {admin_id}: {e}")
            
            await query.edit_message_text(
                "✅ Запись отменена\n\n"
                "⚠️ Если была оплачена предоплата, она останется в системе как кредит.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться к записям", callback_data="waitlist_my")
                ]])
            )
        
        finally:
            db.close()
    
    except Exception as e:
        logger.error(f"Ошибка при подтверждении отмены записи: {e}")
        await query.edit_message_text(f"❌ Ошибка: {e}")
    
    return WAITLIST_MY


async def waitlist_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Просмотр записей (постранично) - для администратора"""
    query = update.callback_query
    await query.answer()
    
    # Проверка: только админ может видеть все записи
    user_id = query.from_user.id
    is_admin = user_id in ADMIN_IDS
    
    # Инициализируем индекс если его нет
    if 'booking_index' not in context.user_data:
        context.user_data['booking_index'] = 0
    
    db = SessionLocal()
    try:
        bookings = db.query(Booking).all()
        
        if not bookings:
            await query.edit_message_text(
                "📋 Записей нет",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")
                ]])
            )
            return WAITLIST_ALL
        
        # Получаем текущую запись
        current_index = context.user_data['booking_index']
        if current_index >= len(bookings):
            current_index = 0
            context.user_data['booking_index'] = 0
        
        booking = bookings[current_index]
        
        client_name = booking.client.name if booking.client else "Unknown"
        specialist_name = booking.specialist.name if booking.specialist else "Unknown"
        service_name = booking.service.name if booking.service else "Unknown"
        start_time = booking.start_datetime.strftime('%d.%m.%Y %H:%M')
        end_time = booking.end_datetime.strftime('%H:%M')
        contact_line = f"📞 Контакт: {booking.contact_phone}\n" if booking.contact_phone else ""
        if booking.is_for_child and booking.child_name:
            age_text = f"{booking.child_age} лет" if booking.child_age is not None else "возраст не указан"
            client_line = (
                f"👤 Представитель: {client_name}\n"
                f"👶 Ребенок: {booking.child_name} ({age_text})\n"
            )
            if booking.additional_participants:
                try:
                    participants = json.loads(booking.additional_participants)
                    for child in participants.get('children', []):
                        child_age_text = f"{child.get('age')} лет" if child.get('age') is not None else "возраст не указан"
                        client_line += f"👶 {child.get('name')} ({child_age_text})\n"
                    for adult in participants.get('adults', []):
                        client_line += f"👨 {adult}\n"
                except (json.JSONDecodeError, TypeError):
                    pass
        else:
            client_line = f"👤 Клиент: {client_name}\n"
        if booking.prepayment_required:
            amount_text = f"{int(booking.prepayment_amount)} CLP" if booking.prepayment_amount is not None else "сумма не указана"
            prepay_status = "внесена" if booking.prepayment_paid else "ожидается"
            prepay_line = f"💳 Предоплата: {amount_text} — {prepay_status}\n"
        else:
            prepay_line = "💳 Предоплата: не требуется\n"
        
        status_emoji = "✅" if booking.status == PaymentStatus.PAID else "⏳" if booking.status == PaymentStatus.PENDING else "❌"
        status_text = booking.status.value
        
        text = (
            f"🔐 *АДМИНИСТРАТИВНАЯ ПАНЕЛЬ*\n\n"
            f"📋 Запись {current_index + 1} из {len(bookings)}\n\n"
            f"{client_line}"
            f"{contact_line}"
            f"{prepay_line}"
            f"👨‍💼 Специалист: {specialist_name}\n"
            f"📌 Услуга: {service_name}\n"
            f"🕐 {start_time} - {end_time}\n"
            f"{status_emoji} Статус: {status_text}"
        )
        
        keyboard = []
        if is_admin:
            if booking.prepayment_required and not booking.prepayment_paid:
                keyboard.append([
                    InlineKeyboardButton("💳 Предоплата получена", callback_data=f"prepay_mark_{booking.id}")
                ])

            # Три кнопки для изменения статуса
            keyboard.append([
                InlineKeyboardButton("⏳ Ожидание", callback_data=f"booking_set_pending_{booking.id}"),
                InlineKeyboardButton("✅ Оплачено", callback_data=f"booking_set_paid_{booking.id}"),
                InlineKeyboardButton("❌ Отменено", callback_data=f"booking_set_cancelled_{booking.id}"),
            ])
            
            # Кнопки навигации
            nav_buttons = []
            if current_index > 0:
                nav_buttons.append(InlineKeyboardButton("◀️ Предыдущая", callback_data="booking_prev"))
            if current_index < len(bookings) - 1:
                nav_buttons.append(InlineKeyboardButton("Следующая ▶️", callback_data="booking_next"))
            
            if nav_buttons:
                keyboard.append(nav_buttons)
        
        keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="back_to_waitlist")])
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
    finally:
        db.close()
    
    return WAITLIST_ALL


async def booking_status_change(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Изменение статуса бронирования - старая функция (оставляем для совместимости)"""
    query = update.callback_query
    await query.answer()
    
    booking_id = int(query.data.split("_")[2])
    
    db = SessionLocal()
    try:
        booking = db.query(Booking).filter(Booking.id == booking_id).first()
        
        if not booking:
            await query.edit_message_text("❌ Запись не найдена")
            return WAITLIST_ALL
        
        # Циклим статусы: PENDING → PAID → CANCELLED → PENDING
        current_status = booking.status
        old_status = current_status
        
        if current_status == PaymentStatus.PENDING:
            booking.status = PaymentStatus.PAID
            new_status_text = "✅ ОПЛАЧЕНО"
        elif current_status == PaymentStatus.PAID:
            booking.status = PaymentStatus.CANCELLED
            new_status_text = "❌ ОТМЕНЕНО"
        else:  # CANCELLED
            booking.status = PaymentStatus.PENDING
            new_status_text = "⏳ ОЖИДАНИЕ"
        
        # Логика создания/удаления дохода
        if old_status == PaymentStatus.PENDING and booking.status == PaymentStatus.PAID:
            # Создаем доход при переводе на "оплачено"
            amount = booking.service.price if booking.service else 0
            category = get_or_create_income_category(db, "Записи клиентов")
            income = Income(
                client_id=booking.client_id,
                booking_id=booking.id,
                category_id=category.id,
                amount=amount
            )
            db.add(income)
            
            # Синхронизируем с Google Sheets если включено
            if GOOGLE_SHEETS_ENABLED and GOOGLE_SHEETS_ID:
                try:
                    client_name = booking.client.name if booking.client else "Unknown"
                    service_info = f"{booking.service.name}" if booking.service else "Service"
                    if booking.specialist:
                        service_info += f" - {booking.specialist.name}"
                    add_income_to_sheets(
                        GOOGLE_SHEETS_ID,
                        client_name,
                        service_info,
                        amount,
                        datetime.now().strftime('%Y-%m-%d')
                    )
                except Exception as sheet_error:
                    logger.error(f"Ошибка при синхронизации с Google Sheets: {sheet_error}")
            
            income_action = "✅ и доход добавлен в систему"
        elif old_status == PaymentStatus.PAID and booking.status != PaymentStatus.PAID:
            # Удаляем доход при отмене оплаты
            income = db.query(Income).filter(Income.booking_id == booking.id).first()
            if income:
                db.delete(income)
                income_action = "и доход удален из системы"
            else:
                income_action = ""
        else:
            income_action = ""
        
        db.commit()
        
        client_name = booking.client.name if booking.client else "Unknown"
        
        await query.edit_message_text(
            f"✅ Статус обновлен!\n\n"
            f"Клиент: {client_name}\n"
            f"Новый статус: {new_status_text}\n"
            f"{income_action}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Вернуться к записям", callback_data="waitlist_all")
            ]])
        )
    finally:
        db.close()
    
    return WAITLIST_ALL


async def booking_next(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Следующая запись"""
    query = update.callback_query
    await query.answer()
    
    context.user_data['booking_index'] = context.user_data.get('booking_index', 0) + 1
    return await waitlist_all(update, context)


async def booking_prev(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Предыдущая запись"""
    query = update.callback_query
    await query.answer()
    
    current_index = context.user_data.get('booking_index', 0)
    if current_index > 0:
        context.user_data['booking_index'] = current_index - 1
    return await waitlist_all(update, context)


async def mark_prepayment_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отметить предоплату как полученную"""
    query = update.callback_query
    await query.answer()

    booking_id = int(query.data.split("_")[2])
    db = SessionLocal()
    try:
        booking = db.query(Booking).filter(Booking.id == booking_id).first()
        if not booking:
            await query.edit_message_text("❌ Запись не найдена")
            return WAITLIST_ALL

        if not booking.prepayment_required:
            await query.edit_message_text(
                "ℹ️ Для этой записи предоплата не требуется.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться к записям", callback_data="waitlist_all")
                ]])
            )
            return WAITLIST_ALL

        booking.prepayment_paid = True
        db.commit()
    finally:
        db.close()

    return await waitlist_all(update, context)


async def set_booking_status(booking_id: int, new_status: PaymentStatus, query, context) -> bool:
    """Вспомогательная функция для установки статуса бронирования"""
    db = SessionLocal()
    try:
        booking = db.query(Booking).filter(Booking.id == booking_id).first()
        
        if not booking:
            await query.edit_message_text("❌ Запись не найдена")
            return False
        
        if new_status == PaymentStatus.PAID and booking.prepayment_required and not booking.prepayment_paid:
            await query.edit_message_text(
                "❌ Нельзя подтвердить запись без предоплаты.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Вернуться к записям", callback_data="waitlist_all")
                ]])
            )
            return False

        old_status = booking.status
        booking.status = new_status
        if booking.prepayment_required:
            booking.prepayment_paid = new_status == PaymentStatus.PAID
        
        # Логика создания/удаления дохода
        if old_status == PaymentStatus.PENDING and booking.status == PaymentStatus.PAID:
            # Создаем доход при переводе на "оплачено"
            amount = booking.service.price if booking.service else 0
            income = Income(
                client_id=booking.client_id,
                booking_id=booking.id,
                amount=amount
            )
            db.add(income)
            
            # Синхронизируем с Google Sheets если включено
            if GOOGLE_SHEETS_ENABLED and GOOGLE_SHEETS_ID:
                try:
                    client_name = booking.client.name if booking.client else "Unknown"
                    service_info = f"{booking.service.name}" if booking.service else "Service"
                    if booking.specialist:
                        service_info += f" - {booking.specialist.name}"
                    add_income_to_sheets(
                        GOOGLE_SHEETS_ID,
                        client_name,
                        service_info,
                        amount,
                        datetime.now().strftime('%Y-%m-%d')
                    )
                except Exception as sheet_error:
                    logger.error(f"Ошибка при синхронизации с Google Sheets: {sheet_error}")
            
            income_action = "✅ и доход добавлен в систему"
        elif old_status == PaymentStatus.PAID and booking.status != PaymentStatus.PAID:
            # Удаляем доход при отмене оплаты
            income = db.query(Income).filter(Income.booking_id == booking.id).first()
            if income:
                db.delete(income)
                income_action = "и доход удален из системы"
            else:
                income_action = ""
        else:
            income_action = ""
        
        db.commit()
        
        client_name = booking.client.name if booking.client else "Unknown"
        
        status_emoji = "⏳" if new_status == PaymentStatus.PENDING else "✅" if new_status == PaymentStatus.PAID else "❌"
        status_text = new_status.value
        
        # Отправляем уведомление клиенту
        if booking.client and booking.client.telegram_id:
            try:
                status_message = (
                    f"⏳ Ожидание подтверждения" if new_status == PaymentStatus.PENDING else
                    f"✅ Ваша запись подтверждена!" if new_status == PaymentStatus.PAID else
                    f"❌ Ваша запись отменена"
                )
                client_message = (
                    f"{status_message}\n\n"
                    f"📌 Услуга: {booking.service.name if booking.service else 'Неизвестно'}\n"
                    f"👨‍💼 Специалист: {booking.specialist.name if booking.specialist else 'Unknown'}\n"
                    f"🕐 {booking.start_datetime.strftime('%d.%m.%Y %H:%M')} - {booking.end_datetime.strftime('%H:%M')}"
                )
                await context.bot.send_message(
                    chat_id=booking.client.telegram_id,
                    text=client_message
                )
            except Exception as e:
                logger.error(f"Ошибка при отправке уведомления клиенту: {e}")
        
        await query.edit_message_text(
            f"✅ Статус обновлен!\n\n"
            f"Клиент: {client_name}\n"
            f"Новый статус: {status_emoji} {status_text}\n"
            f"{income_action}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔄 Вернуться к записям", callback_data="waitlist_all")
            ]])
        )
        return True
    finally:
        db.close()


async def booking_set_pending(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Установить статус 'Ожидание'"""
    query = update.callback_query
    await query.answer()
    
    booking_id = int(query.data.split("_")[3])
    await set_booking_status(booking_id, PaymentStatus.PENDING, query, context)
    return WAITLIST_ALL


async def booking_set_paid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Установить статус 'Оплачено'"""
    query = update.callback_query
    await query.answer()
    
    booking_id = int(query.data.split("_")[3])
    await set_booking_status(booking_id, PaymentStatus.PAID, query, context)
    return WAITLIST_ALL


async def booking_set_cancelled(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Установить статус 'Отменено'"""
    query = update.callback_query
    await query.answer()
    
    booking_id = int(query.data.split("_")[3])
    await set_booking_status(booking_id, PaymentStatus.CANCELLED, query, context)
    return WAITLIST_ALL


async def no_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Пустая функция для кнопок без действия"""
    query = update.callback_query
    await query.answer("ℹ️", show_alert=False)
    return WAITLIST_ALL


async def handle_message_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Диспетчер для текстовых сообщений"""
    state = context.user_data.get('state')
    
    if state == 'waitlist_name':
        return await waitlist_name_received(update, context)
    elif state == 'waitlist_child_name':
        return await waitlist_child_name_received(update, context)
    elif state == 'waitlist_child_age':
        return await waitlist_child_age_received(update, context)
    elif state == 'waitlist_contact':
        return await waitlist_contact_received(update, context)
    elif state == 'waitlist_date':
        return await waitlist_date(update, context)
    elif state == 'waitlist_time':
        return await waitlist_time(update, context)
    elif state == 'expense_amount':
        return await expense_amount(update, context)
    elif state == 'expense_quantity':
        return await expense_quantity(update, context)
    elif state == 'expense_description':
        return await expense_description(update, context)
    elif state == 'expense_cat_name':
        return await expense_cat_name_received(update, context)
    elif state == 'income_amount':
        return await income_amount_received(update, context)
    elif state == 'income_cat_name':
        return await income_cat_name_received(update, context)
    
    return MAIN_MENU


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработчик ошибок"""
    logger.error(f"Update {update} caused error {context.error}")


# ============= НАПОМИНАНИЯ =============

def get_setting(key: str, default: str = "true") -> str:
    """Получить настройку из БД"""
    db = SessionLocal()
    try:
        setting = db.query(Settings).filter(Settings.key == key).first()
        return setting.value if setting else default
    finally:
        db.close()


def set_setting(key: str, value: str, description: str = "") -> None:
    """Установить настройку в БД"""
    db = SessionLocal()
    try:
        setting = db.query(Settings).filter(Settings.key == key).first()
        if setting:
            setting.value = value
            if description:
                setting.description = description
        else:
            setting = Settings(key=key, value=value, description=description)
            db.add(setting)
        db.commit()
    finally:
        db.close()


async def send_reminders(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Job для отправки напоминаний о записях на завтра"""
    # Проверяем включены ли напоминания
    if get_setting('reminders_enabled', 'true') != 'true':
        return
    
    db = SessionLocal()
    try:
        # Получаем записи на завтра (с 00:00 до 23:59)
        tomorrow = datetime.now() + timedelta(days=1)
        tomorrow_start = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow_end = tomorrow.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        bookings = db.query(Booking).filter(
            Booking.start_datetime >= tomorrow_start,
            Booking.start_datetime <= tomorrow_end,
            Booking.status != PaymentStatus.CANCELLED,
            Booking.reminder_sent == False
        ).all()
        
        for booking in bookings:
            if not booking.client or not booking.client.telegram_id:
                continue
            
            try:
                specialist_name = booking.specialist.name if booking.specialist else "Unknown"
                service_name = booking.service.name if booking.service else "Unknown"
                time_str = booking.start_datetime.strftime('%H:%M')
                date_str = booking.start_datetime.strftime('%d.%m.%Y')
                
                # Информация об участниках
                participants_info = ""
                if booking.is_for_child and booking.child_name:
                    age_text = f"{booking.child_age} лет" if booking.child_age is not None else ""
                    participants_info = f"👶 Ребенок: {booking.child_name} ({age_text})\n"
                
                if booking.additional_participants:
                    try:
                        participants = json.loads(booking.additional_participants)
                        for child in participants.get('children', []):
                            child_age_text = f"{child.get('age')} лет" if child.get('age') is not None else ""
                            participants_info += f"👶 {child.get('name')} ({child_age_text})\n"
                        for adult in participants.get('adults', []):
                            participants_info += f"👨 {adult}\n"
                    except (json.JSONDecodeError, TypeError):
                        pass
                
                prepay_info = ""
                if booking.prepayment_required and not booking.prepayment_paid:
                    amount_text = f"{int(booking.prepayment_amount)} CLP" if booking.prepayment_amount else "сумма уточняется"
                    prepay_info = f"\n\n💳 Напоминание: требуется предоплата {amount_text}"
                
                keyboard = [
                    [
                        InlineKeyboardButton("✅ Подтверждаю", callback_data=f"remind_confirm_{booking.id}"),
                        InlineKeyboardButton("❌ Отменить запись", callback_data=f"remind_cancel_{booking.id}")
                    ]
                ]
                
                message = (
                    f"🔔 *Напоминание о записи завтра!*\n\n"
                    f"📅 Дата: {date_str}\n"
                    f"🕐 Время: {time_str}\n"
                    f"👨‍💼 Специалист: {specialist_name}\n"
                    f"📌 Услуга: {service_name}\n"
                    f"{participants_info}"
                    f"{prepay_info}\n\n"
                    f"Пожалуйста, подтвердите вашу запись или отмените, если не сможете прийти."
                )
                
                await context.bot.send_message(
                    chat_id=booking.client.telegram_id,
                    text=message,
                    reply_markup=InlineKeyboardMarkup(keyboard),
                    parse_mode='Markdown'
                )
                
                # Отмечаем что напоминание отправлено
                booking.reminder_sent = True
                db.commit()
                
            except Exception as e:
                logger.error(f"Ошибка при отправке напоминания для записи {booking.id}: {e}")
    
    finally:
        db.close()


async def reminder_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Подтверждение записи клиентом"""
    query = update.callback_query
    await query.answer()
    
    try:
        booking_id = int(query.data.split("_")[2])
        
        db = SessionLocal()
        try:
            booking = db.query(Booking).filter(Booking.id == booking_id).first()
            
            if not booking:
                await query.edit_message_text("❌ Запись не найдена")
                return ConversationHandler.END
            
            time_str = booking.start_datetime.strftime('%d.%m.%Y %H:%M')
            specialist_name = booking.specialist.name if booking.specialist else "Unknown"
            
            await query.edit_message_text(
                f"✅ Отлично! Ждем вас {time_str}\n\n"
                f"Специалист: {specialist_name}\n"
                f"Услуга: {booking.service.name if booking.service else 'Unknown'}"
            )
            
            # Уведомляем админа
            admin_message = (
                f"✅ *Клиент подтвердил запись*\n\n"
                f"👤 Клиент: {booking.client.name if booking.client else 'Unknown'}\n"
                f"👨‍💼 Специалист: {specialist_name}\n"
                f"🕐 Дата/время: {time_str}"
            )
            
            for admin_id in ADMIN_IDS:
                try:
                    await context.bot.send_message(
                        chat_id=admin_id,
                        text=admin_message,
                        parse_mode='Markdown'
                    )
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления администратору {admin_id}: {e}")
        
        finally:
            db.close()
    
    except Exception as e:
        logger.error(f"Ошибка при подтверждении записи: {e}")
        await query.edit_message_text(f"❌ Ошибка: {e}")
    
    return ConversationHandler.END


async def reminder_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отмена записи через напоминание"""
    query = update.callback_query
    await query.answer()
    
    try:
        booking_id = int(query.data.split("_")[2])
        
        db = SessionLocal()
        try:
            booking = db.query(Booking).filter(Booking.id == booking_id).first()
            
            if not booking:
                await query.edit_message_text("❌ Запись не найдена")
                return ConversationHandler.END
            
            time_str = booking.start_datetime.strftime('%d.%m.%Y %H:%M')
            specialist_name = booking.specialist.name if booking.specialist else "Unknown"
            
            # Меняем статус
            booking.status = PaymentStatus.CANCELLED
            db.commit()
            
            prepay_note = ""
            if booking.prepayment_required and booking.prepayment_paid:
                prepay_note = "\n\n⚠️ Предоплата не возвращается и остается как кредит в системе."
            
            await query.edit_message_text(
                f"❌ Запись отменена\n\n"
                f"Дата/время: {time_str}\n"
                f"Специалист: {specialist_name}"
                f"{prepay_note}"
            )
            
            # Уведомляем админа
            admin_message = (
                f"❌ *Клиент отменил запись через напоминание*\n\n"
                f"👤 Клиент: {booking.client.name if booking.client else 'Unknown'}\n"
                f"👨‍💼 Специалист: {specialist_name}\n"
                f"🕐 Дата/время: {time_str}\n"
            )
            
            if booking.prepayment_required and booking.prepayment_paid:
                admin_message += f"\n💳 Была внесена предоплата: {int(booking.prepayment_amount)} CLP"
            
            for admin_id in ADMIN_IDS:
                try:
                    await context.bot.send_message(
                        chat_id=admin_id,
                        text=admin_message,
                        parse_mode='Markdown'
                    )
                except Exception as e:
                    logger.error(f"Ошибка при отправке уведомления администратору {admin_id}: {e}")
        
        finally:
            db.close()
    
    except Exception as e:
        logger.error(f"Ошибка при отмене записи: {e}")
        await query.edit_message_text(f"❌ Ошибка: {e}")
    
    return ConversationHandler.END


async def toggle_reminders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Переключить настройку напоминаний"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    if user_id not in ADMIN_IDS:
        await query.answer("❌ Эта функция доступна только администраторам")
        return ConversationHandler.END
    
    current_value = get_setting('reminders_enabled', 'true')
    new_value = 'false' if current_value == 'true' else 'true'
    set_setting('reminders_enabled', new_value, 'Включены напоминания о записях за 1 день')
    
    status = "✅ включены" if new_value == 'true' else "❌ выключены"
    
    await query.edit_message_text(
        f"🔔 Напоминания о записях теперь {status}\n\n"
        f"Клиенты {'будут' if new_value == 'true' else 'не будут'} получать напоминания о записях за день до визита.",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")
        ]])
    )
    
    return ConversationHandler.END


async def settings_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Меню настроек для админа"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    if user_id not in ADMIN_IDS:
        await query.answer("❌ Эта функция доступна только администраторам")
        return ConversationHandler.END
    
    reminders_enabled = get_setting('reminders_enabled', 'true') == 'true'
    reminder_status = "✅ Включены" if reminders_enabled else "❌ Выключены"
    
    keyboard = [
        [InlineKeyboardButton(
            f"🔔 Напоминания: {reminder_status}",
            callback_data="toggle_reminders"
        )],
        [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
    ]
    
    await query.edit_message_text(
        "⚙️ *Настройки*\n\n"
        f"🔔 Напоминания о записях: {reminder_status}\n"
        "Клиенты получают напоминание за 1 день до визита утром (9:00).\n\n"
        "Нажмите на кнопку, чтобы изменить настройку.",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )
    
    return ConversationHandler.END


# ============= ОБРАБОТЧИКИ ПЛАТЕЖЕЙ =============

async def pre_checkout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка pre-checkout запроса перед оплатой"""
    query = update.pre_checkout_query
    
    # Проверяем, что бронирование еще существует и ожидает оплаты
    try:
        payload = query.invoice_payload
        if not payload.startswith('booking_'):
            await query.answer(ok=False, error_message="Неверный запрос оплаты")
            return
        
        booking_id = int(payload.replace('booking_', ''))
        
        db = SessionLocal()
        try:
            booking = db.query(Booking).filter(Booking.id == booking_id).first()
            
            if not booking:
                await query.answer(ok=False, error_message="Бронирование не найдено")
                return
            
            if not booking.payment_pending:
                await query.answer(ok=False, error_message="Это бронирование уже не ожидает оплаты")
                return
            
            if booking.payment_expires_at and datetime.now() > booking.payment_expires_at:
                await query.answer(ok=False, error_message="Время для оплаты истекло")
                return
            
            # Все проверки пройдены
            await query.answer(ok=True)
            
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Ошибка в pre_checkout_callback: {e}")
        await query.answer(ok=False, error_message="Произошла ошибка при проверке платежа")


async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обработка успешного платежа"""
    payment = update.message.successful_payment
    payload = payment.invoice_payload
    
    if not payload.startswith('booking_'):
        await update.message.reply_text("❌ Ошибка: неверный платеж")
        return
    
    booking_id = int(payload.replace('booking_', ''))
    
    db = SessionLocal()
    try:
        booking = db.query(Booking).filter(Booking.id == booking_id).first()
        
        if not booking:
            await update.message.reply_text("❌ Ошибка: бронирование не найдено")
            return
        
        # Обновляем статус оплаты
        booking.prepayment_paid = True
        booking.payment_pending = False
        booking.telegram_payment_charge_id = payment.telegram_payment_charge_id
        booking.payment_expires_at = None
        db.commit()
        
        # Получаем информацию о бронировании
        client = db.query(Client).filter(Client.id == booking.client_id).first()
        service = db.query(Service).filter(Service.id == booking.service_id).first()
        specialist = db.query(Specialist).filter(Specialist.id == booking.specialist_id).first()
        
        client_name = client.name if client else "Неизвестный клиент"
        service_name = service.name if service else "Неизвестная услуга"
        specialist_name = specialist.name if specialist else "Unknown"
        
        time_str = f"{booking.start_datetime.strftime('%H:%M')} - {booking.end_datetime.strftime('%H:%M')}"
        
        # Формируем информацию об участниках
        if booking.is_for_child and booking.child_name:
            age_text = f"{booking.child_age} лет" if booking.child_age is not None else "возраст не указан"
            client_line = f"👤 Представитель: {client_name}\n"
            child_line = f"👶 Ребенок: {booking.child_name} ({age_text})\n"
        else:
            client_line = f"👤 Клиент: {client_name}\n"
            child_line = ""
        
        participants_line = ""
        if booking.additional_participants:
            try:
                participants = json.loads(booking.additional_participants)
                for child in participants.get('children', []):
                    child_age_text = f"{child.get('age')} лет" if child.get('age') is not None else "возраст не указан"
                    participants_line += f"👶 {child.get('name')} ({child_age_text})\n"
                for adult in participants.get('adults', []):
                    participants_line += f"👨 {adult}\n"
            except:
                pass
        
        contact_line = f"📞 Контакт: {booking.contact_phone}\n" if booking.contact_phone else ""
        
        # Уведомляем клиента
        await update.message.reply_text(
            f"✅ *Оплата успешно получена!*\n\n"
            f"📋 Детали записи:\n"
            f"Услуга: {service_name}\n"
            f"Дата: {booking.start_datetime.strftime('%d.%m.%Y')}\n"
            f"Время: {time_str}\n"
            f"💳 Предоплата: {booking.prepayment_amount} {PAYMENT_CURRENCY} — оплачена ✅\n\n"
            f"⏳ Статус: Ожидание подтверждения администратора\n"
            f"Администратор уведомлен о вашей записи!",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ Вернуться в меню", callback_data="back_to_main")
            ]])
        )
        
        # Уведомляем администратора
        admin_message = (
            f"💰 *ПОЛУЧЕНА ОПЛАТА*\n\n"
            f"{client_line}"
            f"{child_line}"
            f"{participants_line}"
            f"{contact_line}"
            f"💳 Предоплата: {booking.prepayment_amount} {PAYMENT_CURRENCY} — ОПЛАЧЕНА ✅\n"
            f"📌 Услуга: {service_name}\n"
            f"👨‍💼 Специалист: {specialist_name}\n"
            f"🕐 {booking.start_datetime.strftime('%d.%m.%Y %H:%M')} - {booking.end_datetime.strftime('%H:%M')}\n"
            f"⏳ Статус: Ожидает подтверждения\n\n"
            f"💡 Откройте админ-панель чтобы подтвердить запись"
        )
        
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=admin_message,
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Ошибка при отправке уведомления администратору {admin_id}: {e}")
        
    except Exception as e:
        logger.error(f"Ошибка при обработке успешного платежа: {e}")
        await update.message.reply_text(
            f"⚠️ Платеж получен, но произошла ошибка при обработке.\n"
            f"Пожалуйста, свяжитесь с администратором."
        )
    finally:
        db.close()


async def check_payment_timeouts(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Проверка и отмена бронирований с истекшим временем оплаты"""
    db = SessionLocal()
    try:
        now = datetime.now()
        
        # Находим все бронирования с истекшим временем оплаты
        expired_bookings = db.query(Booking).filter(
            Booking.payment_pending == True,
            Booking.payment_expires_at < now
        ).all()
        
        for booking in expired_bookings:
            try:
                # Получаем информацию о клиенте
                client = db.query(Client).filter(Client.id == booking.client_id).first()
                service = db.query(Service).filter(Service.id == booking.service_id).first()
                
                service_name = service.name if service else "Неизвестная услуга"
                time_str = f"{booking.start_datetime.strftime('%d.%m.%Y %H:%M')}"
                
                # Удаляем бронирование
                db.delete(booking)
                db.commit()
                
                # Уведомляем клиента
                if client and client.telegram_id:
                    try:
                        await context.bot.send_message(
                            chat_id=client.telegram_id,
                            text=(
                                f"⏰ *Время оплаты истекло*\n\n"
                                f"К сожалению, оплата за бронирование не была получена в течение {PAYMENT_TIMEOUT_MINUTES} минут.\n\n"
                                f"📋 Отмененное бронирование:\n"
                                f"Услуга: {service_name}\n"
                                f"Дата и время: {time_str}\n\n"
                                f"💡 Вы можете создать новую запись через меню."
                            ),
                            parse_mode='Markdown'
                        )
                    except Exception as e:
                        logger.error(f"Ошибка при отправке уведомления клиенту {client.telegram_id}: {e}")
                
                # Уведомляем администратора
                admin_message = (
                    f"⏰ *АВТОМАТИЧЕСКАЯ ОТМЕНА БРОНИ*\n\n"
                    f"Бронирование отменено из-за неоплаты в течение {PAYMENT_TIMEOUT_MINUTES} минут\n\n"
                    f"👤 Клиент: {client.name if client else 'Неизвестный'}\n"
                    f"📌 Услуга: {service_name}\n"
                    f"🕐 {time_str}\n"
                )
                
                for admin_id in ADMIN_IDS:
                    try:
                        await context.bot.send_message(
                            chat_id=admin_id,
                            text=admin_message,
                            parse_mode='Markdown'
                        )
                    except Exception as e:
                        logger.error(f"Ошибка при отправке уведомления администратору {admin_id}: {e}")
                        
            except Exception as e:
                logger.error(f"Ошибка при обработке истекшего бронирования {booking.id}: {e}")
                db.rollback()
                
    except Exception as e:
        logger.error(f"Ошибка в check_payment_timeouts: {e}")
    finally:
        db.close()


# ============= ОСНОВНОЕ ПРИЛОЖЕНИЕ =============

def main() -> None:
    """Запуск бота"""
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    
    # ConversationHandler для процесса записи
    waitlist_conversation_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(waitlist_book, pattern="^waitlist_book$")],
        states={
            WAITLIST_WHO: [
                CallbackQueryHandler(waitlist_who_selected, pattern="^wait_who_(self|child)$"),
                CallbackQueryHandler(back_to_waitlist, pattern="^back_to_main$")
            ],
            WAITLIST_CHILD_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, waitlist_child_name_received)],
            WAITLIST_CHILD_AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, waitlist_child_age_received)],
            CLIENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, waitlist_name_received)],
            WAITLIST_CONTACT: [
                MessageHandler(filters.CONTACT | (filters.TEXT & ~filters.COMMAND), waitlist_contact_received)
            ],
            WAITLIST_PARTICIPANTS: [
                CallbackQueryHandler(handle_add_participants, pattern="^add_participants_(yes|no)$"),
                CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$")
            ],
            WAITLIST_PARTICIPANT_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, participant_name_received)
            ],
            WAITLIST_PARTICIPANT_AGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, participant_age_received)
            ],
            WAITLIST_SPECIALIST: [
                CallbackQueryHandler(waitlist_specialist_selected, pattern="^wait_specialist_\\d+$"),
                CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$")
            ],
            WAITLIST_SERVICE: [
                CallbackQueryHandler(waitlist_service_selected, pattern="^wait_service_\\d+$"),
                CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$")
            ],
            WAITLIST_DATE: [
                CallbackQueryHandler(waitlist_date_selected, pattern="^wait_date_\\d+$"),
                CallbackQueryHandler(waitlist_service_selected, pattern="^wait_service_\\d+$"),  # Назад к выбору услуги
                CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$")
            ],
            WAITLIST_TIME: [
                CallbackQueryHandler(waitlist_time_selected, pattern="^wait_time_\\d+$"),
                CallbackQueryHandler(waitlist_service_selected, pattern="^wait_service_\\d+$"),  # Назад к датам
            ],
            WAITLIST_PREPAY: [
                CallbackQueryHandler(waitlist_prepay_selected, pattern="^prepay_(yes|no)$"),
                CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$")
            ]
        },
        fallbacks=[
            CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$"),
            CommandHandler("start", start)
        ],
        allow_reentry=True
    )
    app.add_handler(waitlist_conversation_handler)
    app.add_handler(CallbackQueryHandler(lambda u, c: waitlist_my(u, c), pattern="^waitlist_my$"))
    app.add_handler(CallbackQueryHandler(mark_prepayment_received, pattern="^prepay_mark_\\d+$"))
    
    # Обработчики управления записями клиента
    app.add_handler(CallbackQueryHandler(booking_prev_client, pattern="^booking_prev_client$"))
    app.add_handler(CallbackQueryHandler(booking_next_client, pattern="^booking_next_client$"))
    app.add_handler(CallbackQueryHandler(reschedule_booking, pattern="^reschedule_booking_\\d+$"))
    app.add_handler(CallbackQueryHandler(cancel_booking, pattern="^cancel_booking_\\d+$"))
    app.add_handler(CallbackQueryHandler(confirm_cancel_booking, pattern="^confirm_cancel_\\d+$"))
    app.add_handler(CallbackQueryHandler(handle_participant_done, pattern="^participant_done$"))
    app.add_handler(CallbackQueryHandler(handle_participant_continue, pattern="^participant_continue$"))
    
    # ConversationHandler для управления расписанием сотрудников
    staff_conversation_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(staff_schedule, pattern="^staff_schedule$"),
            CallbackQueryHandler(staff_view_schedule, pattern="^staff_view_schedule$"),
            CallbackQueryHandler(staff_add, pattern="^staff_add$"),
            CallbackQueryHandler(staff_delete, pattern="^staff_delete$")
        ],
        states={
            STAFF_MENU: [
                CallbackQueryHandler(staff_schedule, pattern="^staff_schedule$"),
                CallbackQueryHandler(staff_view_schedule, pattern="^staff_view_schedule$"),
                CallbackQueryHandler(staff_add, pattern="^staff_add$"),
                CallbackQueryHandler(staff_delete, pattern="^staff_delete$"),
                CallbackQueryHandler(staff_specialist_selected, pattern="^staff_spec_\\d+$"),
                CallbackQueryHandler(menu_button, pattern="^back_to_main$"),
                CallbackQueryHandler(menu_button, pattern="^menu_staff$")
            ],
            STAFF_SELECT_SPECIALIST: [
                CallbackQueryHandler(staff_specialist_selected, pattern="^staff_spec_\\d+$"),
                CallbackQueryHandler(menu_button, pattern="^menu_staff$")
            ],
            STAFF_SELECT_DAY: [
                CallbackQueryHandler(staff_day_selected, pattern="^staff_day_\\d+$"),
                CallbackQueryHandler(staff_day_selected, pattern="^staff_auto_weekdays$"),
                CallbackQueryHandler(staff_schedule, pattern="^staff_schedule$")
            ],
            STAFF_SET_TIME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, staff_time_received),
                CallbackQueryHandler(staff_specialist_selected, pattern="^staff_spec_\\d+$")
            ],
            STAFF_ADD_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, staff_add_name_received),
                CallbackQueryHandler(menu_button, pattern="^menu_staff$")
            ],
            STAFF_ADD_POSITION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, staff_add_position_received),
                CallbackQueryHandler(menu_button, pattern="^menu_staff$")
            ],
            STAFF_DELETE_SELECT: [
                CallbackQueryHandler(staff_delete_confirm, pattern="^staff_del_\\d+$"),
                CallbackQueryHandler(staff_delete_execute, pattern="^staff_del_confirm_\\d+$"),
                CallbackQueryHandler(staff_delete, pattern="^staff_delete$"),
                CallbackQueryHandler(menu_button, pattern="^menu_staff$")
            ]
        },
        fallbacks=[
            CallbackQueryHandler(menu_button, pattern="^back_to_main$"),
            CallbackQueryHandler(menu_button, pattern="^menu_staff$"),
            CommandHandler("start", start)
        ],
        allow_reentry=True
    )
    app.add_handler(staff_conversation_handler)
    
    # Обработчики главного меню (ЛОВЯТ menu_ и back_to_main)
    app.add_handler(CallbackQueryHandler(menu_button, pattern="^menu_"))
    app.add_handler(CallbackQueryHandler(menu_button, pattern="^back_to_main$"))
    app.add_handler(CallbackQueryHandler(waitlist_my, pattern="^waitlist_my$"))
    app.add_handler(CallbackQueryHandler(waitlist_all, pattern="^waitlist_all$"))
    app.add_handler(CallbackQueryHandler(booking_next, pattern="^booking_next$"))
    app.add_handler(CallbackQueryHandler(booking_prev, pattern="^booking_prev$"))
    app.add_handler(CallbackQueryHandler(no_action, pattern="^_no_action$"))
    app.add_handler(CallbackQueryHandler(booking_status_change, pattern="^booking_status_\\d+$"))
    app.add_handler(CallbackQueryHandler(booking_set_pending, pattern="^booking_set_pending_\\d+$"))
    app.add_handler(CallbackQueryHandler(booking_set_paid, pattern="^booking_set_paid_\\d+$"))
    app.add_handler(CallbackQueryHandler(booking_set_cancelled, pattern="^booking_set_cancelled_\\d+$"))
    app.add_handler(CallbackQueryHandler(back_to_waitlist, pattern="^back_to_waitlist$"))
    
    # Обработчики расходов
    app.add_handler(CallbackQueryHandler(expense_new, pattern="^expense_new$"))
    app.add_handler(CallbackQueryHandler(expense_history, pattern="^expense_history$"))
    app.add_handler(CallbackQueryHandler(expense_prev_month, pattern="^expense_prev_month$"))
    app.add_handler(CallbackQueryHandler(expense_next_month, pattern="^expense_next_month$"))
    app.add_handler(CallbackQueryHandler(expense_current_month, pattern="^expense_current_month$"))
    app.add_handler(CallbackQueryHandler(expense_category_selected, pattern="^exp_cat_\\d+$"))
    app.add_handler(CallbackQueryHandler(expense_categories, pattern="^expense_categories$"))
    app.add_handler(CallbackQueryHandler(expense_category_add, pattern="^(cat_add_new|exp_cat_new)$"))
    app.add_handler(CallbackQueryHandler(expense_category_select, pattern="^cat_select_\\d+$"))
    app.add_handler(CallbackQueryHandler(expense_category_delete, pattern="^cat_delete_\\d+$"))
    app.add_handler(CallbackQueryHandler(back_to_expenses, pattern="^back_to_expenses$"))
    
    # Обработчики доходов
    app.add_handler(CallbackQueryHandler(income_new, pattern="^income_new$"))
    app.add_handler(CallbackQueryHandler(income_add, pattern="^income_add$"))
    app.add_handler(CallbackQueryHandler(income_history, pattern="^income_history$"))
    app.add_handler(CallbackQueryHandler(income_prev_month, pattern="^income_prev_month$"))
    app.add_handler(CallbackQueryHandler(income_next_month, pattern="^income_next_month$"))
    app.add_handler(CallbackQueryHandler(income_current_month, pattern="^income_current_month$"))
    app.add_handler(CallbackQueryHandler(back_to_income, pattern="^back_to_income$"))
    app.add_handler(CallbackQueryHandler(income_categories, pattern="^income_categories$"))
    app.add_handler(CallbackQueryHandler(income_category_add, pattern="^inc_cat_add_new$"))
    app.add_handler(CallbackQueryHandler(income_category_selected, pattern="^inc_cat_\d+$"))
    app.add_handler(CallbackQueryHandler(income_category_select, pattern="^inc_cat_select_\d+$"))
    app.add_handler(CallbackQueryHandler(income_category_delete, pattern="^inc_cat_delete_\d+$"))
    
    # Обработчики напоминаний и настроек
    app.add_handler(CallbackQueryHandler(settings_menu, pattern="^menu_settings$"))
    app.add_handler(CallbackQueryHandler(toggle_reminders, pattern="^toggle_reminders$"))
    app.add_handler(CallbackQueryHandler(reminder_confirm, pattern="^remind_confirm_\\d+$"))
    app.add_handler(CallbackQueryHandler(reminder_cancel, pattern="^remind_cancel_\\d+$"))
    
    # Обработчики платежей (если включены)
    if PAYMENT_ENABLED and PAYMENT_TOKEN:
        app.add_handler(PreCheckoutQueryHandler(pre_checkout_callback))
        app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))
        logger.info("✅ Обработчики платежей зарегистрированы")
    
    # Обработчик ошибок
    app.add_error_handler(error_handler)
    
    # Настройка job для отправки напоминаний каждый день в 9:00 утра
    job_queue = app.job_queue
    job_queue.run_daily(
        send_reminders,
        time=time(hour=9, minute=0),
        name="daily_reminders"
    )
    logger.info("✅ Job для напоминаний настроен на 9:00 каждый день")
    
    # Настройка job для проверки таймаутов оплаты (каждую минуту)
    if PAYMENT_ENABLED and PAYMENT_TOKEN:
        job_queue.run_repeating(
            check_payment_timeouts,
            interval=60,
            first=10,
            name="payment_timeouts"
        )
        logger.info("✅ Job для проверки таймаутов оплаты настроен (каждую минуту)")
    
    # Инициализация Google Sheets при запуске
    if GOOGLE_SHEETS_ENABLED and GOOGLE_SHEETS_ID:
        try:
            logger.info("Инициализирую Google Sheets...")
            init_sheets_headers(GOOGLE_SHEETS_ID)
            logger.info("✅ Google Sheets инициализирована успешно")
        except Exception as e:
            logger.error(f"❌ Ошибка при инициализации Google Sheets: {e}")
    
    logger.info("Бот запущен")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
