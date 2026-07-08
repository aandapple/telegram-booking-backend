#!/usr/bin/env python3
"""
Быстрая очистка тестовых/некорректных данных перед демонстрацией
"""
from models import SessionLocal, Specialist, Service, Booking, WorkingHours

def clean_test_data():
    """Удаление тестовых данных"""
    session = SessionLocal()
    try:
        print("🧹 Очистка тестовых данных...\n")
        
        # Удаляем тестовых специалистов
        test_specialists = session.query(Specialist).filter(
            (Specialist.name.like('%Никит%')) | 
            (Specialist.position.like('%зумер%')) |
            (Specialist.position.like('%бездельник%'))
        ).all()
        
        if test_specialists:
            print("❌ Удаление тестовых специалистов:")
            for spec in test_specialists:
                print(f"   • {spec.name} ({spec.position})")
                # Удаляем связанные данные
                session.query(WorkingHours).filter(WorkingHours.specialist_id == spec.id).delete()
                session.query(Booking).filter(Booking.specialist_id == spec.id).delete()
                session.delete(spec)
        
        # Удаляем тестовые услуги
        test_services = session.query(Service).filter(
            (Service.name.like('%тест%')) |
            (Service.name.like('%Test%'))
        ).all()
        
        if test_services:
            print("\n❌ Удаление тестовых услуг:")
            for service in test_services:
                print(f"   • {service.name}")
                session.query(Booking).filter(Booking.service_id == service.id).delete()
                session.delete(service)
        
        # Удаляем тестовые записи клиентов
        test_bookings = session.query(Booking).join(Booking.client).filter(
            (Booking.client.has(name__like='%тест%')) |
            (Booking.client.has(name__like='%Test%'))
        ).all()
        
        if test_bookings:
            print(f"\n❌ Удаление {len(test_bookings)} тестовых записей")
        
        session.commit()
        print("\n✅ Очистка завершена!")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Ошибка: {e}")
    finally:
        session.close()

def show_current_data():
    """Показать текущие данные"""
    session = SessionLocal()
    try:
        print("\n" + "=" * 50)
        print("📊 ТЕКУЩИЕ ДАННЫЕ В БАЗЕ")
        print("=" * 50)
        
        specialists = session.query(Specialist).order_by(Specialist.id).all()
        print(f"\n👥 Специалисты ({len(specialists)}):")
        for spec in specialists:
            position = f" ({spec.position})" if spec.position else ""
            print(f"   • {spec.name}{position}")
        
        services = session.query(Service).limit(8).all()
        print(f"\n📋 Услуги (показаны первые {len(services)}):")
        for service in services:
            print(f"   • {service.name} - {service.price} ₽ ({service.duration_minutes} мин)")
        
        bookings_count = session.query(Booking).count()
        print(f"\n📝 Записей клиентов: {bookings_count}")
        
    finally:
        session.close()

if __name__ == "__main__":
    print("=" * 50)
    print("  ФИНАЛЬНАЯ ПОДГОТОВКА К ДЕМОНСТРАЦИИ")
    print("=" * 50)
    
    clean_test_data()
    show_current_data()
    
    print("\n" + "=" * 50)
    print("✅ ГОТОВО К ДЕМОНСТРАЦИИ!")
    print("=" * 50)
    print("\n💡 Следующие шаги:")
    print("   1. Откройте QUICK_START.txt для быстрой справки")
    print("   2. Убедитесь что бот запущен: ps aux | grep main.py")
    print("   3. Проверьте что вы - админ в config.py")
    print("   4. Начинайте демонстрацию! 🚀\n")
