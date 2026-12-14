"""The four original GTM agents."""

from .shadow_champion import ShadowChampionAgent
from .signal_arbitrage import SignalArbitrageAgent
from .deal_math_engine import DealMathEngineAgent
from .loss_autopsy import LossAutopsyAgent

__all__ = [
    "ShadowChampionAgent",
    "SignalArbitrageAgent",
    "DealMathEngineAgent",
    "LossAutopsyAgent",
]
