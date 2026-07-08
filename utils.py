"""
Вспомогательные функции для работы с БД и администрирования
"""

from models import SessionLocal, Client, WaitlistItem, Income, Service, PaymentStatus
from datetime import datetime
from typing import List, Optional


def get_client_by_telegram_id(telegram_id: int) -> Optional[Client]:
    """Получить клиента по Telegram ID"""
    db = SessionLocal()
    try:
        return db.query(Client).filter(Client.telegram_id == telegram_id).first()
    finally:
        db.close()


def get_all_services() -> List[Service]:
    """Получить все услуги"""
    db = SessionLocal()
    try:
        return db.query(Service).all()
    finally:
        db.close()


def get_waitlist_pending() -> List[WaitlistItem]:
    """Получить все ожидающие записи"""
    db = SessionLocal()
    try:
        return db.query(WaitlistItem).filter(
            WaitlistItem.status == PaymentStatus.PENDING
        ).all()
    finally:
        db.close()


def get_income_total(start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> float:
    """Получить общий доход за период"""
    db = SessionLocal()
    try:
        query = db.query(Income)
        
        if start_date:
            query = query.filter(Income.created_at >= start_date)
        if end_date:
            query = query.filter(Income.created_at <= end_date)
        
        incomes = query.all()
        return sum(income.amount for income in incomes)
    finally:
        db.close()


def get_expense_total(start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> float:
    """Получить общие расходы за период"""
    from models import Expense
    
    db = SessionLocal()
    try:
        query = db.query(Expense)
        
        if start_date:
            query = query.filter(Expense.created_at >= start_date)
        if end_date:
            query = query.filter(Expense.created_at <= end_date)
        
        expenses = query.all()
        return sum(exp.amount * exp.quantity for exp in expenses)
    finally:
        db.close()


def get_balance(start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> float:
    """Получить баланс (доходы - расходы)"""
    income = get_income_total(start_date, end_date)
    expense = get_expense_total(start_date, end_date)
    return income - expense


def format_currency(amount: float) -> str:
    """Форматировать число как валюту"""
    return f"{amount:,.2f}₽".replace(",", " ")


def format_datetime(dt: datetime) -> str:
    """Форматировать дату и время"""
    return dt.strftime("%d.%m.%Y %H:%M")


def format_date(dt: datetime) -> str:
    """Форматировать дату"""
    return dt.strftime("%d.%m.%Y")


def is_admin(telegram_id: int, admin_ids: List[int]) -> bool:
    """Проверить, является ли пользователь администратором"""
    return telegram_id in admin_ids
