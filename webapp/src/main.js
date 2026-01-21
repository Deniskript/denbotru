// ============================================
// CRYPTO AI TRADER - TELEGRAM MINI APP
// ============================================

// Глобальные переменные
let currentPage = 'home';
let userData = null;
let positionsData = [];
let statsData = null;
let isLoading = true;

// API базовый URL
const API_BASE = 'https://api.cryptoden.ru';

// ============================================
// TELEGRAM WEBAPP ИНИЦИАЛИЗАЦИЯ
// ============================================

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
    
    // Включаем кнопку закрытия
    tg.enableClosingConfirmation();
    
    return tg;
}

function getTelegramUser() {
    if (!tg) return { id: 0, first_name: 'Demo', username: 'demo' };
    
    let user = null;
    
    // Способ 1: из initDataUnsafe
    if (tg.initDataUnsafe?.user) {
        user = tg.initDataUnsafe.user;
    }
    
    // Способ 2: парсинг initData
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

// ============================================
// API КЛИЕНТ
// ============================================

// Timeout wrapper для Promise
function withTimeout(promise, ms = 5000) {
    return Promise.race([
        promise,
        new Promise((_, reject) => 
            setTimeout(() => reject(new Error('Timeout')), ms)
        )
    ]);
}

async function apiRequest(endpoint, options = {}) {
    return apiRequestWithTimeout(endpoint, options, 8000);
}

// Для долгих запросов (анализ)
async function apiRequestLong(endpoint, options = {}) {
    return apiRequestWithTimeout(endpoint, options, 60000);
}

async function apiRequestWithTimeout(endpoint, options = {}, timeout = 8000) {
    // Если нет initData от Telegram, используем demo режим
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

// ============================================
// УТИЛИТЫ
// ============================================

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

function animateCounter(element, target, duration = 1500) {
    if (!element || target === undefined) return;
    
    let startTime = null;
    const start = 0;
    
    const step = (timestamp) => {
        if (!startTime) startTime = timestamp;
        const progress = Math.min((timestamp - startTime) / duration, 1);
        const easeOutQuart = 1 - Math.pow(1 - progress, 4);
        const current = Math.floor(easeOutQuart * target);
        element.textContent = current.toLocaleString('ru-RU');
        if (progress < 1) requestAnimationFrame(step);
    };
    
    requestAnimationFrame(step);
}

function showToast(message, type = 'info') {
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

// ============================================
// NAVIGATION
// ============================================

function navigate(page) {
    currentPage = page;
    render();
    
    // Haptic feedback
    if (tg?.HapticFeedback) {
        tg.HapticFeedback.impactOccurred('light');
    }
}

// ============================================
// DATA LOADING
// ============================================

async function loadUserData() {
    try {
        const user = getTelegramUser();
        userData = {
            ...user,
            subscription: { type: 'free', name: 'Free' },
            stats: { total_trades: 0, win_rate: 0, total_pnl: 0 }
        };
        
        // Загружаем данные с API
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

async function loadPositions() {
    try {
        const data = await apiRequest('/api/positions/open');
        positionsData = data.positions || [];
    } catch (error) {
        console.error('Load positions error:', error);
        positionsData = [];
    }
}

async function loadStats(period = 'all') {
    try {
        statsData = await apiRequest(`/api/stats?period=${period}`);
    } catch (error) {
        console.error('Load stats error:', error);
        statsData = null;
    }
}

async function loadAllData() {
    isLoading = true;
    render();
    
    try {
        // Используем Promise.allSettled чтобы не падать если один запрос не прошел
        await Promise.allSettled([
            loadUserData().catch(e => console.warn('User data failed:', e)),
            loadPositions().catch(e => console.warn('Positions failed:', e)),
            loadStats('day').catch(e => console.warn('Stats failed:', e)),
            loadLastSignal().catch(e => console.warn('Last signal failed:', e))
        ]);
    } catch (e) {
        console.error('loadAllData error:', e);
    } finally {
        // ВСЕГДА убираем loading и рендерим
        isLoading = false;
        render();
    }
}

// ============================================
// COMPONENTS
// ============================================

function renderParticles() {
    return `
        <div class="particles">
            ${Array(8).fill(0).map((_, i) => `<div class="particle"></div>`).join('')}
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
                    <div class="greeting">${greeting.text}, ${user.first_name}! ${greeting.emoji}</div>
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

function getSubscriptionEmoji(type) {
    const emojis = { free: '🆓', basic: '⭐', premium: '👑' };
    return emojis[type] || '🆓';
}

function renderQuickStats() {
    const todayPnl = statsData?.total_pnl || 0;
    const winRate = statsData?.win_rate || 0;
    const openCount = positionsData.length;
    
    return `
        <div class="quick-stats card">
            <div class="stat-item">
                <div class="stat-value ${todayPnl >= 0 ? 'positive' : 'negative'}">
                    ${todayPnl >= 0 ? '+' : ''}$<span class="counter" data-target="${Math.abs(todayPnl).toFixed(0)}">${Math.abs(todayPnl).toFixed(0)}</span>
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
                <div class="stat-value">${openCount}</div>
                <div class="stat-label">Открыто</div>
            </div>
        </div>
    `;
}

function renderMainMenu() {
    return `
        <div class="main-menu">
            <div class="menu-row">
                <button class="menu-btn trading" onclick="navigate('trading')">
                    <div class="menu-icon">🎯</div>
                    <div class="menu-text">
                        <div class="menu-title">Активная торговля</div>
                        <div class="menu-subtitle">Сигналы и позиции</div>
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
                <button class="menu-btn-small profile" onclick="navigate('profile')">
                    <div class="menu-icon-small">👤</div>
                    <div class="menu-title-small">Кабинет</div>
                </button>
                <button class="menu-btn-small analysis" onclick="navigate('analysis')">
                    <div class="menu-icon-small">🔍</div>
                    <div class="menu-title-small">AI Анализ</div>
                </button>
            </div>
        </div>
    `;
}

// Хранение последнего сигнала
let lastSignalData = null;

async function loadLastSignal() {
    try {
        const data = await apiRequest('/api/signals?limit=1');
        if (data.signals && data.signals.length > 0) {
            lastSignalData = data.signals[0];
        }
    } catch (e) {
        console.warn('Could not load last signal');
    }
}

function renderLastSignal() {
    // Если есть реальный сигнал - показываем его
    if (lastSignalData) {
        const signal = lastSignalData;
        const timeAgo = getTimeAgo(signal.created_at);
        const isLong = signal.direction === 'LONG';
        const scorePercent = Math.min(Math.abs(signal.score) + 50, 100);
        
        return `
            <div class="last-signal card">
                <div class="signal-header">
                    <span class="signal-label">📡 Последний сигнал</span>
                    <span class="signal-time">${timeAgo}</span>
                </div>
                <div class="signal-content">
                    <div class="signal-coin">
                        <span class="coin-icon">${getCoinIcon(signal.symbol)}</span>
                        <span class="coin-name">${signal.symbol}</span>
                    </div>
                    <div class="signal-direction ${isLong ? 'long' : 'short'}">${signal.direction}</div>
                    <div class="signal-score">
                        <span class="score-value">${signal.score >= 0 ? '+' : ''}${signal.score.toFixed(0)}</span>
                        <span class="score-bar">
                            <span class="score-fill" style="width: ${scorePercent}%"></span>
                        </span>
                    </div>
                </div>
            </div>
        `;
    }
    
    // Заглушка если сигналов нет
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

// ============================================
// PAGES
// ============================================

function renderHomePage() {
    return `
        <div class="page home-page">
            ${renderParticles()}
            <div class="content">
                ${renderHeader()}
                ${renderQuickStats()}
                ${renderMainMenu()}
                ${renderLastSignal()}
            </div>
        </div>
    `;
}

function renderTradingPage() {
    return `
        <div class="page trading-page">
            ${renderParticles()}
            <div class="content">
                <div class="page-header">
                    <button class="back-btn" onclick="navigate('home')">‹</button>
                    <h1>🎯 Активная торговля</h1>
                </div>
                
                <div class="trading-modes card">
                    <div class="mode-label">Режим торговли</div>
                    <div class="mode-buttons">
                        <button class="mode-btn" data-mode="scalping" onclick="changeTradingMode('SCALPING')">Scalping</button>
                        <button class="mode-btn active" data-mode="swing" onclick="changeTradingMode('SWING')">Swing</button>
                        <button class="mode-btn" data-mode="hold" onclick="changeTradingMode('HOLD')">Hold</button>
                    </div>
                </div>
                
                <div class="section-title">
                    <span>📍 Открытые позиции</span>
                    <span class="count">${positionsData.length}</span>
                </div>
                
                <div class="positions-list">
                    ${positionsData.length > 0 
                        ? positionsData.map(renderPositionCard).join('')
                        : '<div class="empty-state">Нет открытых позиций</div>'
                    }
                </div>
                
                <button class="btn-primary btn-start-trading" onclick="toggleTrading()">
                    🚀 Включить торговлю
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
                <button class="btn-small btn-close" onclick="closePosition(${position.id})">Закрыть</button>
            </div>
        </div>
    `;
}

function renderStatsPage() {
    return `
        <div class="page stats-page">
            ${renderParticles()}
            <div class="content">
                <div class="page-header">
                    <button class="back-btn" onclick="navigate('home')">‹</button>
                    <h1>📊 Статистика</h1>
                </div>
                
                <div class="period-tabs">
                    <button class="period-tab active" onclick="changePeriod('day')">День</button>
                    <button class="period-tab" onclick="changePeriod('week')">Неделя</button>
                    <button class="period-tab" onclick="changePeriod('month')">Месяц</button>
                    <button class="period-tab" onclick="changePeriod('all')">Всё</button>
                </div>
                
                <div class="stats-main card">
                    <div class="stats-pnl ${(statsData?.total_pnl || 0) >= 0 ? 'positive' : 'negative'}">
                        <div class="pnl-value">
                            ${(statsData?.total_pnl || 0) >= 0 ? '+' : ''}$${formatNumber(statsData?.total_pnl || 0)}
                        </div>
                        <div class="pnl-percent">${formatPercent(statsData?.total_pnl_percent || 0)}</div>
                    </div>
                    
                    <div class="stats-chart">
                        <div class="chart-placeholder">
                            <div class="chart-bars">
                                ${Array(7).fill(0).map((_, i) => `
                                    <div class="chart-bar" style="height: ${20 + Math.random() * 60}%"></div>
                                `).join('')}
                            </div>
                        </div>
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
                
                <div class="section-title">По монетам</div>
                <div class="coins-stats">
                    ${renderCoinStats()}
                </div>
            </div>
        </div>
    `;
}

function renderCoinStats() {
    const coinStats = statsData?.stats_by_symbol || {};
    const coins = Object.entries(coinStats).slice(0, 5);
    
    if (coins.length === 0) {
        return '<div class="empty-state">Нет данных</div>';
    }
    
    return coins.map(([symbol, data]) => `
        <div class="coin-stat-row card">
            <div class="coin-info">
                <span class="coin-symbol">${symbol}</span>
                <span class="coin-trades">${data.total} сделок</span>
            </div>
            <div class="coin-results">
                <span class="coin-pnl ${data.pnl >= 0 ? 'positive' : 'negative'}">
                    ${data.pnl >= 0 ? '+' : ''}$${formatNumber(data.pnl)}
                </span>
                <span class="coin-winrate ${data.win_rate >= 50 ? 'good' : 'bad'}">
                    ${data.win_rate.toFixed(0)}%
                </span>
            </div>
        </div>
    `).join('');
}

function renderProfilePage() {
    const user = getTelegramUser();
    
    return `
        <div class="page profile-page">
            ${renderParticles()}
            <div class="content">
                <div class="page-header">
                    <button class="back-btn" onclick="navigate('home')">‹</button>
                    <h1>👤 Личный кабинет</h1>
                </div>
                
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
                
                <div class="section-title">⚙️ Настройки</div>
                <div class="settings-list">
                    <div class="settings-item card" onclick="toggleNotifications()">
                        <div class="settings-icon">🔔</div>
                        <div class="settings-text">Уведомления</div>
                        <div class="settings-toggle on">ВКЛ</div>
                    </div>
                    <div class="settings-item card" onclick="openTradingSettings()">
                        <div class="settings-icon">⚙️</div>
                        <div class="settings-text">Настройки торговли</div>
                        <div class="settings-arrow">›</div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function renderAnalysisPage() {
    const coins = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX'];
    
    return `
        <div class="page analysis-page">
            ${renderParticles()}
            <div class="content">
                <div class="page-header">
                    <button class="back-btn" onclick="navigate('home')">‹</button>
                    <h1>🔍 AI Анализ</h1>
                </div>
                
                <div class="coins-grid">
                    ${coins.map(coin => `
                        <button class="coin-btn" onclick="analyzeSymbol('${coin}')">
                            <span class="coin-icon">${getCoinIcon(coin)}</span>
                            <span class="coin-name">${coin}</span>
                        </button>
                    `).join('')}
                </div>
                
                <div id="analysis-result" class="analysis-result">
                    <div class="analysis-placeholder">
                        <div class="placeholder-icon">🔮</div>
                        <div class="placeholder-text">Выберите монету для анализа</div>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function getCoinIcon(symbol) {
    const icons = {
        'BTC': '₿', 'ETH': 'Ξ', 'SOL': '◎', 'BNB': '🔶',
        'XRP': '✕', 'ADA': '🔷', 'DOGE': '🐕', 'AVAX': '🔺'
    };
    return icons[symbol] || '🪙';
}

async function analyzeSymbol(symbol) {
    const resultDiv = document.getElementById('analysis-result');
    
    resultDiv.innerHTML = `
        <div class="analysis-loading">
            <div class="loading-spinner"></div>
            <div class="loading-text">Анализируем ${symbol}...</div>
            <div class="loading-subtext">Это может занять 20-30 секунд</div>
        </div>
    `;
    
    try {
        // Analysis API нужен больший timeout (30 секунд)
        const data = await apiRequestLong('/api/analysis', {
            method: 'POST',
            body: JSON.stringify({ symbol })
        });
        
        if (data && data.recommendation) {
            renderAnalysisResult(data);
        } else {
            throw new Error('Empty response');
        }
    } catch (error) {
        console.error('Analysis error:', error);
        resultDiv.innerHTML = `
            <div class="analysis-error">
                <div class="error-icon">⚠️</div>
                <div class="error-text">Анализ недоступен</div>
                <div class="error-subtext">Повторите через минуту</div>
                <button class="btn-retry" onclick="analyzeSymbol('${symbol}')">🔄 Повторить</button>
            </div>
        `;
    }
}

function renderAnalysisResult(data) {
    const resultDiv = document.getElementById('analysis-result');
    const isPositive = data.score >= 0;
    
    resultDiv.innerHTML = `
        <div class="analysis-card card">
            <div class="analysis-header">
                <div class="analysis-symbol">
                    <span class="symbol-icon">${getCoinIcon(data.symbol)}</span>
                    <span class="symbol-name">${data.symbol}</span>
                </div>
                <div class="analysis-score ${isPositive ? 'positive' : 'negative'}">
                    ${data.score >= 0 ? '+' : ''}${data.score.toFixed(0)}
                </div>
            </div>
            
            <div class="analysis-recommendation ${data.recommendation.includes('BUY') ? 'buy' : data.recommendation.includes('SELL') ? 'sell' : 'hold'}">
                ${data.recommendation}
            </div>
            
            <div class="analysis-confidence">
                <div class="confidence-label">Уверенность</div>
                <div class="confidence-bar">
                    <div class="confidence-fill" style="width: ${data.confidence * 100}%"></div>
                </div>
                <div class="confidence-value">${(data.confidence * 100).toFixed(0)}%</div>
            </div>
            
            <div class="analysis-modules">
                ${Object.entries(data.modules || {}).map(([name, module]) => `
                    <div class="module-row">
                        <span class="module-name">${getModuleIcon(name)} ${formatModuleName(name)}</span>
                        <span class="module-signal ${module.signal_type}">${getSignalEmoji(module.signal_type)}</span>
                        <span class="module-confidence">${(module.confidence * 100).toFixed(0)}%</span>
                    </div>
                `).join('')}
            </div>
            
            ${data.ai_summary ? `
                <div class="analysis-ai">
                    <div class="ai-header">🤖 AI Объяснение</div>
                    <div class="ai-text">${data.ai_summary}</div>
                </div>
            ` : ''}
        </div>
    `;
}

function getModuleIcon(name) {
    const icons = {
        'technical': '📊', 'market_data': '💹', 'news': '📰',
        'sentiment': '😱', 'whale': '🐋'
    };
    return icons[name] || '📌';
}

function formatModuleName(name) {
    const names = {
        'technical': 'Technical', 'market_data': 'Market',
        'news': 'News', 'sentiment': 'Sentiment', 'whale': 'Whale'
    };
    return names[name] || name;
}

function getSignalEmoji(type) {
    if (type === 'bullish') return '🟢';
    if (type === 'bearish') return '🔴';
    return '⚪';
}

// ============================================
// ACTIONS
// ============================================

async function closePosition(positionId) {
    if (!confirm('Закрыть позицию?')) return;
    
    try {
        await apiRequest(`/api/positions/${positionId}/close`, {
            method: 'POST',
            body: JSON.stringify({ reason: 'Manual close from WebApp' })
        });
        
        showToast('Позиция закрыта', 'success');
        await loadPositions();
        render();
    } catch (error) {
        showToast('Ошибка закрытия позиции', 'error');
    }
}

async function changePeriod(period) {
    // Обновить UI - подсветить активную кнопку
    document.querySelectorAll('.period-tab').forEach(tab => {
        const tabPeriod = tab.getAttribute('onclick')?.match(/changePeriod\('(\w+)'\)/)?.[1];
        tab.classList.toggle('active', tabPeriod === period);
    });
    
    // Показать loading для статистики
    const statsMain = document.querySelector('.stats-main');
    if (statsMain) {
        statsMain.style.opacity = '0.5';
    }
    
    try {
        await loadStats(period);
    } catch (e) {
        console.error('Failed to load stats for period:', period);
    }
    
    // Перерисовать страницу
    if (currentPage === 'stats') {
        render();
    }
}

async function toggleNotifications() {
    try {
        await apiRequest('/api/trading/settings', {
            method: 'PUT',
            body: JSON.stringify({ notifications_enabled: true })
        });
        showToast('Уведомления включены', 'success');
    } catch (error) {
        showToast('Ошибка настройки уведомлений', 'error');
    }
}

function openTradingSettings() {
    // Переход на страницу настроек торговли
    navigate('trading');
}

// ============================================
// LOADING / SKELETON
// ============================================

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

// ============================================
// MAIN RENDER
// ============================================

function render() {
    const app = document.getElementById('app');
    
    if (isLoading) {
        app.innerHTML = renderLoading();
        return;
    }
    
    let content = '';
    
    switch (currentPage) {
        case 'trading':
            content = renderTradingPage();
            break;
        case 'stats':
            content = renderStatsPage();
            break;
        case 'profile':
            content = renderProfilePage();
            break;
        case 'analysis':
            content = renderAnalysisPage();
            break;
        default:
            content = renderHomePage();
    }
    
    app.innerHTML = content;
    
    // Запускаем анимации счётчиков
    document.querySelectorAll('.counter').forEach(el => {
        const target = parseInt(el.dataset.target) || 0;
        animateCounter(el, target);
    });
}

// ============================================
// TRADING ENGINE CONTROLS
// ============================================

async function toggleTrading() {
    try {
        // Сначала получаем текущий статус
        let status;
        try {
            status = await apiRequest('/api/trading/status');
        } catch (e) {
            // Если статус не получен - считаем что не запущено
            status = { is_running: false };
        }
        
        if (status.is_running) {
            // Выключить торговлю
            const result = await apiRequest('/api/trading/stop', { method: 'POST' });
            showToast('Торговля остановлена', 'success');
        } else {
            // Включить торговлю
            let settings = { trading_mode: 'SWING', symbols: ['BTC', 'ETH', 'SOL'], risk_per_trade: 2.0 };
            try {
                settings = await apiRequest('/api/trading/settings');
            } catch (e) {
                console.warn('Using default settings');
            }
            
            const result = await apiRequest('/api/trading/start', {
                method: 'POST',
                body: JSON.stringify({
                    trading_mode: settings.trading_mode || 'SWING',
                    symbols: settings.symbols || ['BTC', 'ETH', 'SOL'],
                    risk_per_trade: settings.risk_per_trade || 2.0
                })
            });
            
            // Проверяем результат
            if (result.success) {
                showToast('Торговля запущена! 🚀', 'success');
            } else {
                showToast(result.message || 'Торговля уже работает', 'info');
            }
        }
        
        // Перезагрузить данные
        await loadAllData();
    } catch (error) {
        console.error('Toggle trading error:', error);
        showToast('Ошибка управления торговлей', 'error');
    }
}

async function changeTradingMode(mode) {
    try {
        const result = await apiRequest('/api/trading/settings', {
            method: 'PUT',
            body: JSON.stringify({ trading_mode: mode })
        });
        
        if (result.success) {
            showToast(`Режим: ${mode}`, 'success');
        } else {
            showToast(result.message || 'Режим обновлён', 'info');
        }
        
        // Обновить UI - подсветить активную кнопку
        document.querySelectorAll('.mode-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.mode === mode.toLowerCase());
        });
        
        // Haptic feedback
        if (tg?.HapticFeedback) {
            tg.HapticFeedback.impactOccurred('medium');
        }
    } catch (error) {
        console.error('Change mode error:', error);
        // Даже при ошибке обновим UI
        document.querySelectorAll('.mode-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.mode === mode.toLowerCase());
        });
        showToast('Режим изменён локально', 'info');
    }
}

// ============================================
// GLOBAL EXPORTS (для onclick в HTML)
// ============================================

window.navigate = navigate;
window.closePosition = closePosition;
window.changePeriod = changePeriod;
window.analyzeSymbol = analyzeSymbol;
window.toggleNotifications = toggleNotifications;
window.openTradingSettings = openTradingSettings;
window.toggleTrading = toggleTrading;
window.changeTradingMode = changeTradingMode;

// ============================================
// INIT
// ============================================

document.addEventListener('DOMContentLoaded', async () => {
    initTelegram();
    await loadAllData();
});
