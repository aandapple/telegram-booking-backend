from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Enum as SQLEnum, ForeignKey, Time
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime, time
import enum
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"  # Ожидает оплаты
    PAID = "paid"  # Оплачено
    CANCELLED = "cancelled"  # Отменено


class DayOfWeek(int, enum.Enum):
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


class Client(Base):
    __tablename__ = "clients"
    
    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(Integer, unique=True, index=True)
    name = Column(String, index=True)
    phone = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    bookings = relationship("Booking", back_populates="client")
    income_records = relationship("Income", back_populates="client")


class Specialist(Base):
    __tablename__ = "specialists"
    
    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(Integer, unique=True, index=True)
    name = Column(String, index=True)
    position = Column(String)  # Логопед, Преподаватель и т.д.
    phone = Column(String)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    working_hours = relationship("WorkingHours", back_populates="specialist")
    bookings = relationship("Booking", back_populates="specialist")
    closed_slots = relationship("ClosedSlot", back_populates="specialist")


class Service(Base):
    __tablename__ = "services"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String)
    price = Column(Float)
    duration_minutes = Column(Integer, default=60)  # Длительность в минутах
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    bookings = relationship("Booking", back_populates="service")


class WorkingHours(Base):
    __tablename__ = "working_hours"
    
    id = Column(Integer, primary_key=True, index=True)
    specialist_id = Column(Integer, ForeignKey("specialists.id"))
    day_of_week = Column(SQLEnum(DayOfWeek))  # 0 = Понедельник, 6 = Воскресенье
    start_time = Column(Time)  # Время начала рабочего дня
    end_time = Column(Time)  # Время окончания рабочего дня
    active = Column(Boolean, default=True)
    
    # Связи
    specialist = relationship("Specialist", back_populates="working_hours")


class ClosedSlot(Base):
    __tablename__ = "closed_slots"
    
    id = Column(Integer, primary_key=True, index=True)
    specialist_id = Column(Integer, ForeignKey("specialists.id"))
    start_datetime = Column(DateTime)  # Когда закрыто
    end_datetime = Column(DateTime)  # Когда откроется
    reason = Column(String)  # Причина (выходной, обслуживание и т.д.)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    specialist = relationship("Specialist", back_populates="closed_slots")


class Booking(Base):
    __tablename__ = "bookings"
    
    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"))
    specialist_id = Column(Integer, ForeignKey("specialists.id"))
    service_id = Column(Integer, ForeignKey("services.id"))
    start_datetime = Column(DateTime)  # Когда начинается занятие
    end_datetime = Column(DateTime)  # Когда заканчивается занятие
    status = Column(SQLEnum(PaymentStatus), default=PaymentStatus.PENDING)
    notes = Column(String)
    is_for_child = Column(Boolean, default=False)  # Запись для ребенка
    child_name = Column(String)  # Имя ребенка
    child_age = Column(Integer)  # Возраст ребенка
    contact_phone = Column(String)  # Контактный телефон
    prepayment_required = Column(Boolean, default=False)  # Нужна ли предоплата
    prepayment_amount = Column(Float)  # Сумма предоплаты
    prepayment_paid = Column(Boolean, default=False)  # Предоплата внесена
    # Дополнительные участники (JSON: {"adults": ["name1", "name2"], "children": [{"name": "Маша", "age": 7}]})
    additional_participants = Column(String)  # JSON с доп. взрослыми и детьми
    reminder_sent = Column(Boolean, default=False)  # Напоминание отправлено
    payment_pending = Column(Boolean, default=False)  # Ожидается автоматическая оплата
    payment_expires_at = Column(DateTime)  # Время истечения ожидания оплаты (15 минут)
    telegram_payment_charge_id = Column(String)  # ID платежа из Telegram
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    client = relationship("Client", back_populates="bookings")
    specialist = relationship("Specialist", back_populates="bookings")
    service = relationship("Service", back_populates="bookings")
    income = relationship("Income", back_populates="booking", uselist=False)


class Income(Base):
    __tablename__ = "income"
    
    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"))
    booking_id = Column(Integer, ForeignKey("bookings.id"))
    category_id = Column(Integer, ForeignKey("income_categories.id"))
    amount = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    client = relationship("Client", back_populates="income_records")
    booking = relationship("Booking", back_populates="income")
    category = relationship("IncomeCategory", back_populates="income_records")


class IncomeCategory(Base):
    __tablename__ = "income_categories"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    description = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    income_records = relationship("Income", back_populates="category")


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    description = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    expenses = relationship("Expense", back_populates="category")


class Expense(Base):
    __tablename__ = "expenses"
    
    id = Column(Integer, primary_key=True, index=True)
    category_id = Column(Integer, ForeignKey("expense_categories.id"))
    amount = Column(Float)
    quantity = Column(Float, default=1)
    description = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    category = relationship("ExpenseCategory", back_populates="expenses")


class Settings(Base):
    __tablename__ = "settings"
    
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, nullable=False)
    value = Column(String, nullable=False)
    description = Column(String)


# Создание таблиц
Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
