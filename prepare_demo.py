#!/usr/bin/env python3
"""
Скрипт для подготовки демонстрационных данных
"""
from models import SessionLocal, Specialist, Service, WorkingHours, DayOfWeek
from datetime import time

def clear_demo_data():
    """Очистка старых демо-данных"""
    session = SessionLocal()
    try:
        print("🧹 Очистка старых данных...")
        # Не удаляем всё, только обновляем
        session.commit()
        print("✅ Готово")
    finally:
        session.close()

def create_specialists():
    """Создание специалистов"""
    session = SessionLocal()
    try:
        print("\n👥 Создание специалистов...")
        
        specialists_data = [
            {"name": "Ольга Петрова", "position": "Логопед"},
            {"name": "Мария Иванова", "position": "Нейропсихолог"},
            {"name": "Анна Сидорова", "position": "Педагог-психолог"},
        ]
        
        created_ids = []
        for spec_data in specialists_data:
            # Проверяем, нет ли уже такого специалиста
            existing = session.query(Specialist).filter(
                Specialist.name == spec_data["name"]
            ).first()
            
            if existing:
                print(f"   ⚠️  {spec_data['name']} уже существует")
                created_ids.append(existing.id)
            else:
                specialist = Specialist(
                    name=spec_data["name"],
                    position=spec_data["position"],
                    active=True
                )
                session.add(specialist)
                session.flush()
                created_ids.append(specialist.id)
                print(f"   ✅ Добавлен: {spec_data['name']} ({spec_data['position']})")
        
        session.commit()
        return created_ids
    finally:
        session.close()

def create_services():
    """Создание услуг"""
    session = SessionLocal()
    try:
        print("\n📋 Создание услуг...")
        
        services_data = [
            {"name": "Консультация логопеда", "price": 2000, "duration": 60},
            {"name": "Диагностика речи", "price": 2500, "duration": 90},
            {"name": "Нейропсихологическая диагностика", "price": 3000, "duration": 90},
            {"name": "Коррекционное занятие", "price": 2000, "duration": 60},
            {"name": "Групповое занятие", "price": 1500, "duration": 60},
        ]
        
        for service_data in services_data:
            # Проверяем, нет ли уже такой услуги
            existing = session.query(Service).filter(
                Service.name == service_data["name"]
            ).first()
            
            if existing:
                print(f"   ⚠️  {service_data['name']} уже существует")
            else:
                service = Service(
                    name=service_data["name"],
                    price=service_data["price"],
                    duration_minutes=service_data["duration"]
                )
                session.add(service)
                print(f"   ✅ Добавлена: {service_data['name']} ({service_data['price']} ₽, {service_data['duration']} мин)")
        
        session.commit()
    finally:
        session.close()

def create_working_hours(specialist_ids):
    """Создание расписания"""
    session = SessionLocal()
    try:
        print("\n⏰ Создание расписания...")
        
        # Рабочие часы для всех специалистов
        schedule = [
            (DayOfWeek.MONDAY, time(9, 0), time(18, 0)),
            (DayOfWeek.TUESDAY, time(9, 0), time(18, 0)),
            (DayOfWeek.WEDNESDAY, time(9, 0), time(18, 0)),
            (DayOfWeek.THURSDAY, time(9, 0), time(18, 0)),
            (DayOfWeek.FRIDAY, time(9, 0), time(18, 0)),
            (DayOfWeek.SATURDAY, time(10, 0), time(14, 0)),
        ]
        
        for spec_id in specialist_ids:
            specialist = session.query(Specialist).get(spec_id)
            
            # Удаляем старое расписание
            session.query(WorkingHours).filter(
                WorkingHours.specialist_id == spec_id
            ).delete()
            
            # Добавляем новое
            for day, start, end in schedule:
                wh = WorkingHours(
                    specialist_id=spec_id,
                    day_of_week=day,
                    start_time=start,
                    end_time=end,
                    active=True
                )
                session.add(wh)
            
            print(f"   ✅ Расписание для {specialist.name}")
        
        session.commit()
    finally:
        session.close()

def verify_data():
    """Проверка созданных данных"""
    session = SessionLocal()
    try:
        print("\n📊 Проверка данных...")
        
        specialists_count = session.query(Specialist).count()
        services_count = session.query(Service).count()
        hours_count = session.query(WorkingHours).count()
        
        print(f"\n✅ В базе данных:")
        print(f"   • Специалистов: {specialists_count}")
        print(f"   • Услуг: {services_count}")
        print(f"   • Записей расписания: {hours_count}")
        
        # Показываем специалистов
        specialists = session.query(Specialist).all()
        print(f"\n👥 Специалисты:")
        for spec in specialists:
            position = f" ({spec.position})" if spec.position else ""
            print(f"   • {spec.name}{position}")
        
        # Показываем услуги
        services = session.query(Service).all()
        print(f"\n📋 Услуги:")
        for service in services:
            print(f"   • {service.name} - {service.price} ₽ ({service.duration_minutes} мин)")
        
    finally:
        session.close()

if __name__ == "__main__":
    print("=" * 60)
    print("  ПОДГОТОВКА ДЕМОНСТРАЦИОННЫХ ДАННЫХ")
    print("=" * 60)
    
    try:
        # Создаем данные
        specialist_ids = create_specialists()
        create_services()
        create_working_hours(specialist_ids)
        
        # Проверяем
        verify_data()
        
        print("\n" + "=" * 60)
        print("✅ ДЕМО-ДАННЫЕ ГОТОВЫ!")
        print("=" * 60)
        print("\n📝 Что показать заказчице:")
        print("   1. /start - приветствие и меню")
        print("   2. Записаться на услугу - демонстрация календаря")
        print("   3. Управление сотрудниками (только для админа)")
        print("   4. Просмотр расписания")
        print("\n⚠️  Убедитесь что ваш Telegram ID в ADMIN_IDS в config.py")
        print("")
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
