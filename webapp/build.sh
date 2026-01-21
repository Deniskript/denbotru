#!/bin/bash

echo "🚀 Building Crypto AI WebApp..."

cd /root/crypto-bot/webapp

# Устанавливаем зависимости если нужно
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
fi

# Собираем
echo "🔨 Building..."
npm run build

# Проверяем результат
if [ -d "dist" ]; then
    echo "✅ Build successful!"
    echo "📁 Output: /root/crypto-bot/webapp/dist"
    ls -la dist/
else
    echo "❌ Build failed!"
    exit 1
fi
