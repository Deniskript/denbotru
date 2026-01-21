"""
Модуль 5: Whale Tracker (НОВЫЙ)
Отслеживание крупных транзакций и поведения китов
"""
import aiohttp
import logging
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class WhaleMetrics:
    """Метрики активности китов"""
    # Крупные транзакции за 24ч
    large_transactions_24h: int = 0
    total_volume_24h: float = 0  # в USD
    
    # Направление
    exchange_inflow: float = 0      # На биржи (возможные продажи)
    exchange_outflow: float = 0     # С бирж (накопление)
    net_flow: float = 0             # Чистый поток
    
    # Анализ
    whale_sentiment: str = "neutral"  # accumulating / distributing / neutral
    large_buys: int = 0
    large_sells: int = 0
    
    # Топ транзакции
    top_transactions: List[Dict] = None


class WhaleModule(BaseModule):
    """Модуль отслеживания китов"""
    
    name = "whale"
    weight = 0.20
    
    # Whale Alert API (бесплатный план)
    WHALE_ALERT_URL = "https://api.whale-alert.io/v1/transactions"
    
    # Минимальная сумма для "кита" по монетам
    WHALE_THRESHOLDS = {
        "BTC": 100,          # 100 BTC ~ $4-7M
        "ETH": 1000,         # 1000 ETH ~ $2-4M
        "BNB": 10000,        # 10000 BNB
        "SOL": 50000,        # 50000 SOL
        "XRP": 10000000,     # 10M XRP
        "ADA": 5000000,      # 5M ADA
        "DOGE": 50000000,    # 50M DOGE
        "MATIC": 5000000,    # 5M MATIC
        "LINK": 100000,      # 100K LINK
        "AVAX": 50000,       # 50K AVAX
    }
    
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self._session = None
    
    async def _get_session(self):
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Закрыть HTTP сессию"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        """Получить данные о китах"""
        metrics = WhaleMetrics()
        metrics.top_transactions = []
        
        # Если нет API ключа - используем эвристику на основе других данных
        if not self.api_key:
            return await self._get_estimated_whale_data(symbol)
        
        session = await self._get_session()
        
        try:
            # Запрос к Whale Alert API
            min_value = 1000000  # Минимум $1M
            
            params = {
                "api_key": self.api_key,
                "min_value": min_value,
                "currency": symbol.lower(),
                "start": int((datetime.now() - timedelta(hours=24)).timestamp())
            }
            
            async with session.get(self.WHALE_ALERT_URL, params=params) as resp:
                if resp.status != 200:
                    return {"metrics": metrics}
                
                data = await resp.json()
                transactions = data.get("transactions", [])
                
                metrics.large_transactions_24h = len(transactions)
                
                for tx in transactions:
                    amount_usd = tx.get("amount_usd", 0)
                    metrics.total_volume_24h += amount_usd
                    
                    from_type = tx.get("from", {}).get("owner_type", "unknown")
                    to_type = tx.get("to", {}).get("owner_type", "unknown")
                    
                    # Анализ направления
                    if from_type == "exchange" and to_type != "exchange":
                        # Вывод с биржи = накопление
                        metrics.exchange_outflow += amount_usd
                        metrics.large_buys += 1
                    elif from_type != "exchange" and to_type == "exchange":
                        # Ввод на биржу = возможная продажа
                        metrics.exchange_inflow += amount_usd
                        metrics.large_sells += 1
                    
                    # Сохраняем топ транзакции
                    if amount_usd > 5000000:  # > $5M
                        metrics.top_transactions.append({
                            "amount": tx.get("amount", 0),
                            "amount_usd": amount_usd,
                            "from": from_type,
                            "to": to_type,
                            "hash": tx.get("hash", "")[:16]
                        })
                
                # Чистый поток
                metrics.net_flow = metrics.exchange_outflow - metrics.exchange_inflow
                
                # Определяем sentiment китов
                metrics.whale_sentiment = self._determine_whale_sentiment(metrics)
                
                return {"metrics": metrics}
                
        except Exception as e:
            logger.error(f"Whale data fetch error: {e}")
            return {"metrics": metrics}
    
    async def _get_estimated_whale_data(self, symbol: str) -> Dict[str, Any]:
        """Эвристическая оценка без API (на основе volume и price action)"""
        metrics = WhaleMetrics()
        metrics.whale_sentiment = "unknown"
        
        # Здесь можно добавить анализ на основе:
        # - Аномального объёма
        # - Больших свечей
        # - Orderbook imbalance
        
        return {"metrics": metrics, "estimated": True}
    
    def _determine_whale_sentiment(self, metrics: WhaleMetrics) -> str:
        """Определить настроение китов"""
        if metrics.net_flow > 10000000:  # >$10M чистый отток с бирж
            return "strong_accumulation"
        elif metrics.net_flow > 5000000:
            return "accumulation"
        elif metrics.net_flow < -10000000:  # >$10M чистый приток на биржи
            return "strong_distribution"
        elif metrics.net_flow < -5000000:
            return "distribution"
        else:
            return "neutral"
    
    async def analyze(self, symbol: str) -> Signal:
        """Анализ активности китов"""
        data = await self.get_data(symbol)
        metrics: WhaleMetrics = data.get("metrics", WhaleMetrics())
        
        # Если нет данных
        if metrics.whale_sentiment == "unknown":
            return Signal(
                source=self.name,
                symbol=symbol,
                signal_type=SignalType.NEUTRAL,
                confidence=0.2,
                reason="🐋 Данные о китах недоступны",
                data={}
            )
        
        signals = []
        reasons = []
        
        # --- Анализ net flow ---
        flow_signal, flow_reason = self._analyze_net_flow(metrics)
        signals.append(flow_signal)
        reasons.append(flow_reason)
        
        # --- Анализ количества транзакций ---
        tx_signal, tx_reason = self._analyze_transaction_count(metrics)
        signals.append(tx_signal)
        if tx_reason:
            reasons.append(tx_reason)
        
        # --- Анализ соотношения buy/sell ---
        ratio_signal, ratio_reason = self._analyze_buy_sell_ratio(metrics)
        signals.append(ratio_signal)
        if ratio_reason:
            reasons.append(ratio_reason)
        
        # Итоговый сигнал
        avg_signal = sum(signals) / len(signals) if signals else 0
        
        if avg_signal > 0.5:
            signal_type = SignalType.BULLISH
        elif avg_signal < -0.5:
            signal_type = SignalType.BEARISH
        else:
            signal_type = SignalType.NEUTRAL
        
        confidence = min(abs(avg_signal) / 1.5 + 0.3, 0.85)
        
        output_data = {
            "transactions_24h": metrics.large_transactions_24h,
            "volume_24h_usd": round(metrics.total_volume_24h / 1000000, 2),  # в миллионах
            "exchange_inflow": round(metrics.exchange_inflow / 1000000, 2),
            "exchange_outflow": round(metrics.exchange_outflow / 1000000, 2),
            "net_flow": round(metrics.net_flow / 1000000, 2),
            "whale_sentiment": metrics.whale_sentiment,
            "large_buys": metrics.large_buys,
            "large_sells": metrics.large_sells
        }
        
        return Signal(
            source=self.name,
            symbol=symbol,
            signal_type=signal_type,
            confidence=confidence,
            reason=" | ".join([r for r in reasons if r]),
            data=output_data
        )
    
    def _analyze_net_flow(self, metrics: WhaleMetrics) -> Tuple[float, str]:
        """Анализ чистого потока"""
        net_flow_m = metrics.net_flow / 1000000  # в миллионах
        sentiment = metrics.whale_sentiment
        
        if sentiment == "strong_accumulation":
            return 1.5, f"🐋 Киты активно накапливают (+${net_flow_m:.1f}M с бирж)"
        elif sentiment == "accumulation":
            return 1.0, f"🐋 Киты накапливают (+${net_flow_m:.1f}M с бирж)"
        elif sentiment == "strong_distribution":
            return -1.5, f"🐋 Киты активно продают (${abs(net_flow_m):.1f}M на биржи)"
        elif sentiment == "distribution":
            return -1.0, f"🐋 Киты продают (${abs(net_flow_m):.1f}M на биржи)"
        else:
            return 0, f"🐋 Нейтральная активность китов"
    
    def _analyze_transaction_count(self, metrics: WhaleMetrics) -> Tuple[float, str]:
        """Анализ количества транзакций"""
        count = metrics.large_transactions_24h
        
        if count > 50:
            return 0.3, f"⚡ Высокая активность ({count} крупных транзакций)"
        elif count < 10:
            return -0.1, f"😴 Низкая активность ({count} транзакций)"
        return 0, ""
    
    def _analyze_buy_sell_ratio(self, metrics: WhaleMetrics) -> Tuple[float, str]:
        """Анализ соотношения покупок/продаж"""
        buys = metrics.large_buys
        sells = metrics.large_sells
        total = buys + sells
        
        if total < 5:
            return 0, ""
        
        buy_ratio = buys / total
        
        if buy_ratio > 0.7:
            return 0.8, f"📗 Киты покупают ({buys}/{total} транзакций)"
        elif buy_ratio < 0.3:
            return -0.8, f"📕 Киты продают ({sells}/{total} транзакций)"
        else:
            return 0, ""
