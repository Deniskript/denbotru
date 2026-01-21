-- =============================================
-- SEED DEMO DATA FOR CRYPTO AI TRADER
-- =============================================

-- 1. Создаём демо пользователя
INSERT INTO users (telegram_id, username, first_name, last_name, is_premium, premium_until, analyses_today, created_at)
VALUES (999999999, 'demo_user', 'Demo', 'User', true, CURRENT_DATE + INTERVAL '30 days', 0, NOW())
ON CONFLICT (telegram_id) DO UPDATE SET
    is_premium = true,
    premium_until = CURRENT_DATE + INTERVAL '30 days';

-- Получаем ID пользователя
DO $$
DECLARE
    demo_user_id INTEGER;
BEGIN
    SELECT id INTO demo_user_id FROM users WHERE telegram_id = 999999999;
    
    -- 2. Создаём торговые настройки
    INSERT INTO trading_settings (user_id, trading_mode, symbols, is_active, max_positions, risk_per_trade, notifications_enabled, created_at)
    VALUES (demo_user_id, 'SWING', ARRAY['BTC', 'ETH', 'SOL', 'BNB'], true, 5, 2.0, true, NOW())
    ON CONFLICT (user_id) DO UPDATE SET
        is_active = true,
        symbols = ARRAY['BTC', 'ETH', 'SOL', 'BNB'];
    
    -- 3. Очищаем старые демо данные
    DELETE FROM positions WHERE user_id = demo_user_id;
    DELETE FROM trades WHERE user_id = demo_user_id;
    DELETE FROM daily_stats WHERE user_id = demo_user_id;
    
    -- 4. Создаём торговые сигналы
    INSERT INTO trade_signals (symbol, direction, score, confidence, strength, entry_price, stop_loss, take_profit, risk_percent, trading_mode, trigger_type, is_urgent, is_executed, created_at)
    VALUES 
        ('BTC', 'LONG', 72.5, 0.85, 'STRONG', 67432.50, 65800.00, 71500.00, 2.0, 'SWING', 'SCHEDULED', false, true, NOW() - INTERVAL '2 hours'),
        ('ETH', 'LONG', 58.3, 0.72, 'MODERATE', 3245.80, 3100.00, 3550.00, 2.0, 'SWING', 'SCHEDULED', false, true, NOW() - INTERVAL '4 hours'),
        ('SOL', 'LONG', 65.8, 0.78, 'STRONG', 98.50, 92.00, 115.00, 2.0, 'SWING', 'NEWS_TRIGGER', true, true, NOW() - INTERVAL '1 hour'),
        ('BNB', 'SHORT', -45.2, 0.68, 'MODERATE', 715.30, 735.00, 680.00, 2.0, 'SWING', 'FUNDING_EXTREME', false, false, NOW() - INTERVAL '30 minutes'),
        ('XRP', 'LONG', 42.1, 0.55, 'WEAK', 2.45, 2.30, 2.75, 1.5, 'SWING', 'SCHEDULED', false, false, NOW() - INTERVAL '15 minutes');
    
    -- 5. Создаём открытые позиции
    INSERT INTO positions (user_id, symbol, direction, entry_price, current_price, stop_loss, take_profit, size_usd, leverage, pnl, pnl_percent, status, entry_reason, trading_mode, opened_at)
    VALUES 
        (demo_user_id, 'BTC', 'LONG', 66500.00, 67850.00, 64800.00, 72000.00, 500.00, 1, 101.50, 2.03, 'OPEN', 'Strong bullish signal from Technical + Whale modules', 'SWING', NOW() - INTERVAL '6 hours'),
        (demo_user_id, 'SOL', 'LONG', 95.20, 102.80, 88.00, 120.00, 300.00, 1, 23.95, 7.98, 'OPEN', 'Breaking news: Major partnership announced', 'SWING', NOW() - INTERVAL '3 hours'),
        (demo_user_id, 'ETH', 'LONG', 3180.00, 3265.50, 3050.00, 3500.00, 400.00, 1, 10.75, 2.69, 'OPEN', 'RSI oversold + positive funding', 'SWING', NOW() - INTERVAL '8 hours');
    
    -- 6. Создаём закрытые сделки (история)
    INSERT INTO trades (user_id, symbol, direction, entry_price, exit_price, stop_loss, take_profit, size_usd, leverage, pnl, pnl_percent, is_winner, exit_type, entry_reason, exit_reason, trading_mode, opened_at, closed_at, duration_minutes)
    VALUES 
        (demo_user_id, 'BTC', 'LONG', 64200.00, 67100.00, 62500.00, 68000.00, 500.00, 1, 225.70, 4.52, true, 'TAKE_PROFIT', 'Bullish divergence on RSI', 'Price reached take profit level', 'SWING', NOW() - INTERVAL '2 days', NOW() - INTERVAL '1 day', 1440),
        (demo_user_id, 'ETH', 'SHORT', 3350.00, 3180.00, 3450.00, 3100.00, 300.00, 1, 152.24, 5.07, true, 'TAKE_PROFIT', 'Overbought on H4', 'Target reached', 'SWING', NOW() - INTERVAL '3 days', NOW() - INTERVAL '2 days', 1200),
        (demo_user_id, 'SOL', 'LONG', 88.50, 82.30, 85.00, 100.00, 200.00, 1, -14.01, -7.01, false, 'STOP_LOSS', 'Trend following', 'Stop loss triggered', 'SWING', NOW() - INTERVAL '4 days', NOW() - INTERVAL '3 days', 480),
        (demo_user_id, 'BNB', 'LONG', 680.00, 715.50, 650.00, 750.00, 250.00, 1, 13.05, 5.22, true, 'MANUAL', 'Support bounce', 'Manual close - taking profits', 'SWING', NOW() - INTERVAL '5 days', NOW() - INTERVAL '4 days', 720),
        (demo_user_id, 'XRP', 'LONG', 2.20, 2.48, 2.05, 2.60, 150.00, 1, 19.09, 12.73, true, 'TAKE_PROFIT', 'Breakout pattern', 'TP hit', 'SWING', NOW() - INTERVAL '6 days', NOW() - INTERVAL '5 days', 600),
        (demo_user_id, 'BTC', 'SHORT', 68500.00, 66200.00, 70000.00, 64000.00, 400.00, 1, 134.16, 3.35, true, 'MANUAL', 'Double top', 'Manual exit', 'SWING', NOW() - INTERVAL '7 days', NOW() - INTERVAL '6 days', 960),
        (demo_user_id, 'ETH', 'LONG', 3050.00, 2980.00, 2950.00, 3300.00, 350.00, 1, -8.03, -2.30, false, 'STOP_LOSS', 'Oversold bounce', 'SL triggered', 'SWING', NOW() - INTERVAL '8 days', NOW() - INTERVAL '7 days', 240),
        (demo_user_id, 'DOGE', 'LONG', 0.082, 0.095, 0.075, 0.110, 100.00, 1, 15.85, 15.85, true, 'MANUAL', 'Meme momentum', 'Partial profits', 'SCALPING', NOW() - INTERVAL '9 days', NOW() - INTERVAL '8 days', 180);
    
    -- 7. Создаём дневную статистику
    INSERT INTO daily_stats (user_id, date, total_trades, winning_trades, losing_trades, total_pnl, win_rate, best_trade_pnl, worst_trade_pnl)
    VALUES 
        (demo_user_id, CURRENT_DATE, 2, 2, 0, 125.45, 100.0, 101.50, 23.95),
        (demo_user_id, CURRENT_DATE - INTERVAL '1 day', 3, 2, 1, 195.30, 66.7, 225.70, -14.01),
        (demo_user_id, CURRENT_DATE - INTERVAL '2 days', 2, 2, 0, 165.29, 100.0, 152.24, 13.05),
        (demo_user_id, CURRENT_DATE - INTERVAL '3 days', 1, 0, 1, -14.01, 0.0, 0, -14.01),
        (demo_user_id, CURRENT_DATE - INTERVAL '4 days', 2, 2, 0, 32.14, 100.0, 19.09, 13.05),
        (demo_user_id, CURRENT_DATE - INTERVAL '5 days', 1, 1, 0, 19.09, 100.0, 19.09, 19.09),
        (demo_user_id, CURRENT_DATE - INTERVAL '6 days', 2, 1, 1, 126.13, 50.0, 134.16, -8.03)
    ON CONFLICT (user_id, date) DO UPDATE SET
        total_trades = EXCLUDED.total_trades,
        winning_trades = EXCLUDED.winning_trades,
        total_pnl = EXCLUDED.total_pnl,
        win_rate = EXCLUDED.win_rate;

END $$;

-- 8. Проверка
SELECT 'Users:' as table_name, COUNT(*) as count FROM users
UNION ALL
SELECT 'Signals:', COUNT(*) FROM trade_signals
UNION ALL
SELECT 'Positions:', COUNT(*) FROM positions
UNION ALL
SELECT 'Trades:', COUNT(*) FROM trades
UNION ALL
SELECT 'Daily Stats:', COUNT(*) FROM daily_stats
UNION ALL
SELECT 'Settings:', COUNT(*) FROM trading_settings;

SELECT '✅ Demo data seeded successfully!' as status;
