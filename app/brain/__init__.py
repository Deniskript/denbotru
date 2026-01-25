"""
Decision Brain Module
Центральный модуль принятия торговых решений
"""

from app.brain.decision_brain import DecisionBrain, BrainDecision, decision_brain
from app.brain.market_regime import MarketRegimeDetector, MarketRegime, RegimeAnalysis, market_regime_detector
from app.brain.consensus_engine import ConsensusEngine, ConsensusResult, ConsensusType, StrategyVote, consensus_engine
from app.brain.memory import TradingMemory, trading_memory
from app.brain.performance_tracker import PerformanceTracker

__all__ = [
    # Classes
    "DecisionBrain",
    "BrainDecision",
    "MarketRegimeDetector",
    "MarketRegime",
    "RegimeAnalysis",
    "ConsensusEngine",
    "ConsensusResult",
    "ConsensusType",
    "StrategyVote",
    "TradingMemory",
    "PerformanceTracker",
    # Global instances
    "decision_brain",
    "market_regime_detector",
    "consensus_engine",
    "trading_memory"
]
