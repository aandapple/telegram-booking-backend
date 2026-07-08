from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton


def main_menu_keyboard(is_admin=False):
    """Главное меню - разные кнопки для админов и клиентов"""
    if is_admin:
        # Меню для администраторов
        keyboard = [[
            InlineKeyboardButton("💰 Доходы", callback_data="menu_income"),
            InlineKeyboardButton("💸 Расходы", callback_data="menu_expenses"),
        ], [
            InlineKeyboardButton("📋 Лист ожидания", callback_data="menu_waitlist"),
        ], [
            InlineKeyboardButton("👥 Управление сотрудниками", callback_data="menu_staff"),
        ], [
            InlineKeyboardButton("⚙️ Настройки", callback_data="menu_settings"),
        ]]
    else:
        # Меню для обычных клиентов - записаться и мои записи
        keyboard = [[
            InlineKeyboardButton("📝 Записаться на услугу", callback_data="waitlist_book"),
        ], [
            InlineKeyboardButton("📊 Мои записи", callback_data="waitlist_my"),
        ]]
    return InlineKeyboardMarkup(keyboard)


def client_menu_keyboard():
    """Упрощенное меню для клиентов"""
    keyboard = [[
        InlineKeyboardButton("📝 Записаться на услугу", callback_data="waitlist_book"),
    ]]
    return InlineKeyboardMarkup(keyboard)


def income_menu_keyboard():
    """Меню доходов"""
    keyboard = [[
        InlineKeyboardButton("➕ Добавить доход", callback_data="income_add"),
        InlineKeyboardButton("⚙️ Категории", callback_data="income_categories"),
    ], [
        InlineKeyboardButton("📊 История доходов", callback_data="income_history"),
    ], [
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_main"),
    ]]
    return InlineKeyboardMarkup(keyboard)


def income_categories_keyboard(categories):
    """Клавиатура для управления категориями доходов"""
    keyboard = []
    for cat in categories:
        keyboard.append([
            InlineKeyboardButton(f"💰 {cat.name}", callback_data=f"inc_cat_select_{cat.id}"),
            InlineKeyboardButton("🗑️", callback_data=f"inc_cat_delete_{cat.id}"),
        ])
    keyboard.append([
        InlineKeyboardButton("➕ Новая категория", callback_data="inc_cat_add_new"),
    ])
    keyboard.append([
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_income"),
    ])
    return InlineKeyboardMarkup(keyboard)


def expenses_menu_keyboard():
    """Меню расходов"""
    keyboard = [[
        InlineKeyboardButton("📊 История", callback_data="expense_history"),
        InlineKeyboardButton("⚙️ Категории", callback_data="expense_categories"),
    ], [
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_main"),
    ]]
    return InlineKeyboardMarkup(keyboard)


def expense_categories_keyboard(categories):
    """Клавиатура для управления категориями расходов"""
    keyboard = []
    for cat in categories:
        keyboard.append([
            InlineKeyboardButton(f"💰 {cat.name}", callback_data=f"cat_select_{cat.id}"),
            InlineKeyboardButton("🗑️", callback_data=f"cat_delete_{cat.id}"),
        ])
    keyboard.append([
        InlineKeyboardButton("➕ Новая категория", callback_data="cat_add_new"),
    ])
    keyboard.append([
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_expenses"),
    ])
    return InlineKeyboardMarkup(keyboard)


def waitlist_menu_keyboard(is_admin=False):
    """Меню листа ожидания - разное для админов и клиентов"""
    keyboard = [[
        InlineKeyboardButton("📝 Записаться", callback_data="waitlist_book"),
    ]]
    
    if is_admin:
        # Для администраторов: только все записи
        keyboard.append([
            InlineKeyboardButton("⚡ Все записи (админ)", callback_data="waitlist_all"),
        ])
    else:
        # Для обычных клиентов: свои записи
        keyboard.append([
            InlineKeyboardButton("📊 Мои записи", callback_data="waitlist_my"),
        ])
    
    keyboard.append([
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_main"),
    ])
    return InlineKeyboardMarkup(keyboard)


def yes_no_keyboard():
    """Клавиатура Да/Нет"""
    keyboard = [[
        InlineKeyboardButton("✅ Да", callback_data="confirm_yes"),
        InlineKeyboardButton("❌ Нет", callback_data="confirm_no"),
    ]]
    return InlineKeyboardMarkup(keyboard)


def payment_status_keyboard():
    """Клавиатура для выбора статуса оплаты"""
    keyboard = [[
        InlineKeyboardButton("✅ Оплачено", callback_data="payment_paid"),
        InlineKeyboardButton("⏳ Ожидание", callback_data="payment_pending"),
    ], [
        InlineKeyboardButton("❌ Отменить", callback_data="payment_cancel"),
    ]]
    return InlineKeyboardMarkup(keyboard)


def request_contact_keyboard():
    """Клавиатура для запроса контакта"""
    keyboard = [[
        KeyboardButton("📱 Поделиться контактом", request_contact=True),
    ]]
    return ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)


def remove_keyboard():
    """Удаление клавиатуры"""
    from telegram import ReplyKeyboardRemove
    return ReplyKeyboardRemove()


def staff_menu_keyboard():
    """Меню управления сотрудниками"""
    keyboard = [[
        InlineKeyboardButton("⏰ Настроить расписание", callback_data="staff_schedule"),
    ], [
        InlineKeyboardButton("📋 Просмотр расписания", callback_data="staff_view_schedule"),
    ], [
        InlineKeyboardButton("➕ Добавить сотрудника", callback_data="staff_add"),
        InlineKeyboardButton("🗑️ Удалить сотрудника", callback_data="staff_delete"),
    ], [
        InlineKeyboardButton("◀️ Назад", callback_data="back_to_main"),
    ]]
    return InlineKeyboardMarkup(keyboard)
