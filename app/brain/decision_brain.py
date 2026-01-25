"""
Decision Brain - Главный мозг торгового бота
Полная реализация
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Dict, Optional, List
from datetime import datetime
from enum import Enum

from app.trading.strategies import SignalDirection
from app.brain.market_regime import market_regime_detector, MarketRegime, RegimeAnalysis
from app.brain.consensus_engine import consensus_engine, ConsensusType, ConsensusResult

logger = logging.getLogger(__name__)


@dataclass
class BrainDecision:
    """Решение мозга"""
    # Required fields (без default)
    symbol: str
    action: str  # LONG, SHORT, SKIP
    direction: SignalDirection
    final_score: float
    final_confidence: float
    entry_price: float
    stop_loss: float
    take_profit: float
    market_regime: MarketRegime
    consensus_type: ConsensusType
    
    # Optional fields (с default)
    risk_percent: float = 1.0
    had_conflict: bool = False
    strategy_votes: Dict[str, str] = field(default_factory=dict)
    reasoning: str = ""
    risk_warnings: List[str] = field(default_factory=list)
    should_trade: bool = False
    timestamp: datetime = field(default_factory=datetime.utcnow)


class DecisionBrain:
    """
    Центральный мозг торгового бота
    
    Функции:
    1. Сбор данных от всех модулей анализа
    2. Определение режима рынка
    3. Голосование стратегий
    4. Разрешение конфликтов
    5. Формирование финального решения
    """
    
    # Минимальные пороги для торговли (снижены для тестирования)
    MIN_CONFIDENCE = 0.4
    MIN_SCORE = 25
    MIN_CONSENSUS_VOTES = 2  # Минимум 2 стратегии должны согласиться
    
    def __init__(self, user_id: int = 0):
        self.user_id = user_id
        self._data_cache = {}
        self._performance_cache = {}
        logger.info("DecisionBrain initialized")
    
    async def decide(self, symbol: str) -> Optional[BrainDecision]:
        """
        Принять торговое решение по символу
        
        Returns:
            BrainDecision или None если нет сигнала
        """
        try:
            logger.info(f"DecisionBrain.decide({symbol}) starting...")
            
            # 1. Собираем данные от всех модулей
            all_data = await self._collect_all_data(symbol)
            
            # 2. Определяем режим рынка
            regime = await self._detect_regime(symbol, all_data)
            
            # 3. Проверяем риски манипуляций
            manipulation_check = self._check_manipulation_risk(all_data)
            if manipulation_check['block']:
                logger.warning(f"Trade blocked due to manipulation risk: {manipulation_check['reason']}")
                return self._create_skip_decision(symbol, regime, manipulation_check['reason'])
            
            # 4. Собираем голоса стратегий
            consensus = await self._collect_strategy_votes(symbol, all_data, regime)
            
            # 4.5 🤖 AI DECISION MAKER - Claude Sonnet анализирует ВСЕ данные
            ai_analysis = await self._get_ai_decision(symbol, all_data, regime, consensus)
            
            # Если AI доступен - используем его решение с высоким весом
            if ai_analysis and ai_analysis.success:
                logger.info(f"🤖 AI Decision: {ai_analysis.decision.value}, confidence={ai_analysis.confidence:.2f}")
                
                # AI может заблокировать сделку (порог снижен до 0.6)
                if ai_analysis.decision.value == "SKIP" and ai_analysis.confidence >= 0.6:
                    return self._create_skip_decision(
                        symbol, regime, 
                        f"🤖 AI (Claude Sonnet) рекомендует SKIP: {ai_analysis.reasoning[:150]}"
                    )
                
                # Корректируем consensus на основе AI
                consensus = self._adjust_consensus_with_ai(consensus, ai_analysis)
            
            # 5. Анализируем консенсус
            if consensus.consensus_type == ConsensusType.NO_SIGNAL:
                logger.info(f"No signal for {symbol} - all strategies neutral")
                return self._create_skip_decision(symbol, regime, "No consensus - all neutral")
            
            # 6. Проверяем конфликт
            if consensus.has_conflict and consensus.conflict_severity > 0.7:
                # Сильный конфликт - пропускаем
                logger.warning(f"High conflict for {symbol}, skipping")
                return self._create_skip_decision(symbol, regime, "High conflict between strategies")
            
            # 7. Проверяем минимальные пороги
            if consensus.combined_confidence < self.MIN_CONFIDENCE:
                return self._create_skip_decision(symbol, regime, f"Low confidence: {consensus.combined_confidence:.2f}")
            
            if abs(consensus.combined_score) < self.MIN_SCORE:
                return self._create_skip_decision(symbol, regime, f"Low score: {consensus.combined_score:.0f}")
            
            # 8. Определяем действие
            if consensus.direction == SignalDirection.LONG:
                action = "LONG"
            elif consensus.direction == SignalDirection.SHORT:
                action = "SHORT"
            else:
                action = "SKIP"
            
            # 9. Формируем предупреждения о рисках
            risk_warnings = self._collect_risk_warnings(all_data, regime, consensus)
            
            # 10. Добавляем предупреждение о манипуляциях
            if manipulation_check.get('warnings'):
                risk_warnings.extend(manipulation_check['warnings'])
            
            # Добавляем AI risk warnings
            if ai_analysis and ai_analysis.success and ai_analysis.risk_level in ['high', 'extreme']:
                risk_warnings.append(f"🤖 AI: Risk level {ai_analysis.risk_level}")
            
            # 11. Формируем strategy votes для отчёта
            strategy_votes = {}
            for vote in consensus.votes:
                dir_val = vote.direction.value if hasattr(vote.direction, 'value') else str(vote.direction)
                strategy_votes[vote.strategy_name] = dir_val
            
            # Добавляем AI как отдельную "стратегию"
            if ai_analysis and ai_analysis.success:
                strategy_votes["🤖 AI_Sonnet"] = ai_analysis.decision.value
            
            # 12. Формируем reasoning - приоритет AI если доступен
            if ai_analysis and ai_analysis.success and ai_analysis.reasoning:
                reasoning = f"🤖 {ai_analysis.reasoning}"
                if ai_analysis.key_factors:
                    reasoning += f"\n\nКлючевые факторы: {', '.join(ai_analysis.key_factors[:3])}"
            else:
                reasoning = self._generate_reasoning(regime, consensus, risk_warnings)
            
                # Fallback на простой AI reasoning
            try:
                from app.services.ai.openrouter import openrouter_client
                
                if openrouter_client.api_key:
                    ai_reasoning = await openrouter_client.generate_signal_reasoning(
                        symbol=symbol,
                        direction=action,
                        score=consensus.combined_score,
                        confidence=consensus.combined_confidence,
                        market_regime=regime.primary_regime.value if hasattr(regime.primary_regime, 'value') else str(regime.primary_regime),
                        consensus_type=consensus.consensus_type.value if hasattr(consensus.consensus_type, 'value') else str(consensus.consensus_type),
                        strategy_votes=strategy_votes
                    )
                    
                    if ai_reasoning:
                        reasoning = ai_reasoning
                        logger.debug(f"AI reasoning generated for {symbol}")
            except Exception as e:
                logger.debug(f"AI reasoning not available: {e}")
            
            # 13. Рассчитываем risk percent
            risk_percent = self._calculate_risk_percent(consensus, regime)
            
            decision = BrainDecision(
                symbol=symbol,
                action=action,
                direction=consensus.direction,
                final_score=consensus.combined_score,
                final_confidence=consensus.combined_confidence,
                entry_price=consensus.suggested_entry,
                stop_loss=consensus.suggested_sl,
                take_profit=consensus.suggested_tp,
                risk_percent=risk_percent,
                market_regime=regime.primary_regime,
                consensus_type=consensus.consensus_type,
                had_conflict=consensus.has_conflict,
                strategy_votes=strategy_votes,
                reasoning=reasoning,
                risk_warnings=risk_warnings,
                should_trade=action != "SKIP",
                timestamp=datetime.utcnow()
            )
            
            logger.info(f"DecisionBrain decision for {symbol}: {action}, "
                       f"score={consensus.combined_score:.0f}, conf={consensus.combined_confidence:.2f}")
            
            return decision
            
        except Exception as e:
            logger.error(f"DecisionBrain.decide error for {symbol}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def _collect_all_data(self, symbol: str) -> Dict:
        """Собрать данные от всех модулей"""
        data = {}
        
        try:
            # Technical
            from app.modules.technical import TechnicalModule
            tech_module = TechnicalModule()
            tech_result = await tech_module.analyze(symbol)
            # Также получаем deep_analyze для score
            deep_result = await tech_module.deep_analyze(symbol, 'SWING')
            tech_score = deep_result.get('score', 0) if isinstance(deep_result, dict) else 0
            
            if hasattr(tech_result, 'data'):
                data['technical'] = {
                    "signal_type": "technical", 
                    "data": tech_result.data, 
                    "confidence": tech_result.confidence,
                    "score": tech_score  # Добавляем score из deep_analyze
                }
            else:
                data['technical'] = tech_result
        except Exception as e:
            logger.warning(f"Technical module error: {e}")
            data['technical'] = {"signal_type": "technical", "data": {}}
        
        try:
            # Market Data Module - ДОБАВЛЕН
            from app.modules.market_data import MarketDataModule
            from app.services.data_providers.bybit import BybitProvider
            bybit_provider = BybitProvider()
            market_module = MarketDataModule(bybit_provider)
            market_result = await market_module.analyze(symbol)
            if hasattr(market_result, 'data'):
                data['market_data'] = {
                    "signal_type": "market_data", 
                    "data": market_result.data,
                    "score": market_result.score if hasattr(market_result, 'score') else 0,
                    "confidence": market_result.confidence if hasattr(market_result, 'confidence') else 0.5
                }
            else:
                data['market_data'] = market_result
            await bybit_provider.close()
        except Exception as e:
            logger.warning(f"Market Data module error: {e}")
            data['market_data'] = {"signal_type": "market_data", "data": {}, "score": 0}
        
        try:
            # Whale
            from app.modules.whale import WhaleModule
            whale_module = WhaleModule()
            whale_result = await whale_module.analyze(symbol)
            if hasattr(whale_result, 'data'):
                data['whale'] = {"signal_type": "whale", "data": whale_result.data}
            else:
                data['whale'] = whale_result
        except Exception as e:
            logger.warning(f"Whale module error: {e}")
            data['whale'] = {"signal_type": "whale", "data": {}}
        
        try:
            # Manipulation
            from app.modules.manipulation_detector import ManipulationDetector
            manip = ManipulationDetector()
            manip_result = await manip.analyze(symbol)
            if hasattr(manip_result, 'data'):
                data['manipulation'] = {"signal_type": "manipulation", "data": manip_result.data}
            else:
                data['manipulation'] = manip_result
        except Exception as e:
            logger.warning(f"Manipulation module error: {e}")
            data['manipulation'] = {"signal_type": "manipulation", "data": {}}
        
        try:
            # Market price
            from app.services.data_providers.bybit import BybitProvider
            provider = BybitProvider()
            ticker = await provider.get_ticker(symbol)
            if ticker:
                data['market'] = {"price": float(ticker.get('price', 0))}
            else:
                data['market'] = {"price": 0}
        except Exception as e:
            logger.warning(f"Market data error: {e}")
            data['market'] = {"price": 0}
        
        # News Module
        try:
            from app.modules.news import NewsModule
            from app.core.config import settings
            news_module = NewsModule(settings.cryptocompare_api_key)
            news_result = await news_module.analyze(symbol)
            if hasattr(news_result, 'data'):
                data['news'] = {
                    "signal_type": "news", 
                    "data": news_result.data,
                    "score": news_result.score if hasattr(news_result, 'score') else 0
                }
            else:
                data['news'] = news_result
        except Exception as e:
            logger.warning(f"News module error: {e}")
        data['news'] = {"signal_type": "news", "score": 0, "data": {}}
        
        # Sentiment Module
        try:
            from app.modules.sentiment import SentimentModule
            sentiment_module = SentimentModule()
            sentiment_result = await sentiment_module.analyze(symbol)
            if hasattr(sentiment_result, 'data'):
                data['sentiment'] = {
                    "signal_type": "sentiment", 
                    "data": sentiment_result.data,
                    "score": sentiment_result.score if hasattr(sentiment_result, 'score') else 0
                }
            else:
                data['sentiment'] = sentiment_result
        except Exception as e:
            logger.warning(f"Sentiment module error: {e}")
            data['sentiment'] = {"signal_type": "sentiment", "score": 0, "data": {}}
        
        # Macro placeholder (для совместимости)
        data['macro'] = {"signal_type": "macro", "score": 0, "data": {}}
        
        # Логируем собранные данные
        logger.info(f"Collected data for {symbol}:")
        logger.info(f"  market price: {data.get('market', {}).get('price', 'N/A')}")
        tech_d = data.get('technical', {})
        if isinstance(tech_d, dict):
            td = tech_d.get('data', {})
            rsi = td.get('rsi', td.get('rsi_14', 'N/A'))
            ema_21 = td.get('ema_21', td.get('ema_short', 'N/A'))
            logger.info(f"  technical: rsi={rsi}, ema_21={ema_21}, keys={list(td.keys())[:5]}")
        
        return data
    
    async def _detect_regime(self, symbol: str, all_data: Dict) -> RegimeAnalysis:
        """Определить режим рынка"""
        tech_data = all_data.get('technical', {})
        return await market_regime_detector.detect(symbol, tech_data)
    
    def _check_manipulation_risk(self, all_data: Dict) -> Dict:
        """Проверить риски манипуляций"""
        manip_data = all_data.get('manipulation', {}).get('data', {})
        
        overall_risk = manip_data.get('overall_risk', 'unknown')
        signals = manip_data.get('manipulation_signals', [])
        
        warnings = []
        block = False
        reason = ""
        
        # СМЯГЧЕНО: блокируем ТОЛЬКО при ОЧЕНЬ явных манипуляциях
        # Требуется минимум 5 сигналов с critical риском для блокировки
        critical_signals = [s for s in signals if s.get('risk') == 'critical']
        high_signals = [s for s in signals if s.get('risk') == 'high']
        
        # Блокируем только если:
        # 1. Есть минимум 5 critical сигналов ИЛИ
        # 2. Есть минимум 3 critical + 3 high сигналов
        if len(critical_signals) >= 5:
            block = True
            reason = f"Critical manipulation: {len(critical_signals)} strong signals detected"
        elif len(critical_signals) >= 3 and len(high_signals) >= 3:
            block = True
            reason = f"Multiple manipulation signals: {len(critical_signals)} critical, {len(high_signals)} high"
        elif overall_risk == 'critical' and len(signals) >= 8:
            # Очень много сигналов - блокируем
            block = True
            reason = f"Too many manipulation signals: {len(signals)}"
        elif overall_risk == 'high':
            warnings.append("⚠️ High manipulation risk - proceed with caution")
        elif overall_risk == 'medium':
            warnings.append("⚠️ Moderate manipulation risk detected")
        
        for signal in signals[:3]:  # Первые 3 сигнала как предупреждения
            warnings.append(f"⚠️ {signal.get('type', 'Unknown')}: {signal.get('description', '')[:50]}")
        
        # Логируем для отладки
        logger.info(f"Manipulation check: risk={overall_risk}, signals={len(signals)}, "
                   f"critical={len(critical_signals)}, high={len(high_signals)}, block={block}")
        
        return {
            'block': block,
            'reason': reason,
            'warnings': warnings,
            'stats': {
                'overall_risk': overall_risk,
                'total_signals': len(signals),
                'critical_signals': len(critical_signals),
                'high_signals': len(high_signals)
            }
        }
    
    async def _collect_strategy_votes(self, symbol: str, all_data: Dict, regime: RegimeAnalysis) -> ConsensusResult:
        """Собрать голоса стратегий"""
        
        # Получаем performance из памяти (пока пустой)
        performance = self._performance_cache.get(symbol, {})
        
        # Преобразуем технические данные в формат для стратегий
        tech_data = self._adapt_technical_data(all_data.get('technical', {}))
        
        return await consensus_engine.collect_votes(
            symbol=symbol,
            market_data=all_data.get('market', {}),
            technical_data=tech_data,
            news_data=all_data.get('news', {}),
            whale_data=all_data.get('whale', {}),
            macro_data=all_data.get('macro', {}),
            regime=regime,
            strategy_performance=performance
        )
    
    def _adapt_technical_data(self, tech: Dict) -> Dict:
        """Адаптировать технические данные для стратегий"""
        raw_data = tech.get('data', {})
        
        # ИСПРАВЛЕНО: Возвращаем данные КАК ЕСТЬ если они уже в правильном формате
        # TechnicalModule уже формирует все нужные данные в raw_data
        if raw_data.get('rsi_14') or raw_data.get('rsi'):
            # Данные уже подготовлены TechnicalModule - возвращаем как есть
            logger.info(f"Adapted tech data: rsi={raw_data.get('rsi_14', raw_data.get('rsi', 50)):.1f}, "
                       f"macd={raw_data.get('macd_histogram', 0):.2f}, "
                       f"trend={raw_data.get('trend', 'neutral')}, "
                       f"score={tech.get('score', raw_data.get('score', 0))}")
            return tech
        
        # Fallback: если данные в старом формате, адаптируем
        logger.warning("Technical data in old format, adapting...")
        
        # Получаем общий score от технического анализа (-100 to +100)
        tech_score = tech.get('score', 0)
        if tech_score == 0:
            tech_score = raw_data.get('score', 0)
        
        # Извлекаем данные из top_indicators (старый формат)
        indicators = raw_data.get('top_indicators', [])
        indicator_values = {}
        macd_signal_text = "neutral"
        
        for ind in indicators:
            if isinstance(ind, dict):
                name = ind.get('name', '').upper()
                value = ind.get('value', 0)
                signal = ind.get('signal', '')
                
                if name == 'RSI':
                    indicator_values['rsi'] = value
                elif name == 'MACD':
                    indicator_values['macd'] = value
                    if 'buy' in signal.lower():
                        macd_signal_text = "bullish"
                    elif 'sell' in signal.lower():
                        macd_signal_text = "bearish"
                elif name == 'ATR':
                    indicator_values['atr'] = value
        
        # Извлекаем тренд из timeframes
        timeframes = raw_data.get('timeframes', {})
        trend = 'neutral'
        
        if isinstance(timeframes, dict):
            for tf_key in ['60', '240', '15', 'D']:
                if tf_key in timeframes:
                    tf_data = timeframes[tf_key]
                    if isinstance(tf_data, dict):
                        trend = tf_data.get('trend', 'neutral')
                        break
        
        # Определяем значения от направления
        bullish_count = raw_data.get('bullish_tf', 0)
        bearish_count = raw_data.get('bearish_tf', 0)
        
        # Эстимируем RSI из tech_score если не получен напрямую
        rsi_value = indicator_values.get('rsi', 0)
        if rsi_value == 0:
            rsi_value = 50 + (tech_score / 100) * 20
            rsi_value = max(20, min(80, rsi_value))
        
        # Эстимируем MACD из score
        macd_value = indicator_values.get('macd', 0)
        if macd_value == 0:
            macd_value = tech_score / 20
        
        if macd_signal_text == "neutral":
            if tech_score > 20:
                macd_signal_text = "bullish"
            elif tech_score < -20:
                macd_signal_text = "bearish"
        
        # Формируем плоскую структуру для стратегий
        adapted = {
            "signal_type": "technical",
            "data": {
                # RSI
                "rsi": rsi_value,
                "rsi_14": rsi_value,
                
                # MACD
                "macd": macd_value,
                "macd_line": macd_value,
                "macd_signal": macd_signal_text,
                "macd_histogram": macd_value * 0.3,
                
                # EMAs - симулируем на основе тренда
                "ema_short": 0,
                "ema_medium": 0,
                "ema_long": 0,
                "ema_21": 0,
                "ema_50": 0,
                "ema_200": 0,
                
                # Trend - важно для стратегий!
                "trend": trend,
                "trend_daily": trend,
                
                # ATR
                "atr": indicator_values.get('atr', 0),
                "atr_percent": 2.0,
                
                # Volume
                "volume_ratio": 1.2 if abs(tech_score) > 30 else 1.0,
                "volume": 0,
                
                # Bollinger
                "bb_upper": 0,
                "bb_lower": 0,
                "bb_middle": 0,
                
                # Support/Resistance
                "support_levels": raw_data.get('support_levels', []),
                "resistance_levels": raw_data.get('resistance_levels', []),
                
                # Patterns
                "patterns": raw_data.get('patterns', []),
                
                # Score from original analysis
                "score": tech_score,
                "confidence": tech.get('confidence', 0.5),
                
                # Bullish/Bearish timeframe counts
                "bullish_tf": bullish_count,
                "bearish_tf": bearish_count
            }
        }
        
        logger.info(f"Adapted tech data: rsi={rsi_value:.1f}, macd={macd_value:.2f}, trend={trend}, score={tech_score:.1f}")
        
        return adapted
    
    def _collect_risk_warnings(self, all_data: Dict, regime: RegimeAnalysis, consensus: ConsensusResult) -> List[str]:
        """Собрать предупреждения о рисках"""
        warnings = []
        
        # Режим рынка
        if regime.primary_regime in [MarketRegime.CHOPPY, MarketRegime.HIGH_VOLATILITY]:
            warnings.append(f"⚠️ Risky regime: {regime.primary_regime.value}")
        
        if regime.primary_regime == MarketRegime.MANIPULATION:
            warnings.append("🚨 Manipulation detected in market regime")
        
        # Низкий confidence
        if consensus.combined_confidence < 0.6:
            warnings.append(f"📉 Low confidence: {consensus.combined_confidence:.0%}")
        
        # Слабый консенсус
        if consensus.consensus_type == ConsensusType.WEAK_CONSENSUS:
            warnings.append("⚠️ Weak consensus - consider smaller position")
        
        # Конфликт
        if consensus.has_conflict:
            warnings.append(f"⚠️ Strategy conflict (severity: {consensus.conflict_severity:.0%})")
        
        return warnings
    
    def _generate_reasoning(self, regime: RegimeAnalysis, consensus: ConsensusResult, warnings: List[str]) -> str:
        """Сгенерировать reasoning"""
        parts = []
        
        # Режим рынка
        parts.append(f"Market Regime: {regime.primary_regime.value}")
        
        # Консенсус
        parts.append(f"Consensus: {consensus.consensus_type.value}")
        parts.append(f"Direction: {consensus.direction.value}")
        parts.append(f"Score: {consensus.combined_score:.0f}, Confidence: {consensus.combined_confidence:.0%}")
        
        # Голоса
        long_names = [v.strategy_name.replace('Strategy', '') for v in consensus.winning_votes]
        if long_names:
            parts.append(f"Supporting strategies: {', '.join(long_names)}")
        
        # Предупреждения
        if warnings:
            parts.append(f"Warnings: {len(warnings)}")
        
        return " | ".join(parts)
    
    def _calculate_risk_percent(self, consensus: ConsensusResult, regime: RegimeAnalysis) -> float:
        """Рассчитать процент риска"""
        base_risk = 1.0
        
        # Модификаторы от консенсуса
        if consensus.consensus_type == ConsensusType.STRONG_CONSENSUS:
            base_risk = 1.5
        elif consensus.consensus_type == ConsensusType.WEAK_CONSENSUS:
            base_risk = 0.5
        
        # Модификаторы от режима
        if regime.primary_regime in [MarketRegime.HIGH_VOLATILITY, MarketRegime.CHOPPY]:
            base_risk *= 0.5
        
        # Модификаторы от конфликта
        if consensus.has_conflict:
            base_risk *= (1 - consensus.conflict_severity * 0.5)
        
        return max(0.25, min(2.0, base_risk))
    
    async def _get_ai_decision(self, symbol: str, all_data: Dict, regime: RegimeAnalysis, consensus: ConsensusResult):
        """
        🤖 Получить решение от AI (Claude Sonnet)
        
        AI анализирует ВСЕ данные и даёт своё решение
        """
        try:
            from app.services.ai.decision_maker import ai_decision_maker, AIAnalysisResult
            
            if not ai_decision_maker.api_key:
                logger.debug("AI Decision Maker not configured")
                return None
            
            # Собираем все данные для AI
            technical = all_data.get('technical', {})
            market = all_data.get('market', {})
            whale = all_data.get('whale', {})
            news = all_data.get('news', {})
            sentiment = all_data.get('sentiment', {})
            
            # Текущая цена
            market_d = market.get('data', {})
            current_price = market_d.get('price', 0)
            if not current_price:
                tech_d = technical.get('data', {})
                current_price = tech_d.get('close', 0)
            
            # Голоса стратегий для AI
            strategy_votes = {}
            for vote in consensus.votes:
                dir_val = vote.direction.value if hasattr(vote.direction, 'value') else str(vote.direction)
                strategy_votes[vote.strategy_name] = dir_val
            
            # Вызываем AI
            logger.info(f"🤖 Calling AI Decision Maker for {symbol}...")
            
            ai_result = await ai_decision_maker.analyze(
                symbol=symbol,
                technical_data=technical,
                market_data=market,
                whale_data=whale,
                news_data=news,
                sentiment_data=sentiment,
                current_price=current_price,
                market_regime=regime.primary_regime.value if hasattr(regime.primary_regime, 'value') else str(regime.primary_regime),
                strategy_votes=strategy_votes
            )
            
            return ai_result
            
        except ImportError:
            logger.warning("AI Decision Maker not available")
            return None
        except Exception as e:
            logger.error(f"AI Decision error: {e}")
            return None
    
    def _adjust_consensus_with_ai(self, consensus: ConsensusResult, ai_analysis) -> ConsensusResult:
        """
        Корректировать консенсус на основе AI решения
        
        AI имеет вес 35% в финальном решении и может разрешать конфликты
        """
        AI_WEIGHT = 0.35  # 35% веса AI (существенное влияние)
        
        # Маппинг AI decision -> направление
        ai_direction_map = {
            "STRONG_LONG": (SignalDirection.LONG, 1.0),
            "LONG": (SignalDirection.LONG, 0.7),
            "NEUTRAL": (SignalDirection.NEUTRAL, 0.5),
            "SHORT": (SignalDirection.SHORT, 0.7),
            "STRONG_SHORT": (SignalDirection.SHORT, 1.0),
            "SKIP": (SignalDirection.NEUTRAL, 0.0),
        }
        
        ai_dir, ai_strength = ai_direction_map.get(
            ai_analysis.decision.value, 
            (SignalDirection.NEUTRAL, 0.5)
        )
        
        # Рассчитываем AI score contribution
        ai_score_contribution = ai_analysis.score * AI_WEIGHT
        strategy_score = consensus.combined_score * (1 - AI_WEIGHT)
        
        new_score = strategy_score + ai_score_contribution
        
        # Корректируем confidence
        new_confidence = consensus.combined_confidence * (1 - AI_WEIGHT) + ai_analysis.confidence * AI_WEIGHT
        
        # 🔑 КЛЮЧЕВОЕ: AI может разрешить NO_SIGNAL и конфликты
        if consensus.consensus_type == ConsensusType.NO_SIGNAL:
            if ai_analysis.confidence >= 0.6 and ai_dir != SignalDirection.NEUTRAL:
                # AI имеет мнение когда стратегии не согласны
                logger.info(f"🤖 AI resolves NO_SIGNAL: {ai_dir.value} (conf={ai_analysis.confidence:.0%})")
                consensus.direction = ai_dir
                consensus.combined_score = ai_analysis.score * 0.7  # Используем AI score
                consensus.combined_confidence = ai_analysis.confidence * 0.85  # Немного снижаем
                
                # Меняем consensus_type
                if ai_analysis.confidence >= 0.75:
                    consensus.consensus_type = ConsensusType.MODERATE_CONSENSUS
                else:
                    consensus.consensus_type = ConsensusType.WEAK_CONSENSUS
                
                # Используем AI уровни
                if ai_analysis.suggested_entry > 0:
                    consensus.suggested_entry = ai_analysis.suggested_entry
                    consensus.suggested_sl = ai_analysis.suggested_sl
                    consensus.suggested_tp = ai_analysis.suggested_tp
                
                return consensus
        
        # Если AI и strategies согласны - повышаем confidence
        if ai_dir == consensus.direction:
            new_confidence = min(1.0, new_confidence * 1.2)
            logger.info(f"🤖 AI agrees with strategies ({ai_dir.value}) - confidence boosted")
        elif ai_dir != SignalDirection.NEUTRAL and consensus.direction != SignalDirection.NEUTRAL:
            # Конфликт - AI может переопределить при высокой уверенности
            if ai_analysis.confidence > 0.75:
                logger.warning(f"🤖 AI overrides conflict: {consensus.direction.value} -> {ai_dir.value}")
                consensus.direction = ai_dir
                new_score = ai_analysis.score * 0.8
            else:
                new_confidence *= 0.75
                logger.warning(f"🤖 AI disagrees: AI={ai_dir.value}, Strategies={consensus.direction.value}")
        
        # Если AI confidence высокий - используем AI entry/sl/tp
        if ai_analysis.confidence > 0.65 and ai_analysis.suggested_entry > 0:
            consensus.suggested_entry = ai_analysis.suggested_entry
            consensus.suggested_sl = ai_analysis.suggested_sl
            consensus.suggested_tp = ai_analysis.suggested_tp
        
        # Обновляем consensus
        consensus.combined_score = new_score
        consensus.combined_confidence = new_confidence
        
        # Если AI даёт STRONG сигнал - изменяет направление
        if ai_analysis.decision.value in ["STRONG_LONG", "STRONG_SHORT"] and ai_analysis.confidence > 0.8:
            if ai_dir != consensus.direction:
                logger.info(f"🤖 AI STRONG signal overrides: {consensus.direction.value} -> {ai_dir.value}")
                consensus.direction = ai_dir
                consensus.consensus_type = ConsensusType.STRONG_CONSENSUS
        
        return consensus
    
    def _create_skip_decision(self, symbol: str, regime: RegimeAnalysis, reason: str) -> BrainDecision:
        """Создать решение SKIP"""
        return BrainDecision(
            symbol=symbol,
            action="SKIP",
            direction=SignalDirection.NEUTRAL,
            final_score=0,
            final_confidence=0,
            entry_price=0,
            stop_loss=0,
            take_profit=0,
            risk_percent=0,
            market_regime=regime.primary_regime if regime else MarketRegime.UNCERTAIN,
            consensus_type=ConsensusType.NO_SIGNAL,
            had_conflict=False,
            strategy_votes={},
            reasoning=reason,
            risk_warnings=[],
            should_trade=False,
            timestamp=datetime.utcnow()
        )
    
    async def make_decision(self, symbol: str) -> Optional[BrainDecision]:
        """Alias для decide"""
        return await self.decide(symbol)
    
    async def analyze_full(self, symbol: str) -> Dict:
        """Полный анализ с возвратом всех данных"""
        decision = await self.decide(symbol)
        
        if decision:
            return {
                "symbol": symbol,
                "action": decision.action,
                "score": decision.final_score,
                "confidence": decision.final_confidence,
                "regime": decision.market_regime.value if hasattr(decision.market_regime, 'value') else str(decision.market_regime),
                "consensus_type": decision.consensus_type.value if hasattr(decision.consensus_type, 'value') else str(decision.consensus_type),
                "entry_price": decision.entry_price,
                "stop_loss": decision.stop_loss,
                "take_profit": decision.take_profit,
                "risk_percent": decision.risk_percent,
                "strategy_votes": decision.strategy_votes,
                "reasoning": decision.reasoning,
                "risk_warnings": decision.risk_warnings,
                "should_trade": decision.should_trade,
                "timestamp": decision.timestamp.isoformat()
            }
        else:
            return {
                "symbol": symbol,
                "action": "SKIP",
                "error": "Failed to generate decision"
            }


# Глобальный instance
decision_brain = DecisionBrain()
