-- Migration 003: Extended Settings for Trading Engine
-- Расширение таблицы trading_settings для полного контроля торговли

-- ===============================================
-- РАСШИРЕНИЕ ТАБЛИЦЫ trading_settings
-- ===============================================

-- Режим работы (signals = только уведомления, auto_trading = автоматическая торговля)
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS work_mode VARCHAR(20) DEFAULT 'signals';

-- Переименовываем trading_mode в trading_style (если нужно)
-- ALTER TABLE trading_settings RENAME COLUMN trading_mode TO trading_style;

-- Максимум сделок за сессию
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS max_trades_per_session INTEGER DEFAULT 10;

-- Take Profit множитель от Stop Loss
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS take_profit_multiplier DECIMAL(4,2) DEFAULT 2.0;

-- Stop Loss как множитель ATR
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS stop_loss_atr_multiplier DECIMAL(4,2) DEFAULT 1.5;

-- Trailing Stop
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS trailing_stop_enabled BOOLEAN DEFAULT false;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS trailing_stop_percent DECIMAL(4,2) DEFAULT 1.5;

-- Режим исполнения (virtual = симуляция, real = реальная торговля)
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS execution_mode VARCHAR(20) DEFAULT 'virtual';

-- Плечо (для реальной торговли)
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS leverage INTEGER DEFAULT 1;

-- Bybit API ключи (зашифрованные)
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS bybit_api_key_encrypted TEXT;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS bybit_api_secret_encrypted TEXT;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS bybit_testnet BOOLEAN DEFAULT true;

-- Bybit connection status (для кэширования)
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS bybit_connected BOOLEAN DEFAULT false;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS bybit_balance DECIMAL(20,8) DEFAULT 0;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS bybit_last_check TIMESTAMP;

-- Уведомления - минимальные пороги
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notification_min_score INTEGER DEFAULT 60;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notification_min_confidence DECIMAL(4,2) DEFAULT 0.70;

-- Детальные настройки уведомлений
ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notify_new_signals BOOLEAN DEFAULT true;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notify_position_open BOOLEAN DEFAULT true;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notify_position_close BOOLEAN DEFAULT true;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notify_stop_loss BOOLEAN DEFAULT true;

ALTER TABLE trading_settings 
ADD COLUMN IF NOT EXISTS notify_take_profit BOOLEAN DEFAULT true;

-- ===============================================
-- РАСШИРЕНИЕ ТАБЛИЦЫ positions
-- ===============================================

-- Цена входа указанная пользователем (для ручного ввода)
ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS user_entry_price DECIMAL(20,8);

-- Bybit Order IDs (для реальной торговли)
ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS bybit_order_id VARCHAR(100);

ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS bybit_sl_order_id VARCHAR(100);

ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS bybit_tp_order_id VARCHAR(100);

-- Флаг реальной торговли
ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS is_real_trading BOOLEAN DEFAULT false;

-- Плечо позиции
ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS leverage INTEGER DEFAULT 1;

-- Максимальный PnL (для trailing stop)
ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS max_pnl_percent DECIMAL(10,4);

-- Флаг активации trailing stop
ALTER TABLE positions 
ADD COLUMN IF NOT EXISTS trailing_activated BOOLEAN DEFAULT false;

-- ===============================================
-- ИНДЕКСЫ
-- ===============================================

CREATE INDEX IF NOT EXISTS idx_positions_user_status 
ON positions(user_id, status);

CREATE INDEX IF NOT EXISTS idx_positions_symbol 
ON positions(symbol);

CREATE INDEX IF NOT EXISTS idx_positions_created 
ON positions(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_settings_user 
ON trading_settings(user_id);

-- ===============================================
-- ЗНАЧЕНИЯ ПО УМОЛЧАНИЮ ДЛЯ СУЩЕСТВУЮЩИХ ЗАПИСЕЙ
-- ===============================================

UPDATE trading_settings SET work_mode = 'signals' WHERE work_mode IS NULL;
UPDATE trading_settings SET execution_mode = 'virtual' WHERE execution_mode IS NULL;
UPDATE trading_settings SET leverage = 1 WHERE leverage IS NULL;
UPDATE trading_settings SET take_profit_multiplier = 2.0 WHERE take_profit_multiplier IS NULL;
UPDATE trading_settings SET stop_loss_atr_multiplier = 1.5 WHERE stop_loss_atr_multiplier IS NULL;
UPDATE trading_settings SET trailing_stop_enabled = false WHERE trailing_stop_enabled IS NULL;
UPDATE trading_settings SET trailing_stop_percent = 1.5 WHERE trailing_stop_percent IS NULL;
UPDATE trading_settings SET notification_min_score = 60 WHERE notification_min_score IS NULL;
UPDATE trading_settings SET notification_min_confidence = 0.70 WHERE notification_min_confidence IS NULL;

-- Done
SELECT 'Migration 003_settings_extended completed successfully' AS status;
