#!/bin/bash

# Скрипт для настройки и запуска бота

set -e  # Выход при ошибке

echo "🤖 Бот управления доходами и расходами"
echo "======================================"
echo ""

# Проверка Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 не установлен"
    exit 1
fi

echo "✅ Python3 найден: $(python3 --version)"
echo ""

# Создание виртуального окружения
if [ ! -d "venv" ]; then
    echo "📦 Создание виртуального окружения..."
    python3 -m venv venv
    echo "✅ Виртуальное окружение создано"
else
    echo "✅ Виртуальное окружение уже существует"
fi

echo ""
echo "🔄 Активация виртуального окружения..."
source venv/bin/activate

echo "📥 Установка зависимостей..."
pip install -q -r requirements.txt
echo "✅ Зависимости установлены"

echo ""
echo "🗄️ Инициализация БД..."
python3 init_db.py

echo ""
echo "⚠️ ВАЖНО: Обновите .env файл:"
echo "  - BOT_TOKEN: получите у @BotFather"
echo "  - ADMIN_IDS: ваш Telegram ID"
echo ""

read -p "Продолжить запуск бота? (y/n) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🚀 Запуск бота..."
    python3 main.py
else
    echo "❌ Запуск отменен"
    exit 1
fi
