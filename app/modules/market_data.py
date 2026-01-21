"""
Модуль 2: Market Data (ПРОДВИНУТЫЙ)
Funding Rate, Open Interest, Long/Short Ratio, Liquidations, Orderbook Analysis
"""
import logging
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass
from .base import BaseModule, Signal, SignalType

logger = logging.getLogger(__name__)


@dataclass
class MarketMetrics:
    """Все рыночные метрики"""
    # Цена
    price: float = 0
    price_change_24h: float = 0
    volume_24h: float = 0
    
    # Funding Rate
    funding_rate: float = 0
    funding_rate_annualized: float = 0
    funding_sentiment: str = "neutral"  # bullish / bearish / neutral / extreme_bullish / extreme_bearish
    
    # Open Interest
    open_interest: float = 0
    oi_change_24h: float = 0
    oi_trend: str = "stable"  # rising / falling / stable
    
    # Long/Short Ratio
    long_ratio: float = 50
    short_ratio: float = 50
    ls_ratio: float = 1.0
    crowd_position: str = "balanced"  # long_heavy / short_heavy / balanced
    
    # Orderbook
    bid_volume: float = 0
    ask_volume: float = 0
    orderbook_imbalance: float = 0  # -100 to +100
    buy_pressure: str = "neutral"  # strong_buy / buy / neutral / sell / strong_sell
    
    # Контекст
    market_condition: str = "normal"  # trending / ranging / volatile


class MarketDataModule(BaseModule):
    """Продвинутый модуль рыночных данных"""
    
    name = "market_data"
    weight = 0.25
    
    def __init__(self, bybit_provider):
        self.provider = bybit_provider
    
    async def get_data(self, symbol: str) -> Dict[str, Any]:
        """Получить все рыночные данные"""
        metrics = MarketMetrics()
        
        # Базовые данные
        ticker = await self.provider.get_ticker(symbol)
        metrics.price = ticker.get("price", 0)
        metrics.price_change_24h = ticker.get("price_change_percent_24h", 0)
        metrics.volume_24h = ticker.get("volume_24h_usd", 0)
        
        # Funding Rate
        funding = await self.provider.get_funding_rate(symbol)
        metrics.funding_rate = funding.get("funding_rate_percent", 0)
        metrics.funding_rate_annualized = metrics.funding_rate * 3 * 365  # 3 раза в день * 365 дней
        metrics.funding_sentiment = self._analyze_funding(metrics.funding_rate)
        
        # Open Interest
        oi = await self.provider.get_open_interest(symbol)
        metrics.open_interest = oi.get("open_interest_value", 0)
        
        # Long/Short Ratio
        ls = await self.provider.get_long_short_ratio(symbol)
        metrics.long_ratio = ls.get("long_ratio", 50)
        metrics.short_ratio = ls.get("short_ratio", 50)
        metrics.ls_ratio = ls.get("long_short_ratio", 1.0)
        metrics.crowd_position = self._analyze_crowd_position(metrics.long_ratio)
        
        # Orderbook
        orderbook = await self.provider.get_orderbook(symbol, limit=50)
        metrics.bid_volume = orderbook.get("bid_volume", 0)
        metrics.ask_volume = orderbook.get("ask_volume", 0)
        
        if metrics.bid_volume + metrics.ask_volume > 0:
            metrics.orderbook_imbalance = ((metrics.bid_volume - metrics.ask_volume) / 
                                           (metrics.bid_volume + metrics.ask_volume)) * 100
        metrics.buy_pressure = self._analyze_orderbook(metrics.orderbook_imbalance)
        
        # Определяем состояние рынка
        metrics.market_condition = self._determine_market_condition(metrics)
        
        return {"metrics": metrics}
    
    async def analyze(self, symbol: str) -> Signal:
        """Анализ рыночных данных"""
        data = await self.get_data(symbol)
        
        if not data:
            return Signal(
                source=self.name,
                symbol=symbol,
                signal_type=SignalType.NEUTRAL,
                confidence=0.3,
                reason="Нет рыночных данных",
                data={}
            )
        
        metrics: MarketMetrics = data["metrics"]
        
        signals = []
        reasons = []
        
        # --- Funding Rate Analysis ---
        # Используем как КОНТР-ИНДИКАТОР
        funding_signal, funding_reason = self._analyze_funding_signal(metrics)
        signals.append(funding_signal)
        reasons.append(funding_reason)
        
        # --- Long/Short Ratio Analysis ---
        # Тоже контр-индикатор
        ls_signal, ls_reason = self._analyze_ls_signal(metrics)
        signals.append(ls_signal)
        reasons.append(ls_reason)
        
        # --- Orderbook Analysis ---
        ob_signal, ob_reason = self._analyze_orderbook_signal(metrics)
        signals.append(ob_signal)
        reasons.append(ob_reason)
        
        # --- Price Momentum ---
        momentum_signal, momentum_reason = self._analyze_momentum(metrics)
        signals.append(momentum_signal)
        reasons.append(momentum_reason)
        
        # Итоговый сигнал
        avg_signal = sum(signals) / len(signals) if signals else 0
        
        if avg_signal > 0.4:
            signal_type = SignalType.BULLISH
        elif avg_signal < -0.4:
            signal_type = SignalType.BEARISH
        else:
            signal_type = SignalType.NEUTRAL
        
        confidence = min(abs(avg_signal) / 1.5 + 0.3, 0.9)
        
        output_data = {
            "price": metrics.price,
            "price_change_24h": round(metrics.price_change_24h, 2),
            "funding_rate": round(metrics.funding_rate, 4),
            "funding_sentiment": metrics.funding_sentiment,
            "long_ratio": round(metrics.long_ratio, 1),
            "short_ratio": round(metrics.short_ratio, 1),
            "orderbook_imbalance": round(metrics.orderbook_imbalance, 1),
            "buy_pressure": metrics.buy_pressure,
            "market_condition": metrics.market_condition
        }
        
        return Signal(
            source=self.name,
            symbol=symbol,
            signal_type=signal_type,
            confidence=confidence,
            reason=" | ".join([r for r in reasons if r]),
            data=output_data
        )
    
    def _analyze_funding(self, funding_rate: float) -> str:
        """Классификация Funding Rate"""
        if funding_rate > 0.1:
            return "extreme_long"  # Очень много лонгов
        elif funding_rate > 0.03:
            return "long_heavy"
        elif funding_rate < -0.1:
            return "extreme_short"  # Очень много шортов
        elif funding_rate < -0.03:
            return "short_heavy"
        else:
            return "neutral"
    
    def _analyze_crowd_position(self, long_ratio: float) -> str:
        """Классификация позиции толпы"""
        if long_ratio > 65:
            return "extreme_long"
        elif long_ratio > 55:
            return "long_heavy"
        elif long_ratio < 35:
            return "extreme_short"
        elif long_ratio < 45:
            return "short_heavy"
        else:
            return "balanced"
    
    def _analyze_orderbook(self, imbalance: float) -> str:
        """Классификация давления в стакане"""
        if imbalance > 30:
            return "strong_buy"
        elif imbalance > 10:
            return "buy"
        elif imbalance < -30:
            return "strong_sell"
        elif imbalance < -10:
            return "sell"
        else:
            return "neutral"
    
    def _determine_market_condition(self, metrics: MarketMetrics) -> str:
        """Определить состояние рынка"""
        price_change = abs(metrics.price_change_24h)
        
        if price_change > 10:
            return "volatile"
        elif price_change > 5:
            return "trending"
        else:
            return "ranging"
    
    def _analyze_funding_signal(self, metrics: MarketMetrics) -> Tuple[float, str]:
        """
        Funding Rate как КОНТР-ИНДИКАТОР
        Много лонгов (высокий funding) = bearish (будет сквиз)
        Много шортов (негативный funding) = bullish (будет сквиз)
        """
        funding = metrics.funding_rate
        
        if funding > 0.1:
            return -1.5, f"⚠️ Funding {funding:.3f}% EXTREME - много лонгов, риск сквиза вниз"
        elif funding > 0.05:
            return -1.0, f"Funding {funding:.3f}% высокий - перекос в лонги"
        elif funding > 0.02:
            return -0.3, f"Funding {funding:.3f}% умеренно высокий"
        elif funding < -0.1:
            return 1.5, f"🔥 Funding {funding:.3f}% EXTREME - много шортов, вероятен сквиз вверх"
        elif funding < -0.05:
            return 1.0, f"Funding {funding:.3f}% негативный - перекос в шорты"
        elif funding < -0.02:
            return 0.3, f"Funding {funding:.3f}% слегка негативный"
        else:
            return 0, f"Funding {funding:.3f}% нейтральный"
    
    def _analyze_ls_signal(self, metrics: MarketMetrics) -> Tuple[float, str]:
        """
        Long/Short Ratio как КОНТР-ИНДИКАТОР
        Толпа часто ошибается - идём против неё
        """
        long_ratio = metrics.long_ratio
        
        if long_ratio > 70:
            return -1.3, f"⚠️ Long {long_ratio:.0f}% - толпа в лонгах, риск дампа"
        elif long_ratio > 60:
            return -0.7, f"Long {long_ratio:.0f}% - много лонгов"
        elif long_ratio < 30:
            return 1.3, f"🔥 Long {long_ratio:.0f}% - толпа в шортах, вероятен рост"
        elif long_ratio < 40:
            return 0.7, f"Long {long_ratio:.0f}% - много шортов"
        else:
            return 0, f"Long/Short {long_ratio:.0f}%/{metrics.short_ratio:.0f}% сбалансирован"
    
    def _analyze_orderbook_signal(self, metrics: MarketMetrics) -> Tuple[float, str]:
        """Анализ стакана заявок"""
        imbalance = metrics.orderbook_imbalance
        
        if imbalance > 40:
            return 0.8, f"📗 Стакан: сильное давление покупателей (+{imbalance:.0f}%)"
        elif imbalance > 15:
            return 0.4, f"📗 Стакан: давление покупателей (+{imbalance:.0f}%)"
        elif imbalance < -40:
            return -0.8, f"📕 Стакан: сильное давление продавцов ({imbalance:.0f}%)"
        elif imbalance < -15:
            return -0.4, f"📕 Стакан: давление продавцов ({imbalance:.0f}%)"
        else:
            return 0, f"📊 Стакан: баланс ({imbalance:+.0f}%)"
    
    def _analyze_momentum(self, metrics: MarketMetrics) -> Tuple[float, str]:
        """Анализ моментума"""
        change = metrics.price_change_24h
        
        if change > 10:
            return 0.5, f"🚀 Momentum: +{change:.1f}% за 24ч"
        elif change > 5:
            return 0.3, f"📈 Momentum: +{change:.1f}% за 24ч"
        elif change < -10:
            return -0.5, f"💥 Momentum: {change:.1f}% за 24ч"
        elif change < -5:
            return -0.3, f"📉 Momentum: {change:.1f}% за 24ч"
        else:
            return 0, f"Momentum: {change:+.1f}% за 24ч"
