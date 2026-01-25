--
-- PostgreSQL database dump
--

\restrict drv6IVbfaWl1tT6DQ70BwahUpp3fywhmusMOJ01H12JayZMhHtIvPjCeFB9GOCs

-- Dumped from database version 16.11 (Ubuntu 16.11-0ubuntu0.24.04.1)
-- Dumped by pg_dump version 16.11 (Ubuntu 16.11-0ubuntu0.24.04.1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alerts; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.alerts (
    id bigint NOT NULL,
    user_id bigint,
    symbol character varying(20) NOT NULL,
    alert_type character varying(50) NOT NULL,
    target_value numeric(20,8),
    is_active boolean DEFAULT true,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.alerts OWNER TO gen_user;

--
-- Name: TABLE alerts; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.alerts IS 'Price alerts';


--
-- Name: COLUMN alerts.alert_type; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON COLUMN public.alerts.alert_type IS 'Type: price_above, price_below, percent_change';


--
-- Name: alerts_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.alerts_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.alerts_id_seq OWNER TO gen_user;

--
-- Name: alerts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.alerts_id_seq OWNED BY public.alerts.id;


--
-- Name: analyses; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.analyses (
    id bigint NOT NULL,
    user_id bigint,
    symbol character varying(20) NOT NULL,
    result text,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.analyses OWNER TO gen_user;

--
-- Name: TABLE analyses; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.analyses IS 'Analysis history';


--
-- Name: analyses_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.analyses_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.analyses_id_seq OWNER TO gen_user;

--
-- Name: analyses_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.analyses_id_seq OWNED BY public.analyses.id;


--
-- Name: daily_stats; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.daily_stats (
    id integer NOT NULL,
    user_id integer,
    date date NOT NULL,
    total_trades integer DEFAULT 0,
    winning_trades integer DEFAULT 0,
    losing_trades integer DEFAULT 0,
    total_pnl double precision DEFAULT 0,
    win_rate double precision DEFAULT 0,
    best_trade_pnl double precision,
    worst_trade_pnl double precision
);


ALTER TABLE public.daily_stats OWNER TO gen_user;

--
-- Name: TABLE daily_stats; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.daily_stats IS 'Агрегированная дневная статистика';


--
-- Name: daily_stats_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.daily_stats_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.daily_stats_id_seq OWNER TO gen_user;

--
-- Name: daily_stats_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.daily_stats_id_seq OWNED BY public.daily_stats.id;


--
-- Name: module_accuracy; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.module_accuracy (
    id integer NOT NULL,
    user_id integer,
    module_name character varying(50) NOT NULL,
    period character varying(20) NOT NULL,
    signals_count integer DEFAULT 0,
    correct_signals integer DEFAULT 0,
    accuracy double precision DEFAULT 0,
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.module_accuracy OWNER TO gen_user;

--
-- Name: TABLE module_accuracy; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.module_accuracy IS 'Точность каждого модуля анализа';


--
-- Name: module_accuracy_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.module_accuracy_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.module_accuracy_id_seq OWNER TO gen_user;

--
-- Name: module_accuracy_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.module_accuracy_id_seq OWNED BY public.module_accuracy.id;


--
-- Name: payment_history; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.payment_history (
    id integer NOT NULL,
    user_id integer NOT NULL,
    invoice_id integer NOT NULL,
    amount numeric(10,2) NOT NULL,
    status character varying(20) NOT NULL,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.payment_history OWNER TO gen_user;

--
-- Name: payment_history_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.payment_history_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.payment_history_id_seq OWNER TO gen_user;

--
-- Name: payment_history_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.payment_history_id_seq OWNED BY public.payment_history.id;


--
-- Name: payment_invoices; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.payment_invoices (
    id integer NOT NULL,
    user_id integer NOT NULL,
    amount numeric(10,2) NOT NULL,
    status character varying(20) DEFAULT 'pending'::character varying,
    created_at timestamp without time zone DEFAULT now(),
    paid_at timestamp without time zone
);


ALTER TABLE public.payment_invoices OWNER TO gen_user;

--
-- Name: payment_invoices_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.payment_invoices_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.payment_invoices_id_seq OWNER TO gen_user;

--
-- Name: payment_invoices_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.payment_invoices_id_seq OWNED BY public.payment_invoices.id;


--
-- Name: positions; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.positions (
    id integer NOT NULL,
    user_id integer,
    signal_id integer,
    symbol character varying(10) NOT NULL,
    direction character varying(10) NOT NULL,
    entry_price double precision NOT NULL,
    current_price double precision,
    exit_price double precision,
    stop_loss double precision NOT NULL,
    take_profit double precision NOT NULL,
    size_usd double precision DEFAULT 100 NOT NULL,
    leverage double precision DEFAULT 1,
    pnl double precision DEFAULT 0,
    pnl_percent double precision DEFAULT 0,
    status character varying(20) DEFAULT 'OPEN'::character varying,
    entry_reason text,
    exit_reason text,
    entry_modules_snapshot jsonb,
    trading_mode character varying(20) DEFAULT 'SWING'::character varying,
    opened_at timestamp without time zone DEFAULT now(),
    closed_at timestamp without time zone,
    user_entry_price numeric(20,8),
    bybit_order_id character varying(100),
    bybit_sl_order_id character varying(100),
    bybit_tp_order_id character varying(100),
    is_real_trading boolean DEFAULT false,
    max_pnl_percent numeric(10,4),
    trailing_activated boolean DEFAULT false
);


ALTER TABLE public.positions OWNER TO gen_user;

--
-- Name: TABLE positions; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.positions IS 'Открытые и закрытые позиции (виртуальная торговля)';


--
-- Name: positions_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.positions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.positions_id_seq OWNER TO gen_user;

--
-- Name: positions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.positions_id_seq OWNED BY public.positions.id;


--
-- Name: subscriptions; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.subscriptions (
    id bigint NOT NULL,
    user_id bigint,
    plan character varying(50) NOT NULL,
    price numeric(10,2) NOT NULL,
    started_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    expires_at timestamp without time zone NOT NULL,
    is_active boolean DEFAULT true,
    payment_id character varying(255),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.subscriptions OWNER TO gen_user;

--
-- Name: TABLE subscriptions; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.subscriptions IS 'Premium subscriptions';


--
-- Name: COLUMN subscriptions.payment_id; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON COLUMN public.subscriptions.payment_id IS 'External payment system transaction ID';


--
-- Name: subscriptions_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.subscriptions_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.subscriptions_id_seq OWNER TO gen_user;

--
-- Name: subscriptions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.subscriptions_id_seq OWNED BY public.subscriptions.id;


--
-- Name: trade_signals; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.trade_signals (
    id integer NOT NULL,
    symbol character varying(10) NOT NULL,
    direction character varying(10) NOT NULL,
    score double precision NOT NULL,
    confidence double precision NOT NULL,
    strength character varying(20),
    entry_price double precision NOT NULL,
    stop_loss double precision,
    take_profit double precision,
    risk_percent double precision DEFAULT 2.0,
    risk_reward_ratio double precision DEFAULT 1.5,
    trading_mode character varying(20) DEFAULT 'SWING'::character varying,
    trigger_type character varying(30) DEFAULT 'SCHEDULED'::character varying,
    modules_data jsonb,
    ai_reasoning text,
    is_urgent boolean DEFAULT false,
    is_executed boolean DEFAULT false,
    expires_at timestamp without time zone,
    created_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.trade_signals OWNER TO gen_user;

--
-- Name: TABLE trade_signals; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.trade_signals IS 'Торговые сигналы от системы';


--
-- Name: trade_signals_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.trade_signals_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.trade_signals_id_seq OWNER TO gen_user;

--
-- Name: trade_signals_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.trade_signals_id_seq OWNED BY public.trade_signals.id;


--
-- Name: trades; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.trades (
    id integer NOT NULL,
    user_id integer,
    position_id integer,
    symbol character varying(10) NOT NULL,
    direction character varying(10) NOT NULL,
    entry_price double precision NOT NULL,
    exit_price double precision NOT NULL,
    stop_loss double precision,
    take_profit double precision,
    size_usd double precision NOT NULL,
    leverage double precision DEFAULT 1,
    pnl double precision NOT NULL,
    pnl_percent double precision NOT NULL,
    is_winner boolean NOT NULL,
    exit_type character varying(20),
    entry_reason text,
    exit_reason text,
    modules_snapshot jsonb,
    technical_correct boolean,
    market_data_correct boolean,
    news_correct boolean,
    sentiment_correct boolean,
    whale_correct boolean,
    trading_mode character varying(20),
    opened_at timestamp without time zone NOT NULL,
    closed_at timestamp without time zone NOT NULL,
    duration_minutes integer
);


ALTER TABLE public.trades OWNER TO gen_user;

--
-- Name: TABLE trades; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.trades IS 'История сделок для статистики';


--
-- Name: trades_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.trades_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.trades_id_seq OWNER TO gen_user;

--
-- Name: trades_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.trades_id_seq OWNED BY public.trades.id;


--
-- Name: trading_settings; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.trading_settings (
    id integer NOT NULL,
    user_id integer,
    trading_mode character varying(20) DEFAULT 'SWING'::character varying,
    symbols text[] DEFAULT ARRAY['BTC'::text, 'ETH'::text, 'SOL'::text],
    is_active boolean DEFAULT false,
    max_positions integer DEFAULT 5,
    risk_per_trade double precision DEFAULT 2.0,
    daily_loss_limit double precision DEFAULT 5.0,
    notifications_enabled boolean DEFAULT true,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    work_mode character varying(20) DEFAULT 'signals'::character varying,
    max_trades_per_session integer DEFAULT 10,
    take_profit_multiplier numeric(4,2) DEFAULT 2.0,
    stop_loss_atr_multiplier numeric(4,2) DEFAULT 1.5,
    trailing_stop_enabled boolean DEFAULT false,
    trailing_stop_percent numeric(4,2) DEFAULT 1.5,
    execution_mode character varying(20) DEFAULT 'virtual'::character varying,
    leverage integer DEFAULT 1,
    bybit_api_key_encrypted text,
    bybit_api_secret_encrypted text,
    bybit_testnet boolean DEFAULT true,
    bybit_connected boolean DEFAULT false,
    bybit_balance numeric(20,8) DEFAULT 0,
    bybit_last_check timestamp without time zone,
    notification_min_score integer DEFAULT 60,
    notification_min_confidence numeric(4,2) DEFAULT 0.70,
    notify_new_signals boolean DEFAULT true,
    notify_position_open boolean DEFAULT true,
    notify_position_close boolean DEFAULT true,
    notify_stop_loss boolean DEFAULT true,
    notify_take_profit boolean DEFAULT true
);


ALTER TABLE public.trading_settings OWNER TO gen_user;

--
-- Name: TABLE trading_settings; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.trading_settings IS 'Персональные настройки торговли пользователя';


--
-- Name: trading_settings_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.trading_settings_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.trading_settings_id_seq OWNER TO gen_user;

--
-- Name: trading_settings_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.trading_settings_id_seq OWNED BY public.trading_settings.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: gen_user
--

CREATE TABLE public.users (
    id bigint NOT NULL,
    telegram_id bigint NOT NULL,
    username character varying(255),
    first_name character varying(255),
    is_premium boolean DEFAULT false,
    premium_until timestamp without time zone,
    analyses_today integer DEFAULT 0,
    last_analysis_date date,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    last_name character varying(255),
    language_code character varying(10)
);


ALTER TABLE public.users OWNER TO gen_user;

--
-- Name: TABLE users; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON TABLE public.users IS 'Telegram users';


--
-- Name: COLUMN users.analyses_today; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON COLUMN public.users.analyses_today IS 'Number of analyses performed today (for free tier limit)';


--
-- Name: COLUMN users.last_analysis_date; Type: COMMENT; Schema: public; Owner: gen_user
--

COMMENT ON COLUMN public.users.last_analysis_date IS 'Date of last analysis (for daily reset)';


--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: gen_user
--

CREATE SEQUENCE public.users_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.users_id_seq OWNER TO gen_user;

--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: gen_user
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: alerts id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.alerts ALTER COLUMN id SET DEFAULT nextval('public.alerts_id_seq'::regclass);


--
-- Name: analyses id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.analyses ALTER COLUMN id SET DEFAULT nextval('public.analyses_id_seq'::regclass);


--
-- Name: daily_stats id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.daily_stats ALTER COLUMN id SET DEFAULT nextval('public.daily_stats_id_seq'::regclass);


--
-- Name: module_accuracy id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.module_accuracy ALTER COLUMN id SET DEFAULT nextval('public.module_accuracy_id_seq'::regclass);


--
-- Name: payment_history id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.payment_history ALTER COLUMN id SET DEFAULT nextval('public.payment_history_id_seq'::regclass);


--
-- Name: payment_invoices id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.payment_invoices ALTER COLUMN id SET DEFAULT nextval('public.payment_invoices_id_seq'::regclass);


--
-- Name: positions id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.positions ALTER COLUMN id SET DEFAULT nextval('public.positions_id_seq'::regclass);


--
-- Name: subscriptions id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.subscriptions ALTER COLUMN id SET DEFAULT nextval('public.subscriptions_id_seq'::regclass);


--
-- Name: trade_signals id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trade_signals ALTER COLUMN id SET DEFAULT nextval('public.trade_signals_id_seq'::regclass);


--
-- Name: trades id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trades ALTER COLUMN id SET DEFAULT nextval('public.trades_id_seq'::regclass);


--
-- Name: trading_settings id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trading_settings ALTER COLUMN id SET DEFAULT nextval('public.trading_settings_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Data for Name: alerts; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.alerts (id, user_id, symbol, alert_type, target_value, is_active, created_at) FROM stdin;
\.


--
-- Data for Name: analyses; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.analyses (id, user_id, symbol, result, created_at) FROM stdin;
1	7405476493	BTC	🔍 АНАЛИЗ BTC/USDT\n\n💰 Цена: $88,481.00\n📈 24h: 🔴 -4.57%\n📊 7d: 🔴 -6.30%\n\n📊 Объём 24h: $58.67B\n💎 Капитализация: $1765.76B\n\n📉 ТЕХНИЧЕСКИЙ АНАЛИЗ:\n├ RSI (14): 35.8 (нейтрально)\n├ MA 200: $105,625.44 (медвежий тренд)\n\n🎯 УРОВНИ:\n├ Сопротивление: $94,044.07 | $95,401.04\n└ Поддержка: $87,298.34 | $86,748.11\n\n⏱ Обновлено: 22:46:55 UTC	2026-01-20 22:46:55.04141
2	7405476493	BTC	🔍 <b>АНАЛИЗ BTC</b>\n==============================\n\n📊 <b>Score:</b> -18/100\n💡 <b>Рекомендация:</b> 🟡 HOLD\n🎯 <b>Уверенность:</b> 60%\n\n📈 <b>СИГНАЛЫ МОДУЛЕЙ:</b>\n\n🔴 <b>📊 Технический</b> (33%)\n   └ RSI=17 (перепроданность) | Цена ниже MA200 (медвеж\n\n🔴 <b>💹 Рыночные данные</b> (80%)\n   └ Funding Rate нейтральный (0.005%) | Перекос в лонг\n\n🟢 <b>📰 Новости</b> (67%)\n   └ Позитивных новостей: 6\n\n🟢 <b>😱 Настроение</b> (60%)\n   └ Fear (32) - рынок напуган, возможности для входа\n\n==============================\n🤖 <b>AI АНАЛИЗ:</b>\n\n💎 AI анализ доступен только Premium подписчикам\n\n⏱ 22:59:19 UTC	2026-01-20 22:59:19.203877
3	7405476493	BTC	🔍 <b>АНАЛИЗ BTC</b>\n==============================\n\n📊 <b>Score:</b> -19/100\n💡 <b>Рекомендация:</b> 🟡 HOLD\n🎯 <b>Уверенность:</b> 58%\n\n📈 <b>СИГНАЛЫ МОДУЛЕЙ:</b>\n\n🔴 <b>📊 Технический</b> (33%)\n   └ RSI=16 (перепроданность) | Цена ниже MA200 (медвеж\n\n🔴 <b>💹 Рыночные данные</b> (80%)\n   └ Funding Rate нейтральный (0.004%) | Перекос в лонг\n\n🟢 <b>📰 Новости</b> (58%)\n   └ Позитивных новостей: 7\n\n🟢 <b>😱 Настроение</b> (60%)\n   └ Fear (32) - рынок напуган, возможности для входа\n\n==============================\n🤖 <b>AI АНАЛИЗ:</b>\n\n💎 AI анализ доступен только Premium подписчикам\n\n⏱ 23:28:39 UTC	2026-01-20 23:28:39.410531
4	7405476493	BNB	🔍 **АНАЛИЗ BNB**\n════════════════════════════════\n\n📊 **Score:** +13/100 [▓▓▓▓▓░░░░░]\n💡 **Рекомендация:** 🟡 HOLD\n🎯 **Уверенность:** 53%\n⚠️ **Риск:** 🔴 Высокий\n\n📈 **Сигналы:** 1🟢 | 0🔴 | 4⚪\n\n📋 **ДЕТАЛИ ПО МОДУЛЯМ:**\n────────────────────────────────\n\n⚪ **📊 Technical** (54%)\n└ RSI=17 🟢 Сильная перепроданность | MACD ниже сигнальной | Цена ниже MA200 | Death Cross | BB 🟢 Це...\n   RSI: 17 | Тренд: neutral\n\n⚪ **💹 Market Data** (57%)\n└ Funding -0.017% нейтральный | ⚠️ Long 71% - толпа в лонгах, риск дампа | 📊 Стакан: баланс (-12%) ...\n   Funding: -0.0167% | Long: 71%\n\n🟢 **📰 News** (85%)\n└ 📰 Сильный позитив в новостях (+56) | 🔥 BREAKING: Важная позитивная новость!\n\n⚪ **😱 Sentiment** (60%)\n└ 😰 Fear (24) - Рынок напуган, хорошие цены | 📉 Настроение быстро ухудшается (-24 за неделю)\n   Fear & Greed: 24 (Extreme Fear)\n\n⚪ **🐋 Whale Activity** (20%)\n└ 🐋 Данные о китах недоступны\n\n════════════════════════════════\n🤖 **AI АНАЛИЗ:**\n\n💎 AI анализ доступен только Premium подписчикам\n\n────────────────────────────────\n🔑 **Ключевые факторы:**\n🟢 news: 📰 Сильный позитив в новостях (+56) | 🔥 BREAKING: В\n\n⏱ 21.01.2026 00:11 UTC	2026-01-21 00:11:38.798984
5	7405476493	BTC	🔍 **АНАЛИЗ BTC**\n════════════════════════════════\n\n📊 **Score:** +0/100 [▓▓▓▓▓░░░░░]\n💡 **Рекомендация:** 🟡 HOLD\n🎯 **Уверенность:** 39%\n⚠️ **Риск:** 🔴 Высокий\n\n📈 **Сигналы:** 0🟢 | 0🔴 | 5⚪\n\n📋 **ДЕТАЛИ ПО МОДУЛЯМ:**\n────────────────────────────────\n\n⚪ **📊 Technical** (36%)\n└ RSI=16 🟢 Сильная перепроданность | MACD ниже сигнальной | Цена ниже MA200 | Death Cross | BB Цена...\n   RSI: 16 | Тренд: neutral\n\n⚪ **💹 Market Data** (48%)\n└ Funding 0.003% нейтральный | Long 69% - много лонгов | 📕 Стакан: давление продавцов (-39%) | Mome...\n   Funding: 0.0033% | Long: 70%\n\n⚪ **📰 News** (40%)\n└ 📰 Позитивный фон (+42) | ⚠️ BREAKING: Важная негативная новость!\n\n⚪ **😱 Sentiment** (60%)\n└ 😰 Fear (24) - Рынок напуган, хорошие цены | 📉 Настроение быстро ухудшается (-24 за неделю)\n   Fear & Greed: 24 (Extreme Fear)\n\n⚪ **🐋 Whale Activity** (20%)\n└ 🐋 Данные о китах недоступны\n\n════════════════════════════════\n🤖 **AI АНАЛИЗ:**\n\n💎 AI анализ доступен только Premium подписчикам\n\n⏱ 21.01.2026 00:17 UTC	2026-01-21 00:17:26.133924
6	7405476493	BTC	🔍 **АНАЛИЗ BTC**\n════════════════════════════════\n\n📊 **Score:** +10/100 [▓▓▓▓▓░░░░░]\n💡 **Рекомендация:** 🟡 HOLD\n🎯 **Уверенность:** 41%\n⚠️ **Риск:** 🔴 Высокий\n\n📈 **Сигналы:** 1🟢 | 0🔴 | 4⚪\n\n📋 **ДЕТАЛИ ПО МОДУЛЯМ:**\n────────────────────────────────\n\n⚪ **📊 Technical** (39%)\n└ RSI=26 🟢 Перепроданность | MACD ниже сигнальной | Цена ниже MA200 | Death Cross | BB Цена в серед...\n   RSI: 26 | Тренд: neutral\n\n⚪ **💹 Market Data** (35%)\n└ Funding 0.001% нейтральный | Long 69% - много лонгов | 📗 Стакан: давление покупателей (+40%) | Mo...\n   Funding: 0.0012% | Long: 70%\n\n🟢 **📰 News** (70%)\n└ 📰 Позитивный фон (+26)\n\n⚪ **😱 Sentiment** (60%)\n└ 😰 Fear (24) - Рынок напуган, хорошие цены | 📉 Настроение быстро ухудшается (-24 за неделю)\n   Fear & Greed: 24 (Extreme Fear)\n\n⚪ **🐋 Whale Activity** (20%)\n└ 🐋 Данные о китах недоступны\n\n════════════════════════════════\n🤖 **AI АНАЛИЗ:**\n\n💎 AI анализ доступен только Premium подписчикам\n\n────────────────────────────────\n🔑 **Ключевые факторы:**\n🟢 news: 📰 Позитивный фон (+26)\n\n⏱ 21.01.2026 00:40 UTC	2026-01-21 00:40:21.003912
\.


--
-- Data for Name: daily_stats; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.daily_stats (id, user_id, date, total_trades, winning_trades, losing_trades, total_pnl, win_rate, best_trade_pnl, worst_trade_pnl) FROM stdin;
1	14	2026-01-21	2	2	0	125.45	100	101.5	23.95
2	14	2026-01-20	3	2	1	195.3	66.7	225.7	-14.01
3	14	2026-01-19	2	2	0	165.29	100	152.24	13.05
4	14	2026-01-18	1	0	1	-14.01	0	0	-14.01
5	14	2026-01-17	2	2	0	32.14	100	19.09	13.05
6	14	2026-01-16	1	1	0	19.09	100	19.09	19.09
7	14	2026-01-15	2	1	1	126.13	50	134.16	-8.03
\.


--
-- Data for Name: module_accuracy; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.module_accuracy (id, user_id, module_name, period, signals_count, correct_signals, accuracy, updated_at) FROM stdin;
\.


--
-- Data for Name: payment_history; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.payment_history (id, user_id, invoice_id, amount, status, created_at) FROM stdin;
\.


--
-- Data for Name: payment_invoices; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.payment_invoices (id, user_id, amount, status, created_at, paid_at) FROM stdin;
\.


--
-- Data for Name: positions; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.positions (id, user_id, signal_id, symbol, direction, entry_price, current_price, exit_price, stop_loss, take_profit, size_usd, leverage, pnl, pnl_percent, status, entry_reason, exit_reason, entry_modules_snapshot, trading_mode, opened_at, closed_at, user_entry_price, bybit_order_id, bybit_sl_order_id, bybit_tp_order_id, is_real_trading, max_pnl_percent, trailing_activated) FROM stdin;
49	1	\N	AVAX	SHORT	12.4	12.22	12.21	12.53	12.21	121.03	1	1.854491935483866	1.532258064516125	TAKE_PROFIT		Take Profit reached at $12.21	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": -0.0000706, "change": 0, "signal": "neutral", "description": "Нормальный FR (-0.0071%)"}, {"name": "Open Interest", "value": 3587699.0, "change": 2.174808652505928, "signal": "neutral", "description": "OI стабилен (+2.2%)"}, {"name": "Long/Short Ratio", "value": 2.9936102236421727, "change": 0, "signal": "bearish", "description": "L/S 2.99 - экстремальный перекос в лонги (75%)"}, {"name": "Volume Pressure", "value": 47.389248638092305, "change": 0, "signal": "neutral", "description": "Баланс объёмов (47%/53%)"}], "last_update": "2026-01-22T11:24:00.276540", "funding_rate": {"trend": "falling", "avg_3d": 0.0000018179166666666692, "avg_24h": -0.00007680999999999999, "current": -0.0000706, "history": [-0.00012618, -0.00006861, -0.00003564, 0.00001321, -0.00002737, -0.00002858, 0.0001, 0.0001]}, "liquidations": {"pressure": "neutral", "dominant_side": "balanced", "buy_volume_percent": 47.389248638092305, "large_trades_count": 3, "sell_volume_percent": 52.610751361907695}, "open_interest": {"trend": "increasing", "current": 3587699.0, "history": [3587699.0, 3578348.0, 3506067.8, 3494163.4, 3497604.2, 3494781.2, 3490473.8, 3484458.8, 3503020.2, 3508066.4, 3505866.2, 3480991.6], "change_1h": 0.0, "change_24h": 2.174808652505928}, "whale_sentiment": "Умеренное распределение", "long_short_ratio": {"ratio": 2.9936102236421727, "dominant": "longs", "long_percent": 74.96000000000001, "short_percent": 25.040000000000003}}, "reason": "Умеренное распределение", "weight": 0.2, "confidence": 0.57, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 6, "bullish_tf": 0, "timeframes": {"1": {"trend": "bearish", "strength": 47.7987421383647, "indicators_count": 14}, "5": {"trend": "bearish", "strength": 47.7987421383647, "indicators_count": 14}, "D": {"trend": "bearish", "strength": 53.6060659495679, "indicators_count": 14}, "15": {"trend": "bearish", "strength": 47.7987421383647, "indicators_count": 14}, "60": {"trend": "bearish", "strength": 47.7987421383647, "indicators_count": 14}, "240": {"trend": "bearish", "strength": 53.6060659495679, "indicators_count": 14}}, "support_levels": [12.4, 12.38, 12.37], "top_indicators": [{"name": "MACD", "value": -0.00801733591307869, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00801733591307869, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00801733591307869, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00801733591307869, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.007999782060437742, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.007999782060437742, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}], "resistance_levels": [12.55, 12.62, 12.65], "indicators_analyzed": 84}, "reason": "SELL", "weight": 0.3, "confidence": 0.9, "signal_type": "bearish"}, "market_data": {"data": {"price": 12.41, "long_ratio": 75.0, "short_ratio": 25.0, "buy_pressure": "buy", "funding_rate": -0.0071, "market_condition": "ranging", "price_change_24h": 1.55, "funding_sentiment": "neutral", "orderbook_imbalance": 11.6}, "reason": "Funding -0.007% нейтральный | ⚠️ Long 75% - толпа в лонгах, риск дампа | 📊 Стакан: баланс (+12%) | Momentum: +1.6% за 24ч", "weight": 0.25, "confidence": 0.52, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:24:31.553876	2026-01-22 14:36:15.783995	\N	\N	\N	\N	f	\N	f
6	1	\N	SOL	LONG	130.07	128.92	128.77	128.8	131.97	202.94	1	-2.0283078342430736	-0.9994618282463159	STOPPED		Stop Loss triggered at $128.77	{"news": {"data": {"news_count": 20, "news_items": [{"title": "Elon’s Grok AI Predicts the Price of XRP, Solana and PEPE By the End of 2026", "source": "cryptonews", "time_ago": "2 ч назад", "sentiment": 0.033333333333333326}, {"title": "Here’s how Solana is outshining Ethereum, from staking to market momentum", "source": "ambcrypto", "time_ago": "3 ч назад", "sentiment": 0.0}, {"title": "Could Mutuum Finance (MUTM) Be the Next Millionaire-Making Crypto? Early Solana Investors Think So", "source": "cryptopolitan", "time_ago": "5 ч назад", "sentiment": 0.0}, {"title": "Ondo Launches 200+ Tokenized Stocks and ETFs on Solana", "source": "coinpaper", "time_ago": "5 ч назад", "sentiment": 0.0}, {"title": "What happened in crypto today? Market crash, U.S. Equities Streams, and more", "source": "ambcrypto", "time_ago": "5 ч назад", "sentiment": -0.26666666666666666}, {"title": "Why Mega-Whales are Accumulating Mutuum Finance (MUTM) Over Solana: Best Crypto Coin to Buy", "source": "cryptopolitan", "time_ago": "7 ч назад", "sentiment": 0.26666666666666666}, {"title": "Solana outpaces crypto market as Claude Code-linked token frenzy lifts network activity", "source": "coindesk", "time_ago": "7 ч назад", "sentiment": 0.0}, {"title": "Ondo Global Markets to list 200+ tokenized stocks on Solana", "source": "cryptopolitan", "time_ago": "7 ч назад", "sentiment": 0.0}, {"title": "Trump’s speech at Davos gives small boost to Crypto! Saylor buys $2.13B BTC! Blondish Interview!", "source": "decrypt", "time_ago": "8 ч назад", "sentiment": 0.10000000000000002}, {"title": "Nansen Expands Into Trading With AI Tools on Solana and Base", "source": "coinpaper", "time_ago": "9 ч назад", "sentiment": 0.0}], "time_range": "24h", "last_update": "2026-01-22T00:31:58.466319", "news_sources": ["newsbtc", "cryptopolitan", "krakenblog", "ambcrypto", "seekingalpha", "coinpaper", "bitdegree", "coinquora", "coindesk", "decrypt", "cryptonews", "bitcoinworld"], "neutral_count": 14, "important_news": [{"url": "https://seekingalpha.com/article/4861541-defi-development-corp-solanas-institutional-backing-a-key-tailwind?utm_source=cryptocompare.com&utm_medium=referral&feed_item_type=article", "title": "DeFi Development Corp.: Solana's Institutional Backing A Key Tailwind", "source": "seekingalpha", "time_ago": "7 ч назад", "sentiment": 1.0, "sentiment_label": "positive"}, {"url": "https://coinedition.com/solana-mobile-launches-skr-token-kicks-off-next-growth-phase/", "title": "Solana Mobile Launches SKR Token, Kicks Off Next Growth Phase", "source": "coinquora", "time_ago": "8 ч назад", "sentiment": 0.4666666666666666, "sentiment_label": "positive"}, {"url": "https://www.newsbtc.com/news/solana/solana-decentralized-nasdaq-2026-delphi-digital/", "title": "Solana Will Become A ‘Decentralized Nasdaq’ In 2026, Delphi Digital Predicts", "source": "newsbtc", "time_ago": "10 ч назад", "sentiment": 0.3333333333333333, "sentiment_label": "positive"}, {"url": "https://www.coindesk.com/markets/2026/01/21/solana-outpaces-crypto-market-as-claude-code-linked-token-frenzy-lifts-network-activity", "title": "Solana outpaces crypto market as Claude Code-linked token frenzy lifts network activity", "source": "coindesk", "time_ago": "7 ч назад", "sentiment": 0.0, "sentiment_label": "neutral"}, {"url": "https://www.coindesk.com/business/2026/01/21/ondo-finance-brings-200-tokenized-u-s-stocks-and-etfs-to-solana", "title": "Ondo Finance Brings 200+ Tokenized U.S. Stocks and ETFs to Solana", "source": "coindesk", "time_ago": "10 ч назад", "sentiment": 0.0, "sentiment_label": "neutral"}], "negative_count": 2, "positive_count": 4, "sentiment_trend": "worsening", "overall_sentiment": 0.05741556113450213}, "reason": "News sentiment: 0.06", "weight": 0.15, "confidence": 0.76, "signal_type": "neutral"}, "whale": {"data": {"error": "Failed to fetch whale data", "metrics": [], "funding_rate": null, "liquidations": null, "open_interest": null, "whale_sentiment": "Данные недоступны", "long_short_ratio": null}, "reason": "Данные недоступны", "weight": 0.2, "confidence": 0.3, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 0, "bullish_tf": 6, "timeframes": {"1": {"trend": "bullish", "strength": 15.518256079474236, "indicators_count": 14}, "5": {"trend": "bullish", "strength": 15.518256079474236, "indicators_count": 14}, "D": {"trend": "bullish", "strength": 13.559641234492052, "indicators_count": 14}, "15": {"trend": "bullish", "strength": 15.518256079474236, "indicators_count": 14}, "60": {"trend": "bullish", "strength": 15.518256079474236, "indicators_count": 14}, "240": {"trend": "bullish", "strength": 13.559641234492052, "indicators_count": 14}}, "support_levels": [130.0, 128.36, 126.99], "top_indicators": [{"name": "MACD", "value": 0.34578927270502496, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 0.34578927270502496, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 0.34578927270502496, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 0.34578927270502496, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 0.34574373736375547, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 0.34574373736375547, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "RSI 14", "value": 56.49779735682819, "signal": "neutral", "description": "RSI 56.5 - Нейтральная зона"}, {"name": "RSI 14", "value": 56.49779735682819, "signal": "neutral", "description": "RSI 56.5 - Нейтральная зона"}, {"name": "RSI 14", "value": 56.49779735682819, "signal": "neutral", "description": "RSI 56.5 - Нейтральная зона"}, {"name": "RSI 14", "value": 56.49779735682819, "signal": "neutral", "description": "RSI 56.5 - Нейтральная зона"}], "resistance_levels": [131.23, 132.14, 134.06], "indicators_analyzed": 84}, "reason": "WEAK BUY", "weight": 0.3, "confidence": 0.83, "signal_type": "bullish"}, "market_data": {"data": {"price": 130.1, "long_ratio": 82.0, "short_ratio": 18.0, "buy_pressure": "neutral", "funding_rate": 0.0032, "market_condition": "ranging", "price_change_24h": 3.03, "funding_sentiment": "neutral", "orderbook_imbalance": 1.1}, "reason": "Funding 0.003% нейтральный | ⚠️ Long 82% - толпа в лонгах, риск дампа | 📊 Стакан: баланс (+1%) | Momentum: +3.0% за 24ч", "weight": 0.25, "confidence": 0.52, "signal_type": "neutral"}}	SCALPING	2026-01-22 00:32:29.56567	2026-01-22 14:23:53.900299	\N	\N	\N	\N	f	\N	f
57	14	\N	BTC	LONG	90020	90024.8	\N	89070.3	91444.55	107.25	1	0.005718729171298734	0.005332148411467352	OPEN		\N	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": 0.00001203, "change": 0, "signal": "neutral", "description": "Нормальный FR (0.0012%)"}, {"name": "Open Interest", "value": 50836.601, "change": -1.595304070999981, "signal": "neutral", "description": "OI стабилен (-1.6%)"}, {"name": "Long/Short Ratio", "value": 2.2226877215597804, "change": 0, "signal": "bearish", "description": "L/S 2.22 - экстремальный перекос в лонги (69%)"}, {"name": "Volume Pressure", "value": 96.58421672555949, "change": 0, "signal": "bullish", "description": "Давление покупателей (97% buy volume)"}], "last_update": "2026-01-22T11:43:44.260486", "funding_rate": {"trend": "falling", "avg_3d": 0.00001739, "avg_24h": 0.00004256333333333333, "current": 0.00001203, "history": [0.00003047, 0.00005715, 0.00004007, 0.0000033, 0.00003191, -0.00001241, -0.00001587, 0.00003081]}, "liquidations": {"pressure": "buy", "dominant_side": "buyers", "buy_volume_percent": 96.58421672555949, "large_trades_count": 4, "sell_volume_percent": 3.415783274440514}, "open_interest": {"trend": "stable", "current": 50836.601, "history": [50836.601, 50819.808, 50665.642, 50689.582, 50613.74, 50683.85, 50639.482, 50525.034, 50421.339, 50190.035, 50829.143, 50638.155], "change_1h": 0.0, "change_24h": -1.595304070999981}, "whale_sentiment": "Нейтральная активность", "long_short_ratio": {"ratio": 2.2226877215597804, "dominant": "longs", "long_percent": 68.97, "short_percent": 31.03}}, "reason": "Нейтральная активность", "weight": 0.2, "confidence": 0.52, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 0, "bullish_tf": 6, "timeframes": {"1": {"trend": "bullish", "strength": 15.990245858442387, "indicators_count": 14}, "5": {"trend": "bullish", "strength": 15.990245858442387, "indicators_count": 14}, "D": {"trend": "bullish", "strength": 15.990245858442387, "indicators_count": 14}, "15": {"trend": "bullish", "strength": 15.990245858442387, "indicators_count": 14}, "60": {"trend": "bullish", "strength": 15.990245858442387, "indicators_count": 14}, "240": {"trend": "bullish", "strength": 15.990245858442387, "indicators_count": 14}}, "support_levels": [89754.0, 89700.1, 89358.0], "top_indicators": [{"name": "MACD", "value": 39.71828373539397, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 39.71828373539397, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 39.71828373539397, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 39.71828373539397, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 39.7275427822165, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "MACD", "value": 39.7275427822165, "signal": "strong_buy", "description": "MACD бычий, гистограмма растёт"}, {"name": "RSI 14", "value": 44.59378509921381, "signal": "neutral", "description": "RSI 44.6 - Нейтральная зона"}, {"name": "RSI 14", "value": 44.59378509921381, "signal": "neutral", "description": "RSI 44.6 - Нейтральная зона"}, {"name": "RSI 14", "value": 44.59378509921381, "signal": "neutral", "description": "RSI 44.6 - Нейтральная зона"}, {"name": "RSI 14", "value": 44.59378509921381, "signal": "neutral", "description": "RSI 44.6 - Нейтральная зона"}], "resistance_levels": [90116.2, 90214.7, 90363.2], "indicators_analyzed": 84}, "reason": "WEAK BUY", "weight": 0.3, "confidence": 0.83, "signal_type": "bullish"}, "market_data": {"data": {"price": 89960.2, "long_ratio": 69.0, "short_ratio": 31.0, "buy_pressure": "strong_buy", "funding_rate": 0.0012, "market_condition": "ranging", "price_change_24h": 0.77, "funding_sentiment": "neutral", "orderbook_imbalance": 39.1}, "reason": "Funding 0.001% нейтральный | Long 69% - много лонгов | 📗 Стакан: давление покупателей (+39%) | Momentum: +0.8% за 24ч", "weight": 0.25, "confidence": 0.35, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:44:15.658302	\N	\N	\N	\N	\N	f	\N	f
55	14	\N	SOL	SHORT	129.76	130.08	\N	131.09	127.76	153.38	1	-0.37824907521580853	-0.24660912453762454	OPEN		\N	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": -0.00009148, "change": 0, "signal": "neutral", "description": "Нормальный FR (-0.0091%)"}, {"name": "Open Interest", "value": 5542380.9, "change": -3.246321932668353, "signal": "neutral", "description": "OI стабилен (-3.2%)"}, {"name": "Long/Short Ratio", "value": 4.390835579514825, "change": 0, "signal": "bearish", "description": "L/S 4.39 - экстремальный перекос в лонги (81%)"}, {"name": "Volume Pressure", "value": 3.1346669416374517, "change": 0, "signal": "bearish", "description": "Давление продавцов (97% sell volume)"}], "last_update": "2026-01-22T11:42:00.061095", "funding_rate": {"trend": "falling", "avg_3d": 0.000011859583333333334, "avg_24h": 0.00002795666666666667, "current": -0.00009148, "history": [-0.00010193, 0.0000858, 0.0001, -0.00000046, 0.00002061, 0.00002253, 0.0001, 0.00006149]}, "liquidations": {"pressure": "sell", "dominant_side": "sellers", "buy_volume_percent": 3.1346669416374517, "large_trades_count": 7, "sell_volume_percent": 96.86533305836255}, "open_interest": {"trend": "decreasing", "current": 5542380.9, "history": [5542380.9, 5534778.5, 5546772.8, 5505441.59999999, 5484907.8, 5475480.2, 5481989.8, 5483620.2, 5490456.0, 5409606.8, 5368431.2, 5383888.8], "change_1h": 0.0, "change_24h": -3.246321932668353}, "whale_sentiment": "Киты распределяют (Distribution)", "long_short_ratio": {"ratio": 4.390835579514825, "dominant": "longs", "long_percent": 81.45, "short_percent": 18.55}}, "reason": "Киты распределяют (Distribution)", "weight": 0.2, "confidence": 0.73, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 6, "bullish_tf": 0, "timeframes": {"1": {"trend": "bearish", "strength": 36.915887850467286, "indicators_count": 14}, "5": {"trend": "bearish", "strength": 36.915887850467286, "indicators_count": 14}, "D": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "15": {"trend": "bearish", "strength": 36.915887850467286, "indicators_count": 14}, "60": {"trend": "bearish", "strength": 36.915887850467286, "indicators_count": 14}, "240": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}}, "support_levels": [129.55, 129.34, 129.16], "top_indicators": [{"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "RSI 14", "value": 37.64705882352935, "signal": "weak_buy", "description": "RSI 37.6 - Нейтральная зона"}, {"name": "MACD", "value": -0.03409550393968902, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "RSI 14", "value": 37.64705882352935, "signal": "weak_buy", "description": "RSI 37.6 - Нейтральная зона"}, {"name": "MACD", "value": -0.03409550393968902, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}], "resistance_levels": [131.23, 132.14, 134.06], "indicators_analyzed": 84}, "reason": "SELL", "weight": 0.3, "confidence": 0.88, "signal_type": "bearish"}, "market_data": {"data": {"price": 129.79, "long_ratio": 81.5, "short_ratio": 18.6, "buy_pressure": "neutral", "funding_rate": -0.0091, "market_condition": "ranging", "price_change_24h": 1.82, "funding_sentiment": "neutral", "orderbook_imbalance": 1.9}, "reason": "Funding -0.009% нейтральный | ⚠️ Long 81% - толпа в лонгах, риск дампа | 📊 Стакан: баланс (+2%) | Momentum: +1.8% за 24ч", "weight": 0.25, "confidence": 0.52, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:42:30.558286	\N	\N	\N	\N	\N	f	\N	f
52	14	\N	XRP	LONG	1.9483	1.9346	\N	1.93	1.98	187.66	1	-1.3195821998665334	-0.7031771287789265	OPEN		\N	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": -0.00001259, "change": 0, "signal": "neutral", "description": "Нормальный FR (-0.0013%)"}, {"name": "Open Interest", "value": 150862182.6, "change": 0.6313118673877145, "signal": "neutral", "description": "OI стабилен (+0.6%)"}, {"name": "Long/Short Ratio", "value": 3.688232536333802, "change": 0, "signal": "bearish", "description": "L/S 3.69 - экстремальный перекос в лонги (79%)"}, {"name": "Volume Pressure", "value": 36.856454142587964, "change": 0, "signal": "bearish", "description": "Давление продавцов (63% sell volume)"}], "last_update": "2026-01-22T11:34:22.118349", "funding_rate": {"trend": "falling", "avg_3d": 0.000039112916666666666, "avg_24h": 0.000045073333333333334, "current": -0.00001259, "history": [-0.000008, 0.0001, 0.00004322, 0.00004994, 0.00000859, 0.00005103, 0.0000096, 0.0001]}, "liquidations": {"pressure": "sell", "dominant_side": "sellers", "buy_volume_percent": 36.856454142587964, "large_trades_count": 6, "sell_volume_percent": 63.143545857412036}, "open_interest": {"trend": "stable", "current": 150862182.6, "history": [150862182.6, 150824690.2, 150654829.0, 150695014.6, 151201767.2, 151406954.5, 151934025.0, 152153017.4, 152533980.8, 150546065.6, 150369116.7, 151684279.4], "change_1h": 0.0, "change_24h": 0.6313118673877145}, "whale_sentiment": "Киты распределяют (Distribution)", "long_short_ratio": {"ratio": 3.688232536333802, "dominant": "longs", "long_percent": 78.67, "short_percent": 21.33}}, "reason": "Киты распределяют (Distribution)", "weight": 0.2, "confidence": 0.73, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 0, "bullish_tf": 6, "timeframes": {"1": {"trend": "bullish", "strength": 46.09222553147807, "indicators_count": 14}, "5": {"trend": "bullish", "strength": 46.09222553147807, "indicators_count": 14}, "D": {"trend": "bullish", "strength": 40.039711067748634, "indicators_count": 14}, "15": {"trend": "bullish", "strength": 46.09222553147807, "indicators_count": 14}, "60": {"trend": "bullish", "strength": 46.09222553147807, "indicators_count": 14}, "240": {"trend": "bullish", "strength": 40.039711067748634, "indicators_count": 14}}, "support_levels": [1.9422, 1.9392, 1.9194], "top_indicators": [{"name": "RSI 14", "value": 36.372646184340894, "signal": "weak_buy", "description": "RSI 36.4 - Нейтральная зона"}, {"name": "MACD", "value": -0.000760242194153311, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "RSI 14", "value": 36.372646184340894, "signal": "weak_buy", "description": "RSI 36.4 - Нейтральная зона"}, {"name": "MACD", "value": -0.000760242194153311, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "RSI 14", "value": 36.372646184340894, "signal": "weak_buy", "description": "RSI 36.4 - Нейтральная зона"}, {"name": "MACD", "value": -0.000760242194153311, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "RSI 14", "value": 36.372646184340894, "signal": "weak_buy", "description": "RSI 36.4 - Нейтральная зона"}, {"name": "MACD", "value": -0.000760242194153311, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "RSI 14", "value": 36.372646184340894, "signal": "weak_buy", "description": "RSI 36.4 - Нейтральная зона"}, {"name": "MACD", "value": -0.0007591238563146811, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}], "resistance_levels": [1.96, 1.9606, 1.9738], "indicators_analyzed": 84}, "reason": "BUY", "weight": 0.3, "confidence": 0.89, "signal_type": "bullish"}, "market_data": {"data": {"price": 1.9473, "long_ratio": 78.7, "short_ratio": 21.3, "buy_pressure": "neutral", "funding_rate": -0.0013, "market_condition": "ranging", "price_change_24h": 2.26, "funding_sentiment": "neutral", "orderbook_imbalance": 0.8}, "reason": "Funding -0.001% нейтральный | ⚠️ Long 79% - толпа в лонгах, риск дампа | 📊 Стакан: баланс (+1%) | Momentum: +2.3% за 24ч", "weight": 0.25, "confidence": 0.52, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:34:52.556614	\N	\N	\N	\N	\N	f	\N	f
51	14	\N	ETH	SHORT	2989.11	2992.73	\N	3020.22	2942.45	214.93	1	-0.2602937329171481	-0.1211062824720365	OPEN		\N	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": 0.00008187, "change": 0, "signal": "neutral", "description": "Нормальный FR (0.0082%)"}, {"name": "Open Interest", "value": 729754.94, "change": 1.5717352361593262, "signal": "neutral", "description": "OI стабилен (+1.6%)"}, {"name": "Long/Short Ratio", "value": 3.382120946538125, "change": 0, "signal": "bearish", "description": "L/S 3.38 - экстремальный перекос в лонги (77%)"}, {"name": "Volume Pressure", "value": 58.11447811447811, "change": 0, "signal": "neutral", "description": "Баланс объёмов (58%/42%)"}], "last_update": "2026-01-22T11:33:39.019759", "funding_rate": {"trend": "falling", "avg_3d": 0.00003487041666666667, "avg_24h": 0.00007753333333333334, "current": 0.00008187, "history": [0.00008773, 0.0001, 0.00004487, 0.00001129, 0.00005677, -0.00002464, -0.00003158, 0.00001546]}, "liquidations": {"pressure": "neutral", "dominant_side": "buyers", "buy_volume_percent": 58.11447811447811, "large_trades_count": 4, "sell_volume_percent": 41.88552188552189}, "open_interest": {"trend": "stable", "current": 729754.94, "history": [729754.94, 725946.55, 723341.53, 719980.36, 718397.92, 716656.65, 716713.88, 722649.02, 726424.58, 723247.48, 710881.67, 712703.79], "change_1h": 0.0, "change_24h": 1.5717352361593262}, "whale_sentiment": "Умеренное распределение", "long_short_ratio": {"ratio": 3.382120946538125, "dominant": "longs", "long_percent": 77.18, "short_percent": 22.82}}, "reason": "Умеренное распределение", "weight": 0.2, "confidence": 0.57, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 6, "bullish_tf": 0, "timeframes": {"1": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "5": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "D": {"trend": "bearish", "strength": 49.065420560747654, "indicators_count": 14}, "15": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "60": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "240": {"trend": "bearish", "strength": 49.065420560747654, "indicators_count": 14}}, "support_levels": [2980.01, 2972.53, 2905.79], "top_indicators": [{"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "RSI 14", "value": 38.40072283713583, "signal": "weak_buy", "description": "RSI 38.4 - Нейтральная зона"}, {"name": "MACD", "value": -0.013302378106996748, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}], "resistance_levels": [3002.68, 3026.8, 3038.51], "indicators_analyzed": 84}, "reason": "SELL", "weight": 0.3, "confidence": 0.89, "signal_type": "bearish"}, "market_data": {"data": {"price": 2990.44, "long_ratio": 77.2, "short_ratio": 22.8, "buy_pressure": "buy", "funding_rate": 0.0082, "market_condition": "ranging", "price_change_24h": 0.75, "funding_sentiment": "neutral", "orderbook_imbalance": 24.3}, "reason": "Funding 0.008% нейтральный | ⚠️ Long 77% - толпа в лонгах, риск дампа | 📗 Стакан: давление покупателей (+24%) | Momentum: +0.8% за 24ч", "weight": 0.25, "confidence": 0.45, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:34:09.558196	\N	\N	\N	\N	\N	f	\N	f
50	1	\N	ETH	SHORT	2989.74	2946.61	2942.2	3019.66	2944.86	85.97	1	1.367013118197568	1.5901048251687426	TAKE_PROFIT		Take Profit reached at $2942.20	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": 0.00007696, "change": 0, "signal": "neutral", "description": "Нормальный FR (0.0077%)"}, {"name": "Open Interest", "value": 729754.94, "change": 1.5717352361593262, "signal": "neutral", "description": "OI стабилен (+1.6%)"}, {"name": "Long/Short Ratio", "value": 3.382120946538125, "change": 0, "signal": "bearish", "description": "L/S 3.38 - экстремальный перекос в лонги (77%)"}, {"name": "Volume Pressure", "value": 57.648725212464605, "change": 0, "signal": "neutral", "description": "Баланс объёмов (58%/42%)"}], "last_update": "2026-01-22T11:26:02.709948", "funding_rate": {"trend": "falling", "avg_3d": 0.00003487041666666667, "avg_24h": 0.00007753333333333334, "current": 0.00007696, "history": [0.00008773, 0.0001, 0.00004487, 0.00001129, 0.00005677, -0.00002464, -0.00003158, 0.00001546]}, "liquidations": {"pressure": "neutral", "dominant_side": "buyers", "buy_volume_percent": 57.648725212464605, "large_trades_count": 5, "sell_volume_percent": 42.351274787535395}, "open_interest": {"trend": "stable", "current": 729754.94, "history": [729754.94, 725946.55, 723341.53, 719980.36, 718397.92, 716656.65, 716713.88, 722649.02, 726424.58, 723247.48, 710881.67, 712703.79], "change_1h": 0.0, "change_24h": 1.5717352361593262}, "whale_sentiment": "Умеренное распределение", "long_short_ratio": {"ratio": 3.382120946538125, "dominant": "longs", "long_percent": 77.18, "short_percent": 22.82}}, "reason": "Умеренное распределение", "weight": 0.2, "confidence": 0.57, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 6, "bullish_tf": 0, "timeframes": {"1": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "5": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "D": {"trend": "bearish", "strength": 49.065420560747654, "indicators_count": 14}, "15": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "60": {"trend": "bearish", "strength": 42.99065420560747, "indicators_count": 14}, "240": {"trend": "bearish", "strength": 49.065420560747654, "indicators_count": 14}}, "support_levels": [2980.01, 2972.53, 2905.79], "top_indicators": [{"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "RSI 14", "value": 38.21298117448732, "signal": "weak_buy", "description": "RSI 38.2 - Нейтральная зона"}, {"name": "MACD", "value": -0.06882374562821125, "signal": "sell", "description": "MACD медвежий, гистограмма падает"}], "resistance_levels": [3002.68, 3026.8, 3038.51], "indicators_analyzed": 84}, "reason": "SELL", "weight": 0.3, "confidence": 0.89, "signal_type": "bearish"}, "market_data": {"data": {"price": 2989.57, "long_ratio": 77.2, "short_ratio": 22.8, "buy_pressure": "buy", "funding_rate": 0.0077, "market_condition": "ranging", "price_change_24h": 0.68, "funding_sentiment": "neutral", "orderbook_imbalance": 22.5}, "reason": "Funding 0.008% нейтральный | ⚠️ Long 77% - толпа в лонгах, риск дампа | 📗 Стакан: давление покупателей (+23%) | Momentum: +0.7% за 24ч", "weight": 0.25, "confidence": 0.45, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:26:33.558146	2026-01-22 14:48:28.038571	\N	\N	\N	\N	f	\N	f
47	1	\N	LINK	SHORT	12.41	12.24	12.2	12.54	12.22	187.94	1	3.1802900886382077	1.692183722804197	TAKE_PROFIT		Take Profit reached at $12.20	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": 0.0001, "change": 0, "signal": "neutral", "description": "Нормальный FR (0.0100%)"}, {"name": "Open Interest", "value": 5413693.5, "change": -1.104948970991171, "signal": "neutral", "description": "OI стабилен (-1.1%)"}, {"name": "Long/Short Ratio", "value": 2.7037037037037033, "change": 0, "signal": "bearish", "description": "L/S 2.70 - экстремальный перекос в лонги (73%)"}, {"name": "Volume Pressure", "value": 23.45557815019984, "change": 0, "signal": "bearish", "description": "Давление продавцов (77% sell volume)"}], "last_update": "2026-01-22T11:22:47.872433", "funding_rate": {"trend": "falling", "avg_3d": 0.000033726250000000006, "avg_24h": 0.00009793333333333333, "current": 0.0001, "history": [0.0001, 0.0001, 0.0000938, -0.00004688, -0.00000417, 0.0001, 0.00009939, 0.00000762]}, "liquidations": {"pressure": "sell", "dominant_side": "sellers", "buy_volume_percent": 23.45557815019984, "large_trades_count": 3, "sell_volume_percent": 76.54442184980016}, "open_interest": {"trend": "stable", "current": 5413693.5, "history": [5413693.5, 5395289.0, 5385956.0, 5348406.0, 5360526.0, 5378977.0, 5389005.0, 5379781.7, 5358264.4, 5363235.4, 5337908.59999999, 5338423.09999999], "change_1h": 0.0, "change_24h": -1.104948970991171}, "whale_sentiment": "Киты распределяют (Distribution)", "long_short_ratio": {"ratio": 2.7037037037037033, "dominant": "longs", "long_percent": 73.0, "short_percent": 27.0}}, "reason": "Киты распределяют (Distribution)", "weight": 0.2, "confidence": 0.73, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 6, "bullish_tf": 0, "timeframes": {"1": {"trend": "bearish", "strength": 44.392523364485974, "indicators_count": 14}, "5": {"trend": "bearish", "strength": 44.392523364485974, "indicators_count": 14}, "D": {"trend": "bearish", "strength": 50.467289719626166, "indicators_count": 14}, "15": {"trend": "bearish", "strength": 44.392523364485974, "indicators_count": 14}, "60": {"trend": "bearish", "strength": 44.392523364485974, "indicators_count": 14}, "240": {"trend": "bearish", "strength": 50.467289719626166, "indicators_count": 14}}, "support_levels": [12.41, 12.4, 12.37], "top_indicators": [{"name": "MACD", "value": -0.0029729618189089195, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.0029729618189089195, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.0029729618189089195, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.0029729618189089195, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.0029788147499195325, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.0029788147499195325, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "EMA Analysis", "value": -6.0, "signal": "strong_sell", "description": "ниже EMA200"}, {"name": "RSI 14", "value": 36.98630136986303, "signal": "weak_buy", "description": "RSI 37.0 - Нейтральная зона"}, {"name": "RSI 14", "value": 36.98630136986303, "signal": "weak_buy", "description": "RSI 37.0 - Нейтральная зона"}], "resistance_levels": [12.47, 12.49, 12.55], "indicators_analyzed": 84}, "reason": "SELL", "weight": 0.3, "confidence": 0.89, "signal_type": "bearish"}, "market_data": {"data": {"price": 12.42, "long_ratio": 73.0, "short_ratio": 27.0, "buy_pressure": "strong_buy", "funding_rate": 0.01, "market_condition": "ranging", "price_change_24h": 0.98, "funding_sentiment": "neutral", "orderbook_imbalance": 31.4}, "reason": "Funding 0.010% нейтральный | ⚠️ Long 73% - толпа в лонгах, риск дампа | 📗 Стакан: давление покупателей (+31%) | Momentum: +1.0% за 24ч", "weight": 0.25, "confidence": 0.45, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:23:19.658311	2026-01-22 15:24:17.107633	\N	\N	\N	\N	f	\N	f
48	1	\N	ADA	LONG	0.3636	0.3608	0.3596	0.36	0.37	139.68	1	-1.5366336633663382	-1.1001100110011013	STOPPED		Stop Loss triggered at $0.36	{"news": {"data": {"error": "No news available", "news_count": 0, "news_items": [], "news_sources": [], "neutral_count": 0, "important_news": [], "negative_count": 0, "positive_count": 0, "sentiment_trend": "neutral", "overall_sentiment": 0}, "reason": "News sentiment: 0.00", "weight": 0.15, "confidence": 0.3, "signal_type": "neutral"}, "whale": {"data": {"metrics": [{"name": "Funding Rate", "value": -0.00006838, "change": 0, "signal": "neutral", "description": "Нормальный FR (-0.0068%)"}, {"name": "Open Interest", "value": 212340144.0, "change": 0.3938102213226238, "signal": "neutral", "description": "OI стабилен (+0.4%)"}, {"name": "Long/Short Ratio", "value": 2.4674063800277395, "change": 0, "signal": "bearish", "description": "L/S 2.47 - экстремальный перекос в лонги (71%)"}, {"name": "Volume Pressure", "value": 87.84404907048757, "change": 0, "signal": "bullish", "description": "Давление покупателей (88% buy volume)"}], "last_update": "2026-01-22T11:23:24.276428", "funding_rate": {"trend": "falling", "avg_3d": 0.000021424166666666667, "avg_24h": 0.00006450333333333334, "current": -0.00006838, "history": [0.00005788, 0.0001, 0.00003563, 0.0001, -0.00005946, 0.00002341, -0.00001688, 0.0001]}, "liquidations": {"pressure": "buy", "dominant_side": "buyers", "buy_volume_percent": 87.84404907048757, "large_trades_count": 5, "sell_volume_percent": 12.155950929512429}, "open_interest": {"trend": "stable", "current": 212340144.0, "history": [212340144.0, 211882468.0, 211904581.0, 209060118.0, 208014397.0, 208158402.0, 207260940.0, 205061352.0, 205378500.0, 205314476.0, 206079732.0, 206249970.0], "change_1h": 0.0, "change_24h": 0.3938102213226238}, "whale_sentiment": "Нейтральная активность", "long_short_ratio": {"ratio": 2.4674063800277395, "dominant": "longs", "long_percent": 71.16, "short_percent": 28.84}}, "reason": "Нейтральная активность", "weight": 0.2, "confidence": 0.52, "signal_type": "neutral"}, "sentiment": {"data": {"trend": "worsening", "avg_30d": 31.2, "change_7d": -41, "change_24h": -4, "fear_greed": 20, "is_extreme": true, "extreme_type": "extreme_fear", "classification": "Extreme Fear", "days_in_extreme": 1}, "reason": "😱 Extreme Fear (20) - Отличная возможность для входа | 📉 Настроение ухудшается | ⚡ Начало Extreme Fear (1 день)", "weight": 0.1, "confidence": 0.75, "signal_type": "neutral"}, "technical": {"data": {"patterns": [], "bearish_tf": 0, "bullish_tf": 6, "timeframes": {"1": {"trend": "bullish", "strength": 18.999171891636013, "indicators_count": 14}, "5": {"trend": "bullish", "strength": 18.999171891636013, "indicators_count": 14}, "D": {"trend": "bullish", "strength": 16.743562443313927, "indicators_count": 14}, "15": {"trend": "bullish", "strength": 18.999171891636013, "indicators_count": 14}, "60": {"trend": "bullish", "strength": 18.999171891636013, "indicators_count": 14}, "240": {"trend": "bullish", "strength": 16.743562443313927, "indicators_count": 14}}, "support_levels": [0.3634, 0.3628, 0.3609], "top_indicators": [{"name": "MACD", "value": -0.00025570235496633715, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00025570235496633715, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00025570235496633715, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00025570235496633715, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00025519475681823334, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "MACD", "value": -0.00025519475681823334, "signal": "strong_sell", "description": "MACD медвежий, гистограмма падает"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}, {"name": "Pivot Points", "value": -2.0, "signal": "strong_sell", "description": "Цена ниже S2"}], "resistance_levels": [0.3642, 0.3654, 0.3664], "indicators_analyzed": 84}, "reason": "WEAK BUY", "weight": 0.3, "confidence": 0.84, "signal_type": "bullish"}, "market_data": {"data": {"price": 0.3639, "long_ratio": 71.2, "short_ratio": 28.8, "buy_pressure": "buy", "funding_rate": -0.0068, "market_condition": "ranging", "price_change_24h": 1.7, "funding_sentiment": "neutral", "orderbook_imbalance": 19.7}, "reason": "Funding -0.007% нейтральный | ⚠️ Long 71% - толпа в лонгах, риск дампа | 📗 Стакан: давление покупателей (+20%) | Momentum: +1.7% за 24ч", "weight": 0.25, "confidence": 0.45, "signal_type": "neutral"}}	SCALPING	2026-01-22 11:23:55.555182	2026-01-22 14:35:45.058781	\N	\N	\N	\N	f	\N	f
\.


--
-- Data for Name: subscriptions; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.subscriptions (id, user_id, plan, price, started_at, expires_at, is_active, payment_id, created_at) FROM stdin;
\.


--
-- Data for Name: trade_signals; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.trade_signals (id, symbol, direction, score, confidence, strength, entry_price, stop_loss, take_profit, risk_percent, risk_reward_ratio, trading_mode, trigger_type, modules_data, ai_reasoning, is_urgent, is_executed, expires_at, created_at) FROM stdin;
\.


--
-- Data for Name: trades; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.trades (id, user_id, position_id, symbol, direction, entry_price, exit_price, stop_loss, take_profit, size_usd, leverage, pnl, pnl_percent, is_winner, exit_type, entry_reason, exit_reason, modules_snapshot, technical_correct, market_data_correct, news_correct, sentiment_correct, whale_correct, trading_mode, opened_at, closed_at, duration_minutes) FROM stdin;
12	1	6	SOL	LONG	130.07	128.77	128.8	131.97	202.94	1	-2.0283078342430736	-0.9994618282463159	f	STOPPED		Stop Loss triggered at $128.77	{}	\N	\N	\N	\N	\N	SCALPING	2026-01-22 00:32:29.56567	2026-01-22 14:23:53.900299	831
13	1	48	ADA	LONG	0.3636	0.3596	0.36	0.37	139.68	1	-1.5366336633663382	-1.1001100110011013	f	STOPPED		Stop Loss triggered at $0.36	{}	\N	\N	\N	\N	\N	SCALPING	2026-01-22 11:23:55.555182	2026-01-22 14:35:45.058781	191
14	1	49	AVAX	SHORT	12.4	12.21	12.53	12.21	121.03	1	1.854491935483866	1.532258064516125	t	TAKE_PROFIT		Take Profit reached at $12.21	{}	\N	\N	\N	\N	\N	SCALPING	2026-01-22 11:24:31.553876	2026-01-22 14:36:15.783995	191
15	1	50	ETH	SHORT	2989.74	2942.2	3019.66	2944.86	85.97	1	1.367013118197568	1.5901048251687426	t	TAKE_PROFIT		Take Profit reached at $2942.20	{}	\N	\N	\N	\N	\N	SCALPING	2026-01-22 11:26:33.558146	2026-01-22 14:48:28.038571	201
16	1	47	LINK	SHORT	12.41	12.2	12.54	12.22	187.94	1	3.1802900886382077	1.692183722804197	t	TAKE_PROFIT		Take Profit reached at $12.20	{}	\N	\N	\N	\N	\N	SCALPING	2026-01-22 11:23:19.658311	2026-01-22 15:24:17.107633	240
\.


--
-- Data for Name: trading_settings; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.trading_settings (id, user_id, trading_mode, symbols, is_active, max_positions, risk_per_trade, daily_loss_limit, notifications_enabled, created_at, updated_at, work_mode, max_trades_per_session, take_profit_multiplier, stop_loss_atr_multiplier, trailing_stop_enabled, trailing_stop_percent, execution_mode, leverage, bybit_api_key_encrypted, bybit_api_secret_encrypted, bybit_testnet, bybit_connected, bybit_balance, bybit_last_check, notification_min_score, notification_min_confidence, notify_new_signals, notify_position_open, notify_position_close, notify_stop_loss, notify_take_profit) FROM stdin;
2	1	SCALPING	{BTC}	f	5	4	5.5	t	2026-01-21 03:39:14.30147	2026-01-25 15:51:23.118612	signals	9	2.00	1.50	t	1.00	virtual	4	XnOks7DODZ45PMPvFg	L2X4KevSi6i4RVNv5l9HR9SqX3AM741n1bRd	t	t	0.00000000	2026-01-25 15:51:57.372224	60	0.70	t	t	t	t	t
9	14	SWING	{ETH,BTC,SOL}	t	5	2	5	t	2026-01-21 04:29:45.78745	2026-01-22 12:55:37.242632	signals	10	2.00	1.50	f	1.50	virtual	1	\N	\N	t	f	0.00000000	\N	60	0.70	t	t	t	t	t
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: gen_user
--

COPY public.users (id, telegram_id, username, first_name, is_premium, premium_until, analyses_today, last_analysis_date, created_at, updated_at, last_name, language_code) FROM stdin;
1	7405476493	dstarikovd	𝕯𝖊𝖓𝖎𝖘	f	\N	3	2026-01-21	2026-01-20 22:44:25.105293	2026-01-25 15:51:57.370053		ru
14	999999999	demo_user	Demo	f	\N	0	\N	2026-01-21 03:08:54.795716	2026-01-23 03:21:38.392687	User	ru
\.


--
-- Name: alerts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.alerts_id_seq', 1, false);


--
-- Name: analyses_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.analyses_id_seq', 6, true);


--
-- Name: daily_stats_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.daily_stats_id_seq', 7, true);


--
-- Name: module_accuracy_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.module_accuracy_id_seq', 1, false);


--
-- Name: payment_history_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.payment_history_id_seq', 1, false);


--
-- Name: payment_invoices_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.payment_invoices_id_seq', 1, false);


--
-- Name: positions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.positions_id_seq', 58, true);


--
-- Name: subscriptions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.subscriptions_id_seq', 1, false);


--
-- Name: trade_signals_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.trade_signals_id_seq', 5, true);


--
-- Name: trades_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.trades_id_seq', 16, true);


--
-- Name: trading_settings_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.trading_settings_id_seq', 67, true);


--
-- Name: users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: gen_user
--

SELECT pg_catalog.setval('public.users_id_seq', 14, true);


--
-- Name: alerts alerts_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT alerts_pkey PRIMARY KEY (id);


--
-- Name: analyses analyses_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.analyses
    ADD CONSTRAINT analyses_pkey PRIMARY KEY (id);


--
-- Name: daily_stats daily_stats_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.daily_stats
    ADD CONSTRAINT daily_stats_pkey PRIMARY KEY (id);


--
-- Name: daily_stats daily_stats_user_id_date_key; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.daily_stats
    ADD CONSTRAINT daily_stats_user_id_date_key UNIQUE (user_id, date);


--
-- Name: module_accuracy module_accuracy_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.module_accuracy
    ADD CONSTRAINT module_accuracy_pkey PRIMARY KEY (id);


--
-- Name: module_accuracy module_accuracy_user_id_module_name_period_key; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.module_accuracy
    ADD CONSTRAINT module_accuracy_user_id_module_name_period_key UNIQUE (user_id, module_name, period);


--
-- Name: payment_history payment_history_invoice_id_key; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.payment_history
    ADD CONSTRAINT payment_history_invoice_id_key UNIQUE (invoice_id);


--
-- Name: payment_history payment_history_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.payment_history
    ADD CONSTRAINT payment_history_pkey PRIMARY KEY (id);


--
-- Name: payment_invoices payment_invoices_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.payment_invoices
    ADD CONSTRAINT payment_invoices_pkey PRIMARY KEY (id);


--
-- Name: positions positions_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.positions
    ADD CONSTRAINT positions_pkey PRIMARY KEY (id);


--
-- Name: subscriptions subscriptions_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.subscriptions
    ADD CONSTRAINT subscriptions_pkey PRIMARY KEY (id);


--
-- Name: trade_signals trade_signals_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trade_signals
    ADD CONSTRAINT trade_signals_pkey PRIMARY KEY (id);


--
-- Name: trades trades_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trades
    ADD CONSTRAINT trades_pkey PRIMARY KEY (id);


--
-- Name: trading_settings trading_settings_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trading_settings
    ADD CONSTRAINT trading_settings_pkey PRIMARY KEY (id);


--
-- Name: trading_settings trading_settings_user_id_key; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trading_settings
    ADD CONSTRAINT trading_settings_user_id_key UNIQUE (user_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: users users_telegram_id_key; Type: CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_telegram_id_key UNIQUE (telegram_id);


--
-- Name: idx_alerts_active; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_alerts_active ON public.alerts USING btree (is_active);


--
-- Name: idx_alerts_user_id; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_alerts_user_id ON public.alerts USING btree (user_id);


--
-- Name: idx_analyses_created_at; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_analyses_created_at ON public.analyses USING btree (created_at);


--
-- Name: idx_analyses_symbol; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_analyses_symbol ON public.analyses USING btree (symbol);


--
-- Name: idx_analyses_user_id; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_analyses_user_id ON public.analyses USING btree (user_id);


--
-- Name: idx_daily_stats_user_date; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_daily_stats_user_date ON public.daily_stats USING btree (user_id, date);


--
-- Name: idx_positions_status; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_positions_status ON public.positions USING btree (status);


--
-- Name: idx_positions_symbol; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_positions_symbol ON public.positions USING btree (symbol);


--
-- Name: idx_positions_user; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_positions_user ON public.positions USING btree (user_id);


--
-- Name: idx_positions_user_open; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_positions_user_open ON public.positions USING btree (user_id, status) WHERE ((status)::text = 'OPEN'::text);


--
-- Name: idx_positions_user_status; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_positions_user_status ON public.positions USING btree (user_id, status);


--
-- Name: idx_settings_user; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_settings_user ON public.trading_settings USING btree (user_id);


--
-- Name: idx_signals_created; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_signals_created ON public.trade_signals USING btree (created_at);


--
-- Name: idx_signals_symbol; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_signals_symbol ON public.trade_signals USING btree (symbol);


--
-- Name: idx_signals_urgent; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_signals_urgent ON public.trade_signals USING btree (is_urgent) WHERE (is_urgent = true);


--
-- Name: idx_subscriptions_active; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_subscriptions_active ON public.subscriptions USING btree (is_active, expires_at);


--
-- Name: idx_subscriptions_user_id; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_subscriptions_user_id ON public.subscriptions USING btree (user_id);


--
-- Name: idx_trades_closed; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_trades_closed ON public.trades USING btree (closed_at);


--
-- Name: idx_trades_symbol; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_trades_symbol ON public.trades USING btree (symbol);


--
-- Name: idx_trades_user; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_trades_user ON public.trades USING btree (user_id);


--
-- Name: idx_trades_user_date; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_trades_user_date ON public.trades USING btree (user_id, closed_at);


--
-- Name: idx_trades_winner; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_trades_winner ON public.trades USING btree (is_winner);


--
-- Name: idx_users_premium; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_users_premium ON public.users USING btree (is_premium, premium_until);


--
-- Name: idx_users_telegram_id; Type: INDEX; Schema: public; Owner: gen_user
--

CREATE INDEX idx_users_telegram_id ON public.users USING btree (telegram_id);


--
-- Name: alerts alerts_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT alerts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(telegram_id) ON DELETE CASCADE;


--
-- Name: analyses analyses_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.analyses
    ADD CONSTRAINT analyses_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(telegram_id) ON DELETE CASCADE;


--
-- Name: daily_stats daily_stats_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.daily_stats
    ADD CONSTRAINT daily_stats_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: module_accuracy module_accuracy_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.module_accuracy
    ADD CONSTRAINT module_accuracy_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: positions positions_signal_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.positions
    ADD CONSTRAINT positions_signal_id_fkey FOREIGN KEY (signal_id) REFERENCES public.trade_signals(id);


--
-- Name: positions positions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.positions
    ADD CONSTRAINT positions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: subscriptions subscriptions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.subscriptions
    ADD CONSTRAINT subscriptions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(telegram_id) ON DELETE CASCADE;


--
-- Name: trades trades_position_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trades
    ADD CONSTRAINT trades_position_id_fkey FOREIGN KEY (position_id) REFERENCES public.positions(id);


--
-- Name: trades trades_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trades
    ADD CONSTRAINT trades_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: trading_settings trading_settings_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: gen_user
--

ALTER TABLE ONLY public.trading_settings
    ADD CONSTRAINT trading_settings_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict drv6IVbfaWl1tT6DQ70BwahUpp3fywhmusMOJ01H12JayZMhHtIvPjCeFB9GOCs

