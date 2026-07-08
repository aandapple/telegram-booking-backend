"""
Скрипт для инициализации БД с тестовыми данными
Используйте: python3 init_db.py
"""

from models import SessionLocal, Service, ExpenseCategory, Specialist, WorkingHours, DayOfWeek
from datetime import datetime, time

def init_database():
    """Инициализация БД с примерами услуг, специалистов и расписанием"""
    db = SessionLocal()
    
    try:
        # ===== УСЛУГИ =====
        existing_services = db.query(Service).count()
        if existing_services == 0:
            print("➕ Добавляем услуги...")
            
            services = [
                Service(
                    name="Консультация логопеда",
                    description="Индивидуальная консультация",
                    price=500,
                    duration_minutes=30
                ),
                Service(
                    name="Занятие логопеда",
                    description="Полноценное занятие с логопедом",
                    price=800,
                    duration_minutes=60
                ),
                Service(
                    name="Курс по ораторству",
                    description="Групповой курс",
                    price=1500,
                    duration_minutes=90
                ),
                Service(
                    name="Индивидуальный тренинг",
                    description="Персональное обучение",
                    price=2000,
                    duration_minutes=60
                ),
            ]
            db.add_all(services)
            db.commit()
            print(f"✅ Добавлено {len(services)} услуг")
        else:
            print(f"ℹ️ Услуги уже существуют ({existing_services} шт.)")
        
        # ===== СПЕЦИАЛИСТЫ =====
        existing_specialists = db.query(Specialist).count()
        if existing_specialists == 0:
            print("➕ Добавляем специалистов...")
            
            specialists = [
                Specialist(
                    telegram_id=1111111111,
                    name="Ольга Петрова",
                    position="Логопед",
                    phone="+7-999-111-11-11",
                    active=True
                ),
                Specialist(
                    telegram_id=2222222222,
                    name="Мария Иванова",
                    position="Тренер по ораторству",
                    phone="+7-999-222-22-22",
                    active=True
                ),
                Specialist(
                    telegram_id=3333333333,
                    name="Анна Сидорова",
                    position="Преподаватель",
                    phone="+7-999-333-33-33",
                    active=True
                ),
            ]
            db.add_all(specialists)
            db.commit()
            print(f"✅ Добавлено {len(specialists)} специалистов")
            
            # ===== РАСПИСАНИЕ =====
            print("➕ Устанавливаем расписание...")
            
            for specialist in specialists:
                # Понедельник-пятница: 9:00-18:00
                for day in [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]:
                    working_hour = WorkingHours(
                        specialist_id=specialist.id,
                        day_of_week=day,
                        start_time=time(9, 0),
                        end_time=time(18, 0),
                        active=True
                    )
                    db.add(working_hour)
                
                # Суббота: 10:00-14:00
                saturday = WorkingHours(
                    specialist_id=specialist.id,
                    day_of_week=DayOfWeek.SATURDAY,
                    start_time=time(10, 0),
                    end_time=time(14, 0),
                    active=True
                )
                db.add(saturday)
                
                # Воскресенье: выходной
                sunday = WorkingHours(
                    specialist_id=specialist.id,
                    day_of_week=DayOfWeek.SUNDAY,
                    start_time=time(0, 0),
                    end_time=time(0, 0),
                    active=False
                )
                db.add(sunday)
            
            db.commit()
            print(f"✅ Расписание установлено")
        else:
            print(f"ℹ️ Специалисты уже существуют ({existing_specialists} шт.)")
        
        # ===== КАТЕГОРИИ РАСХОДОВ =====
        existing_categories = db.query(ExpenseCategory).count()
        if existing_categories == 0:
            print("➕ Добавляем категории расходов...")
            
            categories = [
                ExpenseCategory(
                    name="Аренда помещения",
                    description="Ежемесячная аренда офиса/кабинета"
                ),
                ExpenseCategory(
                    name="Заработная плата",
                    description="Зарплата специалистам"
                ),
                ExpenseCategory(
                    name="Материалы и расходники",
                    description="Канцелярия, материалы для занятий"
                ),
                ExpenseCategory(
                    name="Оборудование",
                    description="Компьютеры, доски, мебель"
                ),
                ExpenseCategory(
                    name="Маркетинг и реклама",
                    description="Реклама, продвижение"
                ),
                ExpenseCategory(
                    name="Коммунальные услуги",
                    description="Свет, вода, интернет"
                ),
                ExpenseCategory(
                    name="Транспорт",
                    description="Доставка, топливо"
                ),
                ExpenseCategory(
                    name="Прочие расходы",
                    description="Другие расходы"
                ),
            ]
            db.add_all(categories)
            db.commit()
            print(f"✅ Добавлено {len(categories)} категорий расходов")
        else:
            print(f"ℹ️ Категории расходов уже существуют ({existing_categories} шт.)")
        
        print("\n✨ БД инициализирована успешно!")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
