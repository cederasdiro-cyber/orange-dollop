#!/bin/bash

# Скрипт для запуска Flask сервера с публичным доступом через ngrok

cd /workspaces/codespaces-flask

echo "==========================================="
echo "🚀 Запуск публичного Flask сервера"
echo "==========================================="

# Проверяем виртуальное окружение
if [ ! -d ".venv" ]; then
    echo "📦 Создание виртуального окружения..."
    python3 -m venv .venv
fi

# Активируем виртуальное окружение
source .venv/bin/activate

# Убиваем старые процессы на порту 5001
echo "🧹 Очищаю порт 5001..."
pkill -f "python.*app.py" || true
sleep 1

# Запускаем Flask в фоновом режиме
echo "⚡ Запуск Flask на http://localhost:5001"
python app.py > flask.log 2>&1 &
FLASK_PID=$!
echo "✅ Flask запущен (PID: $FLASK_PID)"

# Ждем запуска Flask
sleep 3

# Проверяем что Flask запустился
if ! lsof -i :5001 > /dev/null; then
    echo "❌ Flask не запустился! Проверьте flask.log"
    cat flask.log
    exit 1
fi

echo ""
echo "==========================================="
echo "🌐 Запуск ngrok для публичного доступа..."
echo "==========================================="
echo ""
echo "⏳ Ожидание ngrok (это может занять несколько секунд)..."
echo ""

# Запускаем ngrok
/tmp/ngrok http 5001 --log=stdout

# При завершении убиваем Flask
trap "kill $FLASK_PID 2>/dev/null; echo 'Сервер остановлен'" EXIT
