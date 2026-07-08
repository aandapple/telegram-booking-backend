#!/usr/bin/env python3
"""
Скрипт для добавления рабочего времени сотрудников
"""
from models import SessionLocal, Specialist, WorkingHours, DayOfWeek
from datetime import time

def add_working_hours(specialist_id, day_of_week, start_time, end_time):
    """
    Добавить рабочее время для сотрудника
    
    Args:
        specialist_id: ID специалиста
        day_of_week: DayOfWeek (MONDAY, TUESDAY и т.д.)
        start_time: время начала работы (объект time)
        end_time: время окончания работы (объект time)
    """
    session = SessionLocal()
    try:
        working_hours = WorkingHours(
            specialist_id=specialist_id,
            day_of_week=day_of_week,
            start_time=start_time,
            end_time=end_time,
            active=True
        )
        session.add(working_hours)
        session.commit()
        print(f"✅ Добавлено рабочее время для специалиста #{specialist_id}: {day_of_week.name} {start_time}-{end_time}")
    except Exception as e:
        session.rollback()
        print(f"❌ Ошибка: {e}")
    finally:
        session.close()

def show_specialists():
    """Показать всех специалистов"""
    session = SessionLocal()
    try:
        specialists = session.query(Specialist).all()
        print("\n📋 Список специалистов:")
        for s in specialists:
            print(f"  ID: {s.id} - {s.name}")
        return specialists
    finally:
        session.close()

def show_working_hours(specialist_id=None):
    """Показать рабочее время"""
    session = SessionLocal()
    try:
        query = session.query(WorkingHours)
        if specialist_id:
            query = query.filter(WorkingHours.specialist_id == specialist_id)
        
        hours = query.all()
        if not hours:
            print("⚠️ Рабочее время не найдено")
            return
        
        print("\n⏰ Рабочее время:")
        for h in hours:
            specialist = session.query(Specialist).get(h.specialist_id)
            print(f"  {specialist.name} - {h.day_of_week.name}: {h.start_time.strftime('%H:%M')}-{h.end_time.strftime('%H:%M')}")
    finally:
        session.close()

def add_standard_schedule(specialist_id, start_time="09:00", end_time="18:00", weekdays_only=True):
    """
    Добавить стандартное расписание (пн-пт или пн-вс)
    
    Args:
        specialist_id: ID специалиста
        start_time: время начала (строка "HH:MM")
        end_time: время окончания (строка "HH:MM")
        weekdays_only: True = только будни (пн-пт), False = вся неделя (пн-вс)
    """
    start_h, start_m = map(int, start_time.split(':'))
    end_h, end_m = map(int, end_time.split(':'))
    
    start = time(start_h, start_m)
    end = time(end_h, end_m)
    
    days = [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY, 
            DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]
    
    if not weekdays_only:
        days.extend([DayOfWeek.SATURDAY, DayOfWeek.SUNDAY])
    
    for day in days:
        add_working_hours(specialist_id, day, start, end)

if __name__ == "__main__":
    print("=" * 50)
    print("  Управление рабочим временем сотрудников")
    print("=" * 50)
    
    # Показать всех специалистов
    show_specialists()
    
    print("\n" + "=" * 50)
    print("Выберите действие:")
    print("1 - Добавить стандартное расписание (пн-пт, 9:00-18:00)")
    print("2 - Добавить стандартное расписание (пн-вс, 9:00-18:00)")
    print("3 - Добавить свое расписание")
    print("4 - Показать текущее расписание")
    print("0 - Выход")
    print("=" * 50)
    
    choice = input("\nВведите номер действия: ").strip()
    
    if choice == "1" or choice == "2":
        specialist_id = input("Введите ID специалиста: ").strip()
        try:
            specialist_id = int(specialist_id)
            weekdays_only = (choice == "1")
            add_standard_schedule(specialist_id, weekdays_only=weekdays_only)
            print("\n✅ Расписание добавлено!")
            show_working_hours(specialist_id)
        except ValueError:
            print("❌ Неверный ID")
    
    elif choice == "3":
        try:
            specialist_id = int(input("Введите ID специалиста: ").strip())
            
            print("\nДни недели:")
            print("0 - Понедельник, 1 - Вторник, 2 - Среда, 3 - Четверг")
            print("4 - Пятница, 5 - Суббота, 6 - Воскресенье")
            day_num = int(input("Введите номер дня (0-6): ").strip())
            day = DayOfWeek(day_num)
            
            start_time_str = input("Время начала (HH:MM, например 09:00): ").strip()
            end_time_str = input("Время окончания (HH:MM, например 18:00): ").strip()
            
            start_h, start_m = map(int, start_time_str.split(':'))
            end_h, end_m = map(int, end_time_str.split(':'))
            
            start = time(start_h, start_m)
            end = time(end_h, end_m)
            
            add_working_hours(specialist_id, day, start, end)
            show_working_hours(specialist_id)
        except Exception as e:
            print(f"❌ Ошибка: {e}")
    
    elif choice == "4":
        specialist_id_str = input("Введите ID специалиста (или Enter для всех): ").strip()
        specialist_id = int(specialist_id_str) if specialist_id_str else None
        show_working_hours(specialist_id)
    
    elif choice == "0":
        print("Выход...")
    else:
        print("❌ Неверный выбор")
