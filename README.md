# 🚀 Crypto AI Trader Bot

AI-powered криптовалютный торговый бот с анализом на базе 5 модулей и интеграцией с Telegram.

## 📋 Описание

Crypto AI Trader — это продвинутый торговый бот для криптовалют, который использует:
- 🧠 **5 модулей анализа**: Technical, Market Data, News, Sentiment, Whale Activity
- 🤖 **AI анализ**: Claude 3.5 Sonnet через OpenRouter
- 📊 **Виртуальная торговля**: Тестирование стратегий без риска
- 📱 **Telegram Mini App**: Удобный веб-интерфейс
- 🎯 **4 режима торговли**: Scalping, Swing, Position, Hold

## ✨ Основные возможности

### Анализ рынка
- **Technical Analysis**: RSI, MACD, Bollinger Bands, Moving Averages, ATR, Support/Resistance
- **Market Data**: Price, Volume, Funding Rate, Open Interest, Long/Short Ratio
- **News Analysis**: Анализ криптовалютных новостей через CryptoCompare
- **Sentiment**: Fear & Greed Index (как контр-индикатор)
- **Whale Activity**: Отслеживание крупных транзакций

### Trading Engine
- ✅ Автоматическая генерация сигналов
- ✅ Risk management (лимиты, корреляции, волатильность)
- ✅ Position management (SL/TP, trailing stop)
- ✅ Event watchers (триггеры на события)
- ✅ Статистика и аналитика

### Telegram Bot
- 📱 Команды для управления ботом
- 🔔 Уведомления о сигналах и позициях
- 📊 Просмотр статистики
- 🎨 Mini App для детальной информации

### WebApp (Telegram Mini App)
- 🏠 Главная страница с quick stats
- 🎯 Активная торговля (управление позициями)
- 📊 Детальная статистика (день/неделя/месяц)
- 👤 Личный кабинет
- 🔍 AI анализ монет

## 🛠 Технологии

### Backend
- **Python 3.11+**
- **aiogram 3.x** - Telegram Bot Framework
- **FastAPI** - REST API
- **asyncpg** - PostgreSQL async driver
- **Redis** - Caching
- **aiohttp** - Async HTTP client

### Frontend
- **Vanilla JavaScript (ES6+)**
- **Vite** - Build tool
- **Telegram WebApp SDK**

### Database
- **PostgreSQL 16** - Main database
- **Redis 7** - Cache layer

### External APIs
- **Bybit API** - Market data
- **CryptoCompare** - News
- **CoinGecko** - Fear & Greed Index
- **OpenRouter** - AI analysis (Claude 3.5 Sonnet)

## 📦 Установка

### 1. Клонировать репозиторий

```bash
git clone <repository-url>
cd crypto-bot
```

### 2. Создать виртуальное окружение

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows
```

### 3. Установить зависимости

```bash
pip install -r requirements.txt
```

### 4. Настроить переменные окружения

Создать файл `.env`:

```bash
# Telegram Bot
BOT_TOKEN=your_telegram_bot_token
BOT_USERNAME=your_bot_username
WEBAPP_URL=https://your-webapp-url.com

# Database
DATABASE_URL=postgresql://user:password@localhost/crypto_ai_db

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# APIs
BYBIT_API_KEY=optional
BYBIT_API_SECRET=optional
CRYPTOCOMPARE_API_KEY=your_cryptocompare_key
COINGECKO_API_KEY=optional
OPENROUTER_API_KEY=your_openrouter_key

# AI
AI_MODEL=anthropic/claude-3.5-sonnet
AI_TIMEOUT=30

# Security
SECRET_KEY=your_secret_key_here
```

### 5. Создать базу данных

```bash
# Подключиться к PostgreSQL
psql -U postgres

# Создать БД
CREATE DATABASE crypto_ai_db;

# Выполнить миграции
\c crypto_ai_db
\i migrations/001_initial.sql
\i migrations/002_trading.sql
```

### 6. Собрать WebApp

```bash
cd webapp
npm install
npm run build
cd ..
```

### 7. Запустить бота

```bash
# Telegram bot
python -m app.main

# API server (в отдельном терминале)
python run_api.py
```

## 🚀 Запуск в продакшене

### Docker Compose

```bash
docker-compose up -d
```

### Supervisor

```bash
# Скопировать конфигурацию
sudo cp supervisor.conf /etc/supervisor/conf.d/crypto-bot.conf

# Перезагрузить supervisor
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start crypto:*
```

### Nginx

```bash
# Скопировать конфигурацию
sudo cp nginx.conf /etc/nginx/sites-available/crypto-bot
sudo ln -s /etc/nginx/sites-available/crypto-bot /etc/nginx/sites-enabled/

# Проверить и перезагрузить
sudo nginx -t
sudo systemctl reload nginx
```

## 📊 Структура проекта

```
crypto-bot/
├── app/                      # Backend (Python)
│   ├── api/                  # REST API (FastAPI)
│   │   └── routes/           # API endpoints
│   ├── core/                 # Ядро (config, database, redis)
│   ├── handlers/             # Telegram bot handlers
│   ├── middlewares/          # Auth, rate limit, subscription
│   ├── models/               # Database models
│   ├── modules/              # Analysis modules
│   ├── services/             # External services
│   │   ├── ai/               # AI analyzers
│   │   └── data_providers/   # Bybit, CoinGecko
│   ├── trading/              # Trading Engine
│   └── utils/                # Helpers
├── webapp/                   # Telegram Mini App
│   ├── src/
│   │   ├── main.js           # Main logic
│   │   └── styles/           # CSS
│   └── public/
│       └── index.html
├── landing/                  # Landing page
├── migrations/               # Database migrations
├── scripts/                  # Utility scripts
├── requirements.txt
├── docker-compose.yml
└── README.md
```

## 📡 API Endpoints

### User
- `GET /api/user/me` - Get user profile
- `GET /api/user/subscription` - Get subscription info

### Analysis
- `POST /api/analysis` - Analyze symbol
- `GET /api/analysis/history` - Get analysis history

### Signals
- `GET /api/signals` - Get all signals
- `GET /api/signals/active` - Get active signals

### Positions
- `GET /api/positions/open` - Get open positions
- `POST /api/positions/{id}/close` - Close position

### Stats
- `GET /api/stats?period=day|week|month|all` - Get statistics

### Trading
- `POST /api/trading/start` - Start trading engine
- `POST /api/trading/stop` - Stop trading engine
- `GET /api/trading/status` - Get trading status
- `GET /api/trading/settings` - Get settings
- `PUT /api/trading/settings` - Update settings

## 🎯 Режимы торговли

### 1. SCALPING
- ⏱ **Таймфрейм**: 1-30 минут
- 📊 **Частота**: 100+ сделок/день
- 🎯 **Take Profit**: 1.5x от Stop Loss
- 💰 **Risk**: 1% на сделку

### 2. SWING
- ⏱ **Таймфрейм**: Часы - дни
- 📊 **Частота**: 5-20 сделок/день
- 🎯 **Take Profit**: 2x от Stop Loss
- 💰 **Risk**: 2% на сделку

### 3. POSITION
- ⏱ **Таймфрейм**: Дни - недели
- 📊 **Частота**: 1-5 сделок/неделю
- 🎯 **Take Profit**: 2.5x от Stop Loss
- 💰 **Risk**: 3% на сделку

### 4. HOLD
- ⏱ **Таймфрейм**: Недели - месяцы
- 📊 **Частота**: Долгосрочные позиции
- 🎯 **Take Profit**: 3x от Stop Loss
- 💰 **Risk**: 5% на сделку

## 🔐 Безопасность

- ✅ Telegram WebApp authentication
- ✅ Rate limiting
- ✅ Environment variables для секретов
- ✅ PostgreSQL prepared statements
- ✅ Redis caching с TTL
- ✅ CORS политика

## 🧪 Тестирование

```bash
# Запустить тесты
pytest

# С coverage
pytest --cov=app tests/
```

## 📝 Лицензия

Proprietary - All rights reserved

## 👨‍💻 Автор

Crypto AI Trader Team

## 📧 Контакты

- Telegram: [@your_bot](https://t.me/your_bot)
- Website: https://your-website.com

---

**Дата создания**: 2026-01-21  
**Версия**: 1.0.0  
**Статус**: Production Ready ✅
