// ============================================
// CRYPTO AI TRADER - TELEGRAM MINI APP v2.0
// ============================================

// ==================== КОНФИГУРАЦИЯ ====================
const API_BASE = 'https://api.cryptoden.ru';
const COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'DOGE', 'AVAX', 'ADA', 'LINK'];

// ==================== СОСТОЯНИЕ ====================
let currentPage = 'home';
let userData = null;
let settings = null;
let positions = [];
let statsData = null;
let lastSignal = null;
let currentAnalysis = null;
let analysisProgress = null;
let isLoading = true;
let isSaving = false;
let tradingStatus = { 
    is_running: false, 
    work_mode: 'signals',
    trading_style: 'SWING',
    symbols: ['BTC', 'ETH', 'SOL'],
    open_positions: 0,
    today_pnl: 0,
    win_rate: 0
};

// Accordion states
let openAccordions = {};

// Settings form state (local changes before save)
let settingsForm = null;

// ==================== TELEGRAM WEBAPP ====================
const tg = window.Telegram?.WebApp;

function initTelegram() {
    if (!tg) {
        console.warn('Telegram WebApp not available');
        return null;
    }
    
    tg.ready();
    tg.expand();
    tg.setHeaderColor('#0a0a1a');
    tg.setBackgroundColor('#0a0a1a');
    tg.enableClosingConfirmation();
    
    return tg;
}

function getTelegramUser() {
    if (!tg) return { id: 0, first_name: 'Demo', username: 'demo' };
    
    let user = null;
    
    if (tg.initDataUnsafe?.user) {
        user = tg.initDataUnsafe.user;
    }
    
    if (!user && tg.initData) {
        try {
            const params = new URLSearchParams(tg.initData);
            const userStr = params.get('user');
            if (userStr) {
                user = JSON.parse(decodeURIComponent(userStr));
            }
        } catch (e) {
            console.error('Parse initData error:', e);
        }
    }
    
    return user || { id: 0, first_name: 'Пользователь', username: 'user' };
}

function getInitData() {
    return tg?.initData || '';
}

// ==================== API КЛИЕНТ ====================
function withTimeout(promise, ms = 5000) {
    return Promise.race([
        promise,
        new Promise((_, reject) => 
            setTimeout(() => reject(new Error('Timeout')), ms)
        )
    ]);
}

async function apiRequest(endpoint, options = {}, timeout = 10000) {
    const initData = getInitData() || 'demo';
    
    const headers = {
        'Content-Type': 'application/json',
        'X-Telegram-Init-Data': initData
    };
    
    try {
        const response = await withTimeout(
            fetch(`${API_BASE}${endpoint}`, {
                ...options,
                headers: { ...headers, ...options.headers }
            }),
            timeout
        );
        
        if (!response.ok) {
            const errorText = await response.text();
            console.error('API Error:', response.status, errorText);
            throw new Error(`API Error: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API Request failed:', error);
        throw error;
    }
}

async function apiRequestLong(endpoint, options = {}) {
    // 2 minutes timeout for AI analysis
    return apiRequest(endpoint, options, 120000);
}

// ==================== ЗАГРУЗКА ДАННЫХ ====================
async function loadUserData() {
    try {
        const user = getTelegramUser();
        userData = {
            ...user,
            subscription: { type: 'free', name: 'Free' },
            stats: { total_trades: 0, win_rate: 0, total_pnl: 0 }
        };
        
        try {
            const profile = await apiRequest('/api/user/me');
            userData = { ...userData, ...profile };
        } catch (e) {
            console.warn('Could not load profile from API');
        }
        
    } catch (error) {
        console.error('Load user data error:', error);
    }
}

async function loadSettings() {
    try {
        settings = await apiRequest('/api/settings');
        settingsForm = { ...settings };
    } catch (error) {
        console.error('Load settings error:', error);
        settings = getDefaultSettings();
        settingsForm = { ...settings };
    }
}

function getDefaultSettings() {
    return {
        work_mode: 'signals',
        trading_style: 'SWING',
        is_active: false,
        symbols: ['BTC', 'ETH', 'SOL'],
        risk_per_trade: 2.0,
        max_daily_loss: 5.0,
        max_positions: 5,
        max_trades_per_session: 10,
        take_profit_multiplier: 2.0,
        stop_loss_atr_multiplier: 1.5,
        trailing_stop_enabled: false,
        trailing_stop_percent: 1.5,
        execution_mode: 'virtual',
        leverage: 1,
        bybit_connected: false,
        bybit_balance: 0,
        bybit_testnet: true,
        notifications_enabled: true,
        notification_min_score: 60,
        notification_min_confidence: 0.70,
        notify_new_signals: true,
        notify_position_open: true,
        notify_position_close: true,
        notify_stop_loss: true,
        notify_take_profit: true
    };
}

async function loadPositions() {
    try {
        const data = await apiRequest('/api/positions/open');
        positions = data.positions || [];
    } catch (error) {
        console.error('Load positions error:', error);
        positions = [];
    }
}

async function loadStats(period = 'day') {
    try {
        statsData = await apiRequest(`/api/stats?period=${period}`);
    } catch (error) {
        console.error('Load stats error:', error);
        statsData = null;
    }
}

async function loadTradingStatus() {
    try {
        tradingStatus = await apiRequest('/api/settings/trading-status');
    } catch (error) {
        console.error('Load trading status error:', error);
    }
}

async function loadLastSignal() {
    try {
        const data = await apiRequest('/api/signals?limit=1');
        if (data.signals && data.signals.length > 0) {
            lastSignal = data.signals[0];
        }
    } catch (e) {
        console.warn('Could not load last signal');
    }
}

async function loadAllData() {
    isLoading = true;
    render();
    
    try {
        await Promise.allSettled([
            loadUserData(),
            loadSettings(),
            loadPositions(),
            loadStats('day'),
            loadTradingStatus(),
            loadLastSignal()
        ]);
    } catch (e) {
        console.error('loadAllData error:', e);
    } finally {
        isLoading = false;
        render();
    }
}

// ==================== СОХРАНЕНИЕ ДАННЫХ ====================
async function saveSettings() {
    if (isSaving) return;
    isSaving = true;
    
    try {
        await apiRequest('/api/settings', {
            method: 'PUT',
            body: JSON.stringify(settingsForm)
        });
        
        settings = { ...settingsForm };
        showToast('Настройки сохранены', 'success');
        haptic('success');
    } catch (error) {
        showToast('Ошибка сохранения', 'error');
        haptic('error');
    } finally {
        isSaving = false;
        render();
    }
}

async function checkBybitConnection() {
    const apiKey = document.getElementById('bybit-api-key')?.value;
    const apiSecret = document.getElementById('bybit-api-secret')?.value;
    const testnet = settingsForm.bybit_testnet;
    
    if (!apiKey || !apiSecret) {
        showToast('Введите API ключи', 'error');
        return;
    }
    
    showToast('Проверяем подключение...', 'info');
    
    try {
        const result = await apiRequest('/api/settings/check-bybit', {
            method: 'POST',
            body: JSON.stringify({ api_key: apiKey, api_secret: apiSecret, testnet })
        });
        
        if (result.connected) {
            settingsForm.bybit_connected = true;
            settingsForm.bybit_balance = result.balance;
            showToast(`Подключено! Баланс: $${result.balance.toFixed(2)}`, 'success');
            haptic('success');
        } else {
            showToast(result.message || 'Ошибка подключения', 'error');
            haptic('error');
        }
        render();
    } catch (error) {
        showToast('Ошибка проверки API', 'error');
    }
}

async function addManualPosition() {
    const symbol = document.getElementById('manual-symbol')?.value;
    const direction = document.getElementById('manual-direction')?.value;
    const entryPrice = parseFloat(document.getElementById('manual-entry-price')?.value);
    const sizeUsd = parseFloat(document.getElementById('manual-size-usd')?.value);
    
    if (!symbol || !direction || !entryPrice || !sizeUsd) {
        showToast('Заполните все поля', 'error');
        return;
    }
    
    try {
        const result = await apiRequest('/api/settings/manual-position', {
            method: 'POST',
            body: JSON.stringify({ symbol, direction, entry_price: entryPrice, size_usd: sizeUsd })
        });
        
        if (result.success) {
            showToast(`Позиция добавлена: ${symbol} ${direction}`, 'success');
            haptic('success');
            await loadPositions();
            render();
        }
    } catch (error) {
        showToast('Ошибка добавления позиции', 'error');
    }
}

// ==================== НАВИГАЦИЯ ====================
function navigate(page) {
    currentPage = page;
    render();
    haptic('light');
    window.scrollTo(0, 0);
}

// ==================== УТИЛИТЫ ====================
function getGreeting() {
    const hour = new Date().getHours();
    if (hour >= 5 && hour < 12) return { text: 'Доброе утро', emoji: '☀️' };
    if (hour >= 12 && hour < 18) return { text: 'Добрый день', emoji: '🌤' };
    if (hour >= 18 && hour < 23) return { text: 'Добрый вечер', emoji: '🌙' };
    return { text: 'Доброй ночи', emoji: '✨' };
}

function formatNumber(num, decimals = 2) {
    if (num === undefined || num === null) return '0';
    return Number(num).toLocaleString('ru-RU', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
    });
}

function formatPercent(num) {
    if (num === undefined || num === null) return '0%';
    const sign = num >= 0 ? '+' : '';
    return `${sign}${num.toFixed(2)}%`;
}

function formatDate(dateString) {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleDateString('ru-RU', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function getTimeAgo(dateString) {
    if (!dateString) return '';
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    
    if (diffMins < 1) return 'только что';
    if (diffMins < 60) return `${diffMins} мин назад`;
    
    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours} ч назад`;
    
    return formatDate(dateString);
}

function getCoinIcon(symbol) {
    const icons = {
        'BTC': '₿', 'ETH': 'Ξ', 'SOL': '◎', 'BNB': '🔶',
        'XRP': '✕', 'ADA': '🔷', 'DOGE': '🐕', 'AVAX': '🔺',
        'LINK': '⬡', 'MATIC': '🟣'
    };
    return icons[symbol] || '🪙';
}

function getSubscriptionEmoji(type) {
    const emojis = { free: '🆓', basic: '⭐', premium: '👑' };
    return emojis[type] || '🆓';
}

function haptic(type = 'light') {
    if (tg?.HapticFeedback) {
        if (type === 'success') {
            tg.HapticFeedback.notificationOccurred('success');
        } else if (type === 'error') {
            tg.HapticFeedback.notificationOccurred('error');
        } else {
            tg.HapticFeedback.impactOccurred(type);
        }
    }
}

function showToast(message, type = 'info') {
    const existing = document.querySelector('.toast');
    if (existing) existing.remove();
    
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
        <span class="toast-icon">${type === 'success' ? '✅' : type === 'error' ? '❌' : 'ℹ️'}</span>
        <span class="toast-message">${message}</span>
    `;
    document.body.appendChild(toast);
    
    setTimeout(() => toast.classList.add('show'), 10);
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// ==================== КОМПОНЕНТЫ ====================
function renderParticles() {
    return `
        <div class="particles">
            ${Array(8).fill(0).map(() => `<div class="particle"></div>`).join('')}
        </div>
    `;
}

function renderHeader() {
    const user = getTelegramUser();
    const greeting = getGreeting();
    
    return `
        <header class="header">
            <div class="header-left">
                <div class="avatar-wrapper">
                    ${user.photo_url 
                        ? `<img src="${user.photo_url}" alt="Avatar" class="avatar">`
                        : `<div class="avatar-placeholder">👤</div>`
                    }
                </div>
                <div class="header-info">
                    <div class="greeting">${greeting.emoji} ${greeting.text}, ${user.first_name}!</div>
                    <div class="username">@${user.username || 'user'}</div>
                </div>
            </div>
            <div class="header-right">
                <div class="subscription-badge ${userData?.subscription?.type || 'free'}">
                    ${getSubscriptionEmoji(userData?.subscription?.type)} ${userData?.subscription?.name || 'Free'}
                </div>
            </div>
        </header>
    `;
}

function renderPageHeader(title, showBack = true) {
    return `
        <div class="page-header">
            ${showBack ? `<button class="back-btn" onclick="navigate('home')">‹</button>` : ''}
            <h1>${title}</h1>
        </div>
    `;
}

// ==================== HOME PAGE ====================
function renderHomePage() {
    const isRunning = tradingStatus.is_running;
    const workMode = settings?.work_mode || 'signals';
    
    return `
        <div class="page home-page">
            ${renderParticles()}
            <div class="content">
                ${renderHeader()}
                ${renderWorkModeCard()}
                ${renderQuickStats()}
                ${renderMainMenu()}
                ${renderLastSignalCard()}
            </div>
        </div>
    `;
}

function renderWorkModeCard() {
    const isRunning = tradingStatus.is_running;
    const workMode = settings?.work_mode || 'signals';
    const style = settings?.trading_style || 'SWING';
    const symbols = settings?.symbols || ['BTC', 'ETH', 'SOL'];
    
    return `
        <div class="card work-mode-card">
            <div class="work-mode-title">🤖 РЕЖИМ РАБОТЫ</div>
            
            <div class="work-mode-selector">
                <button class="work-mode-btn ${workMode === 'signals' ? 'active signals' : ''}" 
                        onclick="handleWorkModeChange('signals')">
                    <div class="work-mode-icon">📡</div>
                    <div class="work-mode-name">Сигналы</div>
                    <div class="work-mode-desc">Только уведомления</div>
                </button>
                <button class="work-mode-btn ${workMode === 'auto_trading' ? 'active auto' : ''}" 
                        onclick="handleWorkModeChange('auto_trading')">
                    <div class="work-mode-icon">🤖</div>
                    <div class="work-mode-name">Авто</div>
                    <div class="work-mode-desc">Торговля через Bybit</div>
                </button>
            </div>
            
            <div class="status-row">
                <div class="status-indicator">
                    <div class="status-dot ${isRunning ? 'running' : 'stopped'}"></div>
                    <span class="status-text ${isRunning ? 'running' : ''}">${isRunning ? 'РАБОТАЕТ' : 'ОСТАНОВЛЕН'}</span>
                </div>
                <div class="status-info">${style} | ${symbols.join(', ')}</div>
            </div>
            
            <button class="btn-start-stop ${isRunning ? 'running' : ''}" onclick="handleStartStop()">
                ${isRunning ? '⏹ ОСТАНОВИТЬ' : '🚀 ЗАПУСТИТЬ'}
            </button>
        </div>
    `;
}

function renderQuickStats() {
    const todayPnl = tradingStatus.today_pnl || 0;
    const winRate = tradingStatus.win_rate || 0;
    const openCount = tradingStatus.open_positions || 0;
    const trades = tradingStatus.today_trades || 0;
    
    return `
        <div class="quick-stats card">
            <div class="stat-item">
                <div class="stat-value ${todayPnl >= 0 ? 'positive' : 'negative'}">
                    ${todayPnl >= 0 ? '+' : ''}$${Math.abs(todayPnl).toFixed(0)}
                </div>
                <div class="stat-label">Сегодня</div>
            </div>
            <div class="stat-divider"></div>
            <div class="stat-item">
                <div class="stat-value">${winRate.toFixed(0)}%</div>
                <div class="stat-label">Win Rate</div>
            </div>
            <div class="stat-divider"></div>
            <div class="stat-item">
                <div class="stat-value">${trades}</div>
                <div class="stat-label">Сделок</div>
            </div>
        </div>
    `;
}

function renderMainMenu() {
    return `
        <div class="main-menu">
            <div class="menu-row">
                <button class="menu-btn trading" onclick="navigate('trading')">
                    <div class="menu-icon">📈</div>
                    <div class="menu-text">
                        <div class="menu-title">Торговля</div>
                        <div class="menu-subtitle">Позиции и сигналы</div>
                    </div>
                    <div class="menu-arrow">›</div>
                </button>
            </div>
            <div class="menu-row">
                <button class="menu-btn stats" onclick="navigate('stats')">
                    <div class="menu-icon">📊</div>
                    <div class="menu-text">
                        <div class="menu-title">Статистика</div>
                        <div class="menu-subtitle">Анализ результатов</div>
                    </div>
                    <div class="menu-arrow">›</div>
                </button>
            </div>
            <div class="menu-grid">
                <button class="menu-btn-small analysis" onclick="navigate('analysis')">
                    <div class="menu-icon-small">🔍</div>
                    <div class="menu-title-small">AI Анализ</div>
                </button>
                <button class="menu-btn-small" onclick="navigate('settings')">
                    <div class="menu-icon-small">⚙️</div>
                    <div class="menu-title-small">Настройки</div>
                </button>
            </div>
            <div class="menu-grid" style="margin-top: 12px;">
                <button class="menu-btn-small profile" onclick="navigate('profile')">
                    <div class="menu-icon-small">👤</div>
                    <div class="menu-title-small">Профиль</div>
                </button>
            </div>
        </div>
    `;
}

function renderLastSignalCard() {
    if (lastSignal) {
        const timeAgo = getTimeAgo(lastSignal.created_at);
        const isLong = lastSignal.direction === 'LONG';
        const scorePercent = Math.min(Math.abs(lastSignal.score) + 50, 100);
        
        return `
            <div class="last-signal card">
                <div class="signal-header">
                    <span class="signal-label">📡 Последний сигнал</span>
                    <span class="signal-time">${timeAgo}</span>
                </div>
                <div class="signal-content">
                    <div class="signal-coin">
                        <span class="coin-icon">${getCoinIcon(lastSignal.symbol)}</span>
                        <span class="coin-name">${lastSignal.symbol}</span>
                    </div>
                    <div class="signal-direction ${isLong ? 'long' : 'short'}">${lastSignal.direction}</div>
                    <div class="signal-score">
                        <span class="score-value">${lastSignal.score >= 0 ? '+' : ''}${lastSignal.score.toFixed(0)}</span>
                        <span class="score-bar">
                            <span class="score-fill" style="width: ${scorePercent}%"></span>
                        </span>
                    </div>
                </div>
            </div>
        `;
    }
    
    return `
        <div class="last-signal card">
            <div class="signal-header">
                <span class="signal-label">📡 Сигналы</span>
            </div>
            <div class="signal-content">
                <div class="empty-signal">Ожидание сигналов...</div>
            </div>
        </div>
    `;
}

// ==================== SETTINGS PAGE ====================
function renderSettingsPage() {
    if (!settingsForm) settingsForm = { ...settings } || getDefaultSettings();
    
    return `
        <div class="page settings-page">
            ${renderParticles()}
            <div class="content">
                ${renderPageHeader('⚙️ Настройки')}
                
                ${renderWorkModeSettings()}
                ${renderTradingStyleSettings()}
                ${renderRiskSettings()}
                ${renderTargetSettings()}
                ${renderCoinsSettings()}
                ${renderExecutionSettings()}
                ${renderManualPositionForm()}
                ${renderNotificationSettings()}
                ${renderBybitApiSettings()}
                
            </div>
            
            <div class="save-btn-container">
                <button class="btn-save" onclick="handleSaveSettings()" ${isSaving ? 'disabled' : ''}>
                    ${isSaving ? '⏳ Сохранение...' : '💾 Сохранить настройки'}
                </button>
            </div>
        </div>
    `;
}

function renderWorkModeSettings() {
    const mode = settingsForm.work_mode || 'signals';
    
    return `
        <div class="settings-section">
            <div class="settings-section-title">🎯 Режим работы</div>
            <div class="work-mode-selector">
                <button class="work-mode-btn ${mode === 'signals' ? 'active signals' : ''}" 
                        onclick="handleSettingChange('work_mode', 'signals')">
                    <div class="work-mode-icon">📡</div>
                    <div class="work-mode-name">Сигналы</div>
                    <div class="work-mode-desc">Только уведомления</div>
                </button>
                <button class="work-mode-btn ${mode === 'auto_trading' ? 'active auto' : ''}" 
                        onclick="handleSettingChange('work_mode', 'auto_trading')">
                    <div class="work-mode-icon">🤖</div>
                    <div class="work-mode-name">Авто торговля</div>
                    <div class="work-mode-desc">Торговля через Bybit API</div>
                </button>
            </div>
        </div>
    `;
}

function renderTradingStyleSettings() {
    const style = settingsForm.trading_style || 'SWING';
    
    return `
        <div class="settings-section">
            <div class="settings-section-title">📊 Стиль торговли</div>
            <div class="trading-style-selector">
                <button class="style-btn ${style === 'SCALPING' ? 'active' : ''}" 
                        onclick="handleSettingChange('trading_style', 'SCALPING')">
                    <div class="style-name">Scalping</div>
                    <div class="style-info">TP: 1-2% | SL: 0.5-1%</div>
                </button>
                <button class="style-btn ${style === 'SWING' ? 'active' : ''}" 
                        onclick="handleSettingChange('trading_style', 'SWING')">
                    <div class="style-name">Swing</div>
                    <div class="style-info">TP: 3-5% | SL: 1-2%</div>
                </button>
                <button class="style-btn ${style === 'HOLD' ? 'active' : ''}" 
                        onclick="handleSettingChange('trading_style', 'HOLD')">
                    <div class="style-name">Hold</div>
                    <div class="style-info">TP: 10%+ | SL: 3-5%</div>
                </button>
            </div>
        </div>
    `;
}

function renderRiskSettings() {
    return `
        <div class="settings-section">
            <div class="settings-section-title">💰 Риск-менеджмент</div>
            
            ${renderSlider('risk_per_trade', 'Риск на сделку', settingsForm.risk_per_trade, 0.5, 5, 0.5, '%')}
            ${renderSlider('max_daily_loss', 'Макс. убыток за день', settingsForm.max_daily_loss, 1, 10, 0.5, '%')}
            ${renderSlider('max_positions', 'Макс. открытых позиций', settingsForm.max_positions, 1, 10, 1, '')}
            ${renderSlider('max_trades_per_session', 'Макс. сделок за сессию', settingsForm.max_trades_per_session, 1, 30, 1, '')}
        </div>
    `;
}

function renderTargetSettings() {
    return `
        <div class="settings-section">
            <div class="settings-section-title">🎯 Цели и стопы</div>
            
            ${renderSlider('take_profit_multiplier', 'Take Profit (множитель от SL)', settingsForm.take_profit_multiplier, 1.0, 5.0, 0.5, 'x')}
            ${renderSlider('stop_loss_atr_multiplier', 'Stop Loss (от ATR)', settingsForm.stop_loss_atr_multiplier, 0.5, 3.0, 0.5, ' ATR')}
            
            ${renderToggle('trailing_stop_enabled', 'Trailing Stop', settingsForm.trailing_stop_enabled)}
            
            ${settingsForm.trailing_stop_enabled ? 
                renderSlider('trailing_stop_percent', 'Trailing Stop процент', settingsForm.trailing_stop_percent, 0.5, 5, 0.5, '%') 
                : ''
            }
        </div>
    `;
}

function renderCoinsSettings() {
    const selectedCoins = settingsForm.symbols || [];
    
    return `
        <div class="settings-section">
            <div class="settings-section-title">🪙 Монеты для торговли</div>
            <div class="checkbox-grid">
                ${COINS.map(coin => `
                    <div class="checkbox-item ${selectedCoins.includes(coin) ? 'checked' : ''}" 
                         onclick="handleCoinToggle('${coin}')">
                        <span class="check-icon">${selectedCoins.includes(coin) ? '✓' : ''}</span>
                        <span>${coin}</span>
                    </div>
                `).join('')}
            </div>
        </div>
    `;
}

function renderExecutionSettings() {
    const mode = settingsForm.execution_mode || 'virtual';
    
    return `
        <div class="settings-section">
            <div class="settings-section-title">⚡ Параметры торговли</div>
            
            <div class="radio-group">
                <div class="radio-option ${mode === 'virtual' ? 'selected' : ''}" 
                     onclick="handleSettingChange('execution_mode', 'virtual')">
                    <div class="radio-circle"></div>
                    <div class="radio-text">Виртуальный (симуляция)</div>
                </div>
                <div class="radio-option ${mode === 'real' ? 'selected' : ''}" 
                     onclick="handleSettingChange('execution_mode', 'real')">
                    <div class="radio-circle"></div>
                    <div class="radio-text">Реальный (Bybit API)</div>
                </div>
            </div>
            
            ${mode === 'real' ? 
                renderSlider('leverage', 'Плечо', settingsForm.leverage, 1, 20, 1, 'x')
                : ''
            }
        </div>
    `;
}

function renderManualPositionForm() {
    return `
        <div class="settings-section">
            <div class="settings-section-title">📝 Ручной ввод позиции</div>
            <p style="font-size: 12px; color: var(--text-muted); margin-bottom: 12px;">
                Если вы уже в сделке и хотите отслеживать её в боте
            </p>
            
            <div class="form-row">
                <div class="form-group">
                    <label class="form-label">Монета</label>
                    <select id="manual-symbol" class="form-select">
                        ${COINS.map(c => `<option value="${c}">${c}</option>`).join('')}
                    </select>
                </div>
                <div class="form-group">
                    <label class="form-label">Направление</label>
                    <select id="manual-direction" class="form-select">
                        <option value="LONG">LONG</option>
                        <option value="SHORT">SHORT</option>
                    </select>
                </div>
            </div>
            <div class="form-row">
                <div class="form-group">
                    <label class="form-label">Цена входа ($)</label>
                    <input type="number" id="manual-entry-price" class="form-input" placeholder="0.00" step="0.01">
                </div>
                <div class="form-group">
                    <label class="form-label">Размер (USD)</label>
                    <input type="number" id="manual-size-usd" class="form-input" placeholder="100" step="1">
                </div>
            </div>
            
            <button class="btn-secondary" onclick="addManualPosition()">
                ➕ Добавить позицию
            </button>
        </div>
    `;
}

function renderNotificationSettings() {
    return `
        <div class="settings-section">
            <div class="settings-section-title">🔔 Уведомления</div>
            
            ${renderSlider('notification_min_score', 'Мин. Score для уведомления', settingsForm.notification_min_score, 30, 100, 5, '')}
            ${renderSlider('notification_min_confidence', 'Мин. Confidence', settingsForm.notification_min_confidence * 100, 50, 95, 5, '%', true)}
            
            ${renderToggle('notify_new_signals', 'Новые сигналы', settingsForm.notify_new_signals)}
            ${renderToggle('notify_position_open', 'Открытие позиций', settingsForm.notify_position_open)}
            ${renderToggle('notify_position_close', 'Закрытие позиций', settingsForm.notify_position_close)}
            ${renderToggle('notify_stop_loss', 'Stop Loss', settingsForm.notify_stop_loss)}
            ${renderToggle('notify_take_profit', 'Take Profit', settingsForm.notify_take_profit)}
        </div>
    `;
}

function renderBybitApiSettings() {
    const connected = settingsForm.bybit_connected;
    const balance = settingsForm.bybit_balance || 0;
    const testnet = settingsForm.bybit_testnet;
    
    return `
        <div class="settings-section">
            <div class="settings-section-title">🔑 Bybit API (для авто-торговли)</div>
            
            <div class="form-group">
                <label class="form-label">API Key</label>
                <input type="password" id="bybit-api-key" class="form-input" placeholder="Введите API Key">
            </div>
            <div class="form-group">
                <label class="form-label">API Secret</label>
                <input type="password" id="bybit-api-secret" class="form-input" placeholder="Введите API Secret">
            </div>
            
            ${renderToggle('bybit_testnet', 'Тестовый режим (Testnet)', testnet)}
            
            <button class="btn-check-api" onclick="checkBybitConnection()">
                🔌 Проверить подключение
            </button>
            
            ${connected ? `
                <div class="api-status connected">
                    <span class="api-status-icon">✅</span>
                    <span class="api-status-text">Подключено | Баланс: $${balance.toFixed(2)}</span>
                </div>
            ` : ''}
        </div>
    `;
}

// ==================== UI КОМПОНЕНТЫ ====================
function renderSlider(id, label, value, min, max, step, unit = '', isPercent = false) {
    const displayValue = isPercent ? (value * 100).toFixed(0) : value;
    
    return `
        <div class="slider-container">
            <div class="slider-header">
                <span class="slider-label">${label}</span>
                <span class="slider-value">${displayValue}${unit}</span>
            </div>
            <div class="slider-wrapper">
                <input type="range" 
                       id="slider-${id}" 
                       min="${min}" 
                       max="${max}" 
                       step="${step}" 
                       value="${isPercent ? value * 100 : value}"
                       oninput="handleSliderChange('${id}', this.value, ${isPercent})">
            </div>
            <div class="slider-range">
                <span>${min}${unit}</span>
                <span>${max}${unit}</span>
            </div>
        </div>
    `;
}

function renderToggle(id, label, isOn) {
    return `
        <div class="toggle-container" onclick="handleToggleChange('${id}')">
            <span class="toggle-label">${label}</span>
            <div class="toggle-switch ${isOn ? 'on' : ''}">
                <div class="toggle-knob"></div>
            </div>
        </div>
    `;
}

// ==================== ANALYSIS PAGE ====================
function renderAnalysisPage() {
    return `
        <div class="page analysis-page">
            ${renderParticles()}
            <div class="content">
                ${renderPageHeader('🔍 AI Анализ')}
                
                ${renderCoinSelector()}
                
                <div id="analysis-result">
                    ${analysisProgress ? renderAnalysisLoading() : ''}
                    ${currentAnalysis && !analysisProgress ? renderAnalysisResult() : ''}
                    ${!analysisProgress && !currentAnalysis ? renderAnalysisPlaceholder() : ''}
                </div>
            </div>
        </div>
    `;
}

function renderCoinSelector() {
    return `
        <div class="coins-grid">
            ${COINS.map(coin => `
                <button class="coin-btn" onclick="handleAnalyze('${coin}')">
                    <span class="coin-icon">${getCoinIcon(coin)}</span>
                    <span class="coin-name">${coin}</span>
                </button>
            `).join('')}
        </div>
    `;
}

function renderAnalysisPlaceholder() {
    return `
        <div class="analysis-placeholder">
            <div class="placeholder-icon">🔮</div>
            <div class="placeholder-text">Выберите монету для анализа</div>
        </div>
    `;
}

function renderAnalysisLoading() {
    const p = analysisProgress || { percent: 0, step: 0, symbol: '' };
    const steps = [
        { name: 'Technical Analysis', done: p.step > 0 },
        { name: 'Market Data', done: p.step > 1 },
        { name: 'News Analysis', done: p.step > 2 },
        { name: 'Sentiment', done: p.step > 3 },
        { name: 'Whale Activity', done: p.step > 4 },
        { name: 'AI Reasoning', done: p.step > 5 }
    ];
    
    return `
        <div class="card analysis-progress">
            <div class="progress-title">⏳ Анализируем ${p.symbol}...</div>
            
            <div class="progress-bar-container">
                <div class="progress-bar-fill" style="width: ${p.percent}%"></div>
            </div>
            <div class="progress-percent">${p.percent}%</div>
            
            <div class="progress-steps">
                ${steps.map((s, i) => `
                    <div class="progress-step ${s.done ? 'done' : i === p.step ? 'current' : 'pending'}">
                        <span class="progress-step-icon">${s.done ? '✅' : i === p.step ? '⏳' : '⬜'}</span>
                        <span>${s.name}</span>
                    </div>
                `).join('')}
            </div>
            
            <div class="progress-time">Примерное время: ~25 сек</div>
        </div>
    `;
}

function renderAnalysisResult() {
    const data = currentAnalysis;
    if (!data) return renderAnalysisPlaceholder();
    
    const score = data.score || 0;
    const confidence = data.confidence || 0;
    const isPositive = score >= 0;
    const recommendation = getRecommendation(score);
    const recText = data.recommendation || recommendation.text;
    
    // Determine recommendation class from text
    let recClass = recommendation.class;
    if (recText && recText.includes('BUY')) recClass = recText.includes('STRONG') ? 'strong-buy' : 'buy';
    else if (recText && recText.includes('SELL')) recClass = recText.includes('STRONG') ? 'strong-sell' : 'sell';
    else if (recText && recText.includes('HOLD')) recClass = 'hold';
    
    return `
        <div class="card analysis-result-card">
            <div class="analysis-header">
                <div class="analysis-symbol">
                    <div class="coin-icon">${getCoinIcon(data.symbol)}</div>
                    <div>
                        <div class="analysis-symbol-name">${data.symbol}/USDT</div>
                        ${data.price ? `<div class="analysis-price">$${formatNumber(data.price)}</div>` : ''}
                    </div>
                </div>
                <div class="analysis-score-box">
                    <div class="analysis-score-value ${isPositive ? 'positive' : 'negative'}">
                        ${score >= 0 ? '+' : ''}${score.toFixed(0)}
                    </div>
                    <div class="analysis-confidence">${(confidence * 100).toFixed(0)}% уверенность</div>
                </div>
            </div>
            
            <div class="analysis-recommendation ${recClass}">
                📊 ${recText}
            </div>
            
            <div class="analysis-confidence">
                <div class="confidence-label">Уверенность</div>
                <div class="confidence-bar">
                    <div class="confidence-fill" style="width: ${confidence * 100}%"></div>
                </div>
                <div class="confidence-value">${(confidence * 100).toFixed(0)}%</div>
            </div>
            
            <div class="analysis-meta">
                <span>ℹ️ Уведомление при Score ≥ ${settings?.notification_min_score || 60}</span>
                <span>🕐 ${data.timestamp ? formatDate(data.timestamp) : formatDate(new Date())}</span>
            </div>
        </div>
        
        ${data.modules ? renderModulesSummary(data.modules) : ''}
        
        ${data.modules?.technical ? renderAccordionSection('technical', '📈', 'Технический анализ', renderTechnicalDetails(data.modules.technical)) : ''}
        ${data.modules?.market_data ? renderAccordionSection('market', '💹', 'Рыночные данные', renderMarketDetails(data.modules.market_data)) : ''}
        ${data.modules?.news ? renderAccordionSection('news', '📰', `Новости (${data.modules.news.data?.news_count || data.modules.news.news_count || 0})`, renderNewsDetails(data.modules.news)) : ''}
        ${data.modules?.sentiment ? renderAccordionSection('sentiment', '😱', 'Сентимент (Fear & Greed)', renderSentimentDetails(data.modules.sentiment)) : ''}
        ${data.modules?.whale ? renderAccordionSection('whale', '🐋', 'Активность китов', renderWhaleDetails(data.modules.whale)) : ''}
        ${data.ai_summary ? renderAccordionSection('ai', '🤖', 'AI Объяснение', renderAiExplanation(data.ai_summary)) : ''}
        
        <button class="btn-primary" onclick="handleAnalyze('${data.symbol}')" style="margin-top: 20px;">
            🔄 Обновить анализ
        </button>
    `;
}

function getRecommendation(score) {
    if (score >= 70) return { text: 'STRONG BUY', class: 'strong-buy' };
    if (score >= 40) return { text: 'BUY', class: 'buy' };
    if (score >= -40) return { text: 'HOLD', class: 'hold' };
    if (score >= -70) return { text: 'SELL', class: 'sell' };
    return { text: 'STRONG SELL', class: 'strong-sell' };
}

function renderModulesSummary(modules) {
    if (!modules) return '';
    
    const moduleList = [
        { key: 'technical', name: 'Technical', icon: '📈' },
        { key: 'market_data', name: 'Market', icon: '💹' },
        { key: 'news', name: 'News', icon: '📰' },
        { key: 'sentiment', name: 'Sentiment', icon: '😱' },
        { key: 'whale', name: 'Whale', icon: '🐋' }
    ];
    
    return `
        <div class="modules-summary">
            <div class="modules-summary-header">
                <span>📊 Модули анализа</span>
                <span>Нажмите для деталей ▼</span>
            </div>
            ${moduleList.map(m => {
                const mod = modules[m.key];
                if (!mod) return '';
                const signalType = mod.signal_type || 'neutral';
                const signalEmoji = signalType === 'bullish' ? '🟢' : signalType === 'bearish' ? '🔴' : '🟡';
                const score = parseFloat(mod.score) || 0;
                const confidence = parseFloat(mod.confidence) || 0;
                return `
                    <div class="module-summary-row">
                        <span class="module-name">${m.icon} ${m.name}</span>
                        <span class="module-signal">${signalEmoji}</span>
                        <span class="module-confidence">${(confidence * 100).toFixed(0)}%</span>
                        <span class="module-score ${score >= 0 ? 'positive' : 'negative'}">${score >= 0 ? '+' : ''}${score.toFixed(0)}</span>
                    </div>
                `;
            }).join('')}
        </div>
    `;
}

function renderAccordionSection(id, icon, title, content) {
    const isOpen = openAccordions[id];
    
    return `
        <div class="accordion">
            <div class="accordion-header ${isOpen ? 'expanded' : ''}" 
                 id="accordion-header-${id}"
                 onclick="toggleAccordion('${id}')">
                <div class="accordion-title">
                    <span>${icon}</span>
                    <span>${title}</span>
                </div>
                <span class="accordion-icon">▼</span>
            </div>
            <div class="accordion-content ${isOpen ? 'expanded' : ''}" 
                 id="accordion-content-${id}">
                ${content}
            </div>
        </div>
    `;
}

function renderTechnicalDetails(tech) {
    if (!tech) return '<p>Нет данных</p>';
    
    // Handle both tech.data.indicators and tech.indicators formats
    const data = tech.data || tech;
    const ind = data.indicators || data;
    
    return `
        <div class="indicator-group-title">Осцилляторы</div>
        <div class="indicator-row">
            <span class="indicator-name">RSI (14)</span>
            <span class="indicator-value">${ind.rsi?.toFixed(1) || 'N/A'}</span>
            <span class="indicator-status ${ind.rsi < 30 ? 'bullish' : ind.rsi > 70 ? 'bearish' : 'neutral'}">
                ${ind.rsi < 30 ? '🟢 Перепродан' : ind.rsi > 70 ? '🔴 Перекуплен' : '⚪ Нейтрально'}
            </span>
        </div>
        <div class="indicator-row">
            <span class="indicator-name">MACD</span>
            <span class="indicator-value">${ind.macd?.toFixed(2) || 'N/A'}</span>
            <span class="indicator-status ${(ind.macd || 0) > 0 ? 'bullish' : 'bearish'}">
                ${(ind.macd || 0) > 0 ? '🟢 Бычий' : '🔴 Медвежий'}
            </span>
        </div>
        
        <div class="indicator-group-title">Тренд</div>
        <div class="indicator-row">
            <span class="indicator-name">Тренд</span>
            <span class="indicator-value">${tech.trend || 'N/A'}</span>
            <span class="indicator-status ${tech.trend === 'uptrend' ? 'bullish' : tech.trend === 'downtrend' ? 'bearish' : 'neutral'}">
                ${tech.trend === 'uptrend' ? '🟢' : tech.trend === 'downtrend' ? '🔴' : '⚪'}
            </span>
        </div>
        
        <div class="indicator-group-title">Волатильность</div>
        <div class="indicator-row">
            <span class="indicator-name">ATR (14)</span>
            <span class="indicator-value">$${ind.atr?.toFixed(2) || 'N/A'}</span>
            <span class="indicator-status neutral">${((ind.atr_percent || 0) * 100).toFixed(1)}%</span>
        </div>
    `;
}

function renderMarketDetails(market) {
    if (!market) return '<p>Нет данных</p>';
    
    // Handle nested data format
    const data = market.data || market;
    const price = data.price || 0;
    const change24h = data.change_24h || data.price_change_24h || 0;
    const volume = data.volume_24h || data.volume || 0;
    const marketCap = data.market_cap || 0;
    
    return `
        <div class="indicator-row">
            <span class="indicator-name">Цена</span>
            <span class="indicator-value">$${formatNumber(price)}</span>
            <span class="indicator-status ${change24h >= 0 ? 'bullish' : 'bearish'}">
                ${formatPercent(change24h)}
            </span>
        </div>
        <div class="indicator-row">
            <span class="indicator-name">Объем 24ч</span>
            <span class="indicator-value">$${volume > 1e9 ? (volume / 1e9).toFixed(2) + 'B' : (volume / 1e6).toFixed(1) + 'M'}</span>
            <span class="indicator-status neutral"></span>
        </div>
        <div class="indicator-row">
            <span class="indicator-name">Капитализация</span>
            <span class="indicator-value">$${marketCap > 1e9 ? (marketCap / 1e9).toFixed(1) + 'B' : (marketCap / 1e6).toFixed(0) + 'M'}</span>
            <span class="indicator-status neutral"></span>
        </div>
    `;
}

function renderNewsDetails(news) {
    if (!news) return '<p>Нет данных</p>';
    
    // Handle nested data format
    const data = news.data || news;
    const newsItems = data.news_items || data.articles || [];
    
    if (newsItems.length === 0) {
        return '<p>Нет свежих новостей</p>';
    }
    
    return `
        <div class="news-list">
            ${newsItems.slice(0, 5).map(item => {
                const sentiment = item.sentiment || 0;
                return `
                    <div class="news-item ${sentiment > 0.3 ? 'positive' : sentiment < -0.3 ? 'negative' : 'neutral'}">
                        <div class="news-title">${item.title || 'Без заголовка'}</div>
                        <div class="news-meta">
                            <span class="news-source">📰 ${item.source || 'Unknown'}</span>
                            <span class="news-sentiment ${sentiment > 0 ? 'positive' : sentiment < 0 ? 'negative' : ''}">
                                ${sentiment > 0 ? '+' : ''}${(sentiment * 100).toFixed(0)}%
                            </span>
                        </div>
                    </div>
                `;
            }).join('')}
        </div>
    `;
}

function renderSentimentDetails(sentiment) {
    if (!sentiment) return '<p>Нет данных</p>';
    
    // Handle nested data format
    const data = sentiment.data || sentiment;
    const fgi = data.fear_greed_index || data.fear_greed || 50;
    const fgiLabel = fgi <= 25 ? 'Extreme Fear' : fgi <= 45 ? 'Fear' : fgi <= 55 ? 'Neutral' : fgi <= 75 ? 'Greed' : 'Extreme Greed';
    
    return `
        <div class="indicator-row">
            <span class="indicator-name">Fear & Greed Index</span>
            <span class="indicator-value">${fgi}</span>
            <span class="indicator-status ${fgi <= 30 ? 'bullish' : fgi >= 70 ? 'bearish' : 'neutral'}">
                ${fgiLabel}
            </span>
        </div>
        <p style="font-size: 12px; color: var(--text-muted); margin-top: 12px;">
            💡 Низкий Fear & Greed часто указывает на хорошие точки входа (контр-индикатор)
        </p>
    `;
}

function renderWhaleDetails(whale) {
    if (!whale) return '<p>Нет данных</p>';
    
    // Handle nested data format
    const data = whale.data || whale;
    const fundingRate = data.funding_rate || 0;
    const longShortRatio = data.long_short_ratio || 1;
    
    return `
        <div class="indicator-row">
            <span class="indicator-name">Funding Rate</span>
            <span class="indicator-value">${(fundingRate * 100).toFixed(4)}%</span>
            <span class="indicator-status ${fundingRate > 0.01 ? 'bearish' : fundingRate < -0.01 ? 'bullish' : 'neutral'}">
                ${fundingRate > 0.01 ? '🔴 Перегрет' : fundingRate < -0.01 ? '🟢 Недооценен' : '⚪ Норма'}
            </span>
        </div>
        <div class="indicator-row">
            <span class="indicator-name">Long/Short Ratio</span>
            <span class="indicator-value">${longShortRatio.toFixed(2)}</span>
            <span class="indicator-status ${longShortRatio > 1.5 ? 'bearish' : longShortRatio < 0.7 ? 'bullish' : 'neutral'}">
                ${longShortRatio > 1 ? 'Больше лонгов' : 'Больше шортов'}
            </span>
        </div>
    `;
}

function renderAiExplanation(summary) {
    if (!summary) return '<p>AI анализ недоступен</p>';
    
    return `
        <div class="ai-text" style="white-space: pre-wrap; line-height: 1.6;">${summary}</div>
    `;
}

// ==================== TRADING PAGE ====================
function renderTradingPage() {
    return `
        <div class="page trading-page">
            ${renderParticles()}
            <div class="content">
                ${renderPageHeader('📈 Торговля')}
                
                <div class="trading-modes card">
                    <div class="mode-label">Режим торговли</div>
                    <div class="mode-buttons">
                        <button class="mode-btn ${settings?.trading_style === 'SCALPING' ? 'active' : ''}" 
                                onclick="handleTradingStyleQuick('SCALPING')">Scalping</button>
                        <button class="mode-btn ${settings?.trading_style === 'SWING' || !settings?.trading_style ? 'active' : ''}" 
                                onclick="handleTradingStyleQuick('SWING')">Swing</button>
                        <button class="mode-btn ${settings?.trading_style === 'HOLD' ? 'active' : ''}" 
                                onclick="handleTradingStyleQuick('HOLD')">Hold</button>
                    </div>
                </div>
                
                <div class="section-title">
                    <span>📍 Открытые позиции</span>
                    <span class="count">${positions.length}</span>
                </div>
                
                <div class="positions-list">
                    ${positions.length > 0 
                        ? positions.map(renderPositionCard).join('')
                        : '<div class="empty-state">Нет открытых позиций</div>'
                    }
                </div>
                
                <button class="btn-primary btn-start-trading" onclick="handleStartStop()">
                    ${tradingStatus.is_running ? '⏹ Остановить торговлю' : '🚀 Включить торговлю'}
                </button>
            </div>
        </div>
    `;
}

function renderPositionCard(position) {
    const isProfit = position.pnl >= 0;
    return `
        <div class="position-card card ${isProfit ? 'profit' : 'loss'}">
            <div class="position-header">
                <div class="position-coin">
                    <span class="coin-symbol">${position.symbol}</span>
                    <span class="position-direction ${position.direction.toLowerCase()}">${position.direction}</span>
                </div>
                <div class="position-pnl ${isProfit ? 'positive' : 'negative'}">
                    ${isProfit ? '+' : ''}$${position.pnl.toFixed(2)}
                    <span class="pnl-percent">(${formatPercent(position.pnl_percent)})</span>
                </div>
            </div>
            <div class="position-details">
                <div class="detail">
                    <span class="detail-label">Вход</span>
                    <span class="detail-value">$${formatNumber(position.entry_price)}</span>
                </div>
                <div class="detail">
                    <span class="detail-label">Текущая</span>
                    <span class="detail-value">$${formatNumber(position.current_price)}</span>
                </div>
                <div class="detail">
                    <span class="detail-label">SL</span>
                    <span class="detail-value sl">$${formatNumber(position.stop_loss)}</span>
                </div>
                <div class="detail">
                    <span class="detail-label">TP</span>
                    <span class="detail-value tp">$${formatNumber(position.take_profit)}</span>
                </div>
            </div>
            <div class="position-actions">
                <button class="btn-small btn-close" onclick="handleClosePosition(${position.id})">Закрыть</button>
            </div>
        </div>
    `;
}

// ==================== STATS PAGE ====================
function renderStatsPage() {
    return `
        <div class="page stats-page">
            ${renderParticles()}
            <div class="content">
                ${renderPageHeader('📊 Статистика')}
                
                <div class="period-tabs">
                    <button class="period-tab active" onclick="handleChangePeriod('day')">День</button>
                    <button class="period-tab" onclick="handleChangePeriod('week')">Неделя</button>
                    <button class="period-tab" onclick="handleChangePeriod('month')">Месяц</button>
                    <button class="period-tab" onclick="handleChangePeriod('all')">Всё</button>
                </div>
                
                <div class="stats-main card">
                    <div class="stats-pnl ${(statsData?.total_pnl || 0) >= 0 ? 'positive' : 'negative'}">
                        <div class="pnl-value">
                            ${(statsData?.total_pnl || 0) >= 0 ? '+' : ''}$${formatNumber(statsData?.total_pnl || 0)}
                        </div>
                        <div class="pnl-percent">${formatPercent(statsData?.total_pnl_percent || 0)}</div>
                    </div>
                </div>
                
                <div class="stats-grid">
                    <div class="stat-card card">
                        <div class="stat-icon">📈</div>
                        <div class="stat-info">
                            <div class="stat-number">${statsData?.total_trades || 0}</div>
                            <div class="stat-name">Сделок</div>
                        </div>
                    </div>
                    <div class="stat-card card">
                        <div class="stat-icon">🎯</div>
                        <div class="stat-info">
                            <div class="stat-number">${(statsData?.win_rate || 0).toFixed(0)}%</div>
                            <div class="stat-name">Win Rate</div>
                        </div>
                    </div>
                    <div class="stat-card card">
                        <div class="stat-icon">🏆</div>
                        <div class="stat-info">
                            <div class="stat-number positive">+$${formatNumber(statsData?.best_trade?.pnl || 0)}</div>
                            <div class="stat-name">Лучшая</div>
                        </div>
                    </div>
                    <div class="stat-card card">
                        <div class="stat-icon">💔</div>
                        <div class="stat-info">
                            <div class="stat-number negative">$${formatNumber(statsData?.worst_trade?.pnl || 0)}</div>
                            <div class="stat-name">Худшая</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

// ==================== PROFILE PAGE ====================
function renderProfilePage() {
    const user = getTelegramUser();
    
    return `
        <div class="page profile-page">
            ${renderParticles()}
            <div class="content">
                ${renderPageHeader('👤 Профиль')}
                
                <div class="profile-card card">
                    <div class="profile-avatar">
                        ${user.photo_url 
                            ? `<img src="${user.photo_url}" alt="Avatar" class="avatar-large">`
                            : `<div class="avatar-placeholder-large">👤</div>`
                        }
                    </div>
                    <div class="profile-info">
                        <div class="profile-name">${user.first_name} ${user.last_name || ''}</div>
                        <div class="profile-username">@${user.username || 'user'}</div>
                        <div class="profile-subscription">
                            ${getSubscriptionEmoji(userData?.subscription?.type)} ${userData?.subscription?.name || 'Free'}
                        </div>
                    </div>
                </div>
                
                <div class="section-title">📈 Общая статистика</div>
                <div class="profile-stats card">
                    <div class="profile-stat">
                        <div class="profile-stat-value">${statsData?.total_trades || 0}</div>
                        <div class="profile-stat-label">Всего сделок</div>
                    </div>
                    <div class="profile-stat">
                        <div class="profile-stat-value ${(statsData?.total_pnl || 0) >= 0 ? 'positive' : 'negative'}">
                            ${(statsData?.total_pnl || 0) >= 0 ? '+' : ''}$${formatNumber(statsData?.total_pnl || 0)}
                        </div>
                        <div class="profile-stat-label">Общий PnL</div>
                    </div>
                    <div class="profile-stat">
                        <div class="profile-stat-value">${(statsData?.win_rate || 0).toFixed(0)}%</div>
                        <div class="profile-stat-label">Win Rate</div>
                    </div>
                </div>
                
                <div class="section-title">⚙️ Быстрые действия</div>
                <div class="settings-list">
                    <div class="settings-item card" onclick="navigate('settings')">
                        <div class="settings-icon">⚙️</div>
                        <div class="settings-text">Настройки торговли</div>
                        <div class="settings-arrow">›</div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

// ==================== LOADING PAGE ====================
function renderLoading() {
    return `
        <div class="page loading-page">
            ${renderParticles()}
            <div class="content">
                <div class="skeleton-header">
                    <div class="skeleton skeleton-circle"></div>
                    <div class="skeleton-info">
                        <div class="skeleton skeleton-text w-60"></div>
                        <div class="skeleton skeleton-text w-40"></div>
                    </div>
                </div>
                <div class="skeleton skeleton-card"></div>
                <div class="skeleton skeleton-card"></div>
                <div class="skeleton skeleton-card"></div>
            </div>
        </div>
    `;
}

// ==================== ОБРАБОТЧИКИ СОБЫТИЙ ====================
function handleWorkModeChange(mode) {
    if (settingsForm) {
        settingsForm.work_mode = mode;
    }
    if (settings) {
        settings.work_mode = mode;
    }
    haptic('medium');
    render();
}

function handleSettingChange(key, value) {
    if (settingsForm) {
        settingsForm[key] = value;
    }
    haptic('light');
    render();
}

const debouncedSliderRender = debounce(() => render(), 100);

function handleSliderChange(id, value, isPercent = false) {
    if (settingsForm) {
        settingsForm[id] = isPercent ? parseFloat(value) / 100 : parseFloat(value);
    }
    
    // Update display immediately
    const valueDisplay = document.querySelector(`#slider-${id}`)?.closest('.slider-container')?.querySelector('.slider-value');
    if (valueDisplay) {
        const unit = valueDisplay.textContent.replace(/[\d.]+/, '');
        valueDisplay.textContent = `${value}${unit}`;
    }
}

function handleToggleChange(id) {
    if (settingsForm) {
        settingsForm[id] = !settingsForm[id];
    }
    haptic('light');
    render();
}

function handleCoinToggle(coin) {
    if (!settingsForm) return;
    
    const symbols = settingsForm.symbols || [];
    const index = symbols.indexOf(coin);
    
    if (index >= 0) {
        symbols.splice(index, 1);
    } else {
        symbols.push(coin);
    }
    
    settingsForm.symbols = symbols;
    haptic('light');
    render();
}

async function handleSaveSettings() {
    await saveSettings();
}

async function handleStartStop() {
    try {
        if (tradingStatus.is_running) {
            await apiRequest('/api/trading/stop', { method: 'POST' });
            showToast('Торговля остановлена', 'success');
        } else {
            await apiRequest('/api/trading/start', {
                method: 'POST',
                body: JSON.stringify({
                    trading_mode: settings?.trading_style || 'SWING',
                    symbols: settings?.symbols || ['BTC', 'ETH', 'SOL'],
                    risk_per_trade: settings?.risk_per_trade || 2.0
                })
            });
            showToast('Торговля запущена! 🚀', 'success');
        }
        
        haptic('success');
        await loadTradingStatus();
        render();
    } catch (error) {
        showToast('Ошибка управления торговлей', 'error');
        haptic('error');
    }
}

async function handleTradingStyleQuick(style) {
    try {
        await apiRequest('/api/trading/settings', {
            method: 'PUT',
            body: JSON.stringify({ trading_mode: style })
        });
        
        if (settings) settings.trading_style = style;
        if (settingsForm) settingsForm.trading_style = style;
        
        showToast(`Режим: ${style}`, 'success');
        haptic('medium');
        render();
    } catch (error) {
        showToast('Ошибка изменения режима', 'error');
    }
}

async function handleAnalyze(symbol) {
    // Prevent multiple concurrent analyses
    if (analysisProgress) {
        showToast('Анализ уже выполняется', 'info');
        return;
    }
    
    analysisProgress = { symbol, percent: 0, step: 0 };
    currentAnalysis = null;
    render();
    
    // Simulate progress while waiting for API
    const progressInterval = setInterval(() => {
        if (analysisProgress) {
            analysisProgress.percent = Math.min(analysisProgress.percent + 12, 90);
            analysisProgress.step = Math.floor(analysisProgress.percent / 18);
            render();
        }
    }, 2500);
    
    try {
        console.log(`Starting analysis for ${symbol}...`);
        
        const response = await apiRequestLong('/api/analysis', {
            method: 'POST',
            body: JSON.stringify({ symbol: symbol })
        });
        
        clearInterval(progressInterval);
        
        console.log('Analysis response:', response);
        
        // Check if response is valid
        if (response && (response.recommendation || response.score !== undefined)) {
            analysisProgress = null;
            currentAnalysis = {
                symbol: symbol,
                ...response
            };
            showToast(`Анализ ${symbol} завершён!`, 'success');
            haptic('success');
        } else if (response && response.error) {
            throw new Error(response.error);
        } else {
            console.error('Unexpected response format:', response);
            throw new Error('Неверный формат ответа');
        }
        
        render();
    } catch (error) {
        clearInterval(progressInterval);
        analysisProgress = null;
        console.error('Analysis error:', error);
        showToast(`Ошибка: ${error.message || 'Неизвестная ошибка'}`, 'error');
        haptic('error');
        render();
    }
}

function toggleAccordion(sectionId) {
    openAccordions[sectionId] = !openAccordions[sectionId];
    haptic('light');
    render();
}

async function handleClosePosition(positionId) {
    if (!confirm('Закрыть позицию?')) return;
    
    try {
        await apiRequest(`/api/positions/${positionId}/close`, {
            method: 'POST',
            body: JSON.stringify({ reason: 'Manual close from WebApp' })
        });
        
        showToast('Позиция закрыта', 'success');
        haptic('success');
        await loadPositions();
        render();
    } catch (error) {
        showToast('Ошибка закрытия', 'error');
        haptic('error');
    }
}

async function handleChangePeriod(period) {
    document.querySelectorAll('.period-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    event.target.classList.add('active');
    
    await loadStats(period);
    render();
}

// ==================== ОСНОВНОЙ РЕНДЕР ====================
function render() {
    const app = document.getElementById('app');
    
    if (isLoading) {
        app.innerHTML = renderLoading();
        return;
    }
    
    let content = '';
    
    switch (currentPage) {
        case 'settings':
            content = renderSettingsPage();
            break;
        case 'analysis':
            content = renderAnalysisPage();
            break;
        case 'trading':
            content = renderTradingPage();
            break;
        case 'stats':
            content = renderStatsPage();
            break;
        case 'profile':
            content = renderProfilePage();
            break;
        default:
            content = renderHomePage();
    }
    
    app.innerHTML = content;
}

// ==================== ГЛОБАЛЬНЫЕ ЭКСПОРТЫ ====================
window.navigate = navigate;
window.handleWorkModeChange = handleWorkModeChange;
window.handleSettingChange = handleSettingChange;
window.handleSliderChange = handleSliderChange;
window.handleToggleChange = handleToggleChange;
window.handleCoinToggle = handleCoinToggle;
window.handleSaveSettings = handleSaveSettings;
window.handleStartStop = handleStartStop;
window.handleTradingStyleQuick = handleTradingStyleQuick;
window.handleAnalyze = handleAnalyze;
window.toggleAccordion = toggleAccordion;
window.handleClosePosition = handleClosePosition;
window.handleChangePeriod = handleChangePeriod;
window.checkBybitConnection = checkBybitConnection;
window.addManualPosition = addManualPosition;

// ==================== ИНИЦИАЛИЗАЦИЯ ====================
document.addEventListener('DOMContentLoaded', async () => {
    initTelegram();
    await loadAllData();
});
