-- Миграция для Trading Engine
-- Версия: 002
-- Дата: 2025-01-20

-- =============================================
-- ТАБЛИЦА СИГНАЛОВ
-- =============================================
CREATE TABLE IF NOT EXISTS trade_signals (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    direction VARCHAR(10) NOT NULL,
    score FLOAT NOT NULL,
    confidence FLOAT NOT NULL,
    strength VARCHAR(20),
    entry_price FLOAT NOT NULL,
    stop_loss FLOAT,
    take_profit FLOAT,
    risk_percent FLOAT DEFAULT 2.0,
    risk_reward_ratio FLOAT DEFAULT 1.5,
    trading_mode VARCHAR(20) DEFAULT 'SWING',
    trigger_type VARCHAR(30) DEFAULT 'SCHEDULED',
    modules_data JSONB,
    ai_reasoning TEXT,
    is_urgent BOOLEAN DEFAULT FALSE,
    is_executed BOOLEAN DEFAULT FALSE,
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_signals_symbol ON trade_signals(symbol);
CREATE INDEX IF NOT EXISTS idx_signals_created ON trade_signals(created_at);
CREATE INDEX IF NOT EXISTS idx_signals_urgent ON trade_signals(is_urgent) WHERE is_urgent = TRUE;

-- =============================================
-- ТАБЛИЦА ПОЗИЦИЙ
-- =============================================
CREATE TABLE IF NOT EXISTS positions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    signal_id INTEGER REFERENCES trade_signals(id),
    symbol VARCHAR(10) NOT NULL,
    direction VARCHAR(10) NOT NULL,
    entry_price FLOAT NOT NULL,
    current_price FLOAT,
    exit_price FLOAT,
    stop_loss FLOAT NOT NULL,
    take_profit FLOAT NOT NULL,
    size_usd FLOAT NOT NULL DEFAULT 100,
    leverage FLOAT DEFAULT 1,
    pnl FLOAT DEFAULT 0,
    pnl_percent FLOAT DEFAULT 0,
    status VARCHAR(20) DEFAULT 'OPEN',
    entry_reason TEXT,
    exit_reason TEXT,
    entry_modules_snapshot JSONB,
    trading_mode VARCHAR(20) DEFAULT 'SWING',
    opened_at TIMESTAMP DEFAULT NOW(),
    closed_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_positions_user ON positions(user_id);
CREATE INDEX IF NOT EXISTS idx_positions_status ON positions(status);
CREATE INDEX IF NOT EXISTS idx_positions_symbol ON positions(symbol);
CREATE INDEX IF NOT EXISTS idx_positions_user_open ON positions(user_id, status) WHERE status = 'OPEN';

-- =============================================
-- ТАБЛИЦА СДЕЛОК (история)
-- =============================================
CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    position_id INTEGER REFERENCES positions(id),
    symbol VARCHAR(10) NOT NULL,
    direction VARCHAR(10) NOT NULL,
    entry_price FLOAT NOT NULL,
    exit_price FLOAT NOT NULL,
    stop_loss FLOAT,
    take_profit FLOAT,
    size_usd FLOAT NOT NULL,
    leverage FLOAT DEFAULT 1,
    pnl FLOAT NOT NULL,
    pnl_percent FLOAT NOT NULL,
    is_winner BOOLEAN NOT NULL,
    exit_type VARCHAR(20),
    entry_reason TEXT,
    exit_reason TEXT,
    modules_snapshot JSONB,
    technical_correct BOOLEAN,
    market_data_correct BOOLEAN,
    news_correct BOOLEAN,
    sentiment_correct BOOLEAN,
    whale_correct BOOLEAN,
    trading_mode VARCHAR(20),
    opened_at TIMESTAMP NOT NULL,
    closed_at TIMESTAMP NOT NULL,
    duration_minutes INTEGER
);

CREATE INDEX IF NOT EXISTS idx_trades_user ON trades(user_id);
CREATE INDEX IF NOT EXISTS idx_trades_closed ON trades(closed_at);
CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);
CREATE INDEX IF NOT EXISTS idx_trades_winner ON trades(is_winner);
CREATE INDEX IF NOT EXISTS idx_trades_user_date ON trades(user_id, closed_at);

-- =============================================
-- ТАБЛИЦА ДНЕВНОЙ СТАТИСТИКИ
-- =============================================
CREATE TABLE IF NOT EXISTS daily_stats (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    total_trades INTEGER DEFAULT 0,
    winning_trades INTEGER DEFAULT 0,
    losing_trades INTEGER DEFAULT 0,
    total_pnl FLOAT DEFAULT 0,
    win_rate FLOAT DEFAULT 0,
    best_trade_pnl FLOAT,
    worst_trade_pnl FLOAT,
    UNIQUE(user_id, date)
);

CREATE INDEX IF NOT EXISTS idx_daily_stats_user_date ON daily_stats(user_id, date);

-- =============================================
-- ТАБЛИЦА ТОЧНОСТИ МОДУЛЕЙ
-- =============================================
CREATE TABLE IF NOT EXISTS module_accuracy (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    module_name VARCHAR(50) NOT NULL,
    period VARCHAR(20) NOT NULL,
    signals_count INTEGER DEFAULT 0,
    correct_signals INTEGER DEFAULT 0,
    accuracy FLOAT DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(user_id, module_name, period)
);

-- =============================================
-- ТАБЛИЦА НАСТРОЕК TRADING ENGINE
-- =============================================
CREATE TABLE IF NOT EXISTS trading_settings (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE UNIQUE,
    trading_mode VARCHAR(20) DEFAULT 'SWING',
    symbols TEXT[] DEFAULT ARRAY['BTC', 'ETH', 'SOL'],
    is_active BOOLEAN DEFAULT FALSE,
    max_positions INTEGER DEFAULT 5,
    risk_per_trade FLOAT DEFAULT 2.0,
    daily_loss_limit FLOAT DEFAULT 5.0,
    notifications_enabled BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- =============================================
-- КОММЕНТАРИИ К ТАБЛИЦАМ
-- =============================================
COMMENT ON TABLE trade_signals IS 'Торговые сигналы от системы';
COMMENT ON TABLE positions IS 'Открытые и закрытые позиции (виртуальная торговля)';
COMMENT ON TABLE trades IS 'История сделок для статистики';
COMMENT ON TABLE daily_stats IS 'Агрегированная дневная статистика';
COMMENT ON TABLE module_accuracy IS 'Точность каждого модуля анализа';
COMMENT ON TABLE trading_settings IS 'Персональные настройки торговли пользователя';

-- =============================================
-- ГОТОВО
-- =============================================
SELECT 'Migration 002_trading completed successfully' as status;
