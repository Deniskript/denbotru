"""
News API Routes
API для новостей
"""

from fastapi import APIRouter, Depends
from typing import Optional
import logging

from app.api.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("/recent")
async def get_recent_news(
    limit: int = 20,
    min_impact: Optional[str] = None,
    coins: Optional[str] = None,
    hours: int = 24,
    user = Depends(get_current_user)
):
    """
    Получить последние новости
    
    Args:
        limit: Количество новостей
        min_impact: Минимальный impact (low, medium, high, critical)
        coins: Фильтр по монетам (через запятую: BTC,ETH,SOL)
        hours: За последние N часов
    """
    try:
        from app.services.news.aggregator import news_aggregator
        
        coins_list = coins.split(",") if coins else None
        
        news = await news_aggregator.get_recent_news(
            limit=limit,
            min_impact=min_impact,
            coins=coins_list,
            hours=hours
        )
        
        return {
            "success": True,
            "data": {
                "total": len(news),
                "news": [
                    {
                        "id": n.id,
                        "text": n.text[:500],
                        "source": n.source,
                        "source_type": n.source_type,
                        "url": n.url,
                        "timestamp": n.timestamp.isoformat() if n.timestamp else None,
                        "classification": {
                            "impact": n.classification.impact.value if n.classification else None,
                            "sentiment": n.classification.sentiment.value if n.classification else None,
                            "category": n.classification.category.value if n.classification else None,
                            "impact_score": n.classification.impact_score if n.classification else None,
                            "sentiment_score": n.classification.sentiment_score if n.classification else None,
                            "mentioned_coins": n.classification.mentioned_coins if n.classification else [],
                            "trading_action": n.classification.trading_action if n.classification else None,
                            "summary": n.classification.summary if n.classification else None
                        } if n.classification else None
                    }
                    for n in news
                ]
            }
        }
        
    except ImportError:
        logger.warning("News aggregator not available")
        return {
            "success": True,
            "data": {
                "total": 0,
                "news": [],
                "message": "News aggregator not initialized"
            }
        }
    except Exception as e:
        logger.error(f"Recent news error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/summary")
async def get_news_summary(
    coins: Optional[str] = None,
    user = Depends(get_current_user)
):
    """
    Сводка по новостям
    """
    try:
        from app.services.news.aggregator import news_aggregator
        
        coins_list = coins.split(",") if coins else None
        
        summary = await news_aggregator.get_news_summary(coins=coins_list)
        
        return {
            "success": True,
            "data": summary
        }
        
    except ImportError:
        return {
            "success": True,
            "data": {
                "total_news": 0,
                "critical_count": 0,
                "high_impact_count": 0,
                "average_sentiment": 0,
                "sentiment_label": "neutral",
                "top_news": []
            }
        }
    except Exception as e:
        logger.error(f"News summary error: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/critical")
async def get_critical_news(
    hours: int = 12,
    user = Depends(get_current_user)
):
    """
    Получить критические новости (хаки, баны, SEC и т.д.)
    """
    try:
        from app.services.news.aggregator import news_aggregator
        
        news = await news_aggregator.get_recent_news(
            limit=10,
            min_impact="critical",
            hours=hours
        )
        
        return {
            "success": True,
            "data": {
                "has_critical": len(news) > 0,
                "count": len(news),
                "news": [
                    {
                        "text": n.text[:300],
                        "source": n.source,
                        "timestamp": n.timestamp.isoformat() if n.timestamp else None,
                        "trading_action": n.classification.trading_action if n.classification else "unknown"
                    }
                    for n in news
                ]
            }
        }
        
    except ImportError:
        return {
            "success": True,
            "data": {
                "has_critical": False,
                "count": 0,
                "news": []
            }
        }
    except Exception as e:
        logger.error(f"Critical news error: {e}")
        return {
            "success": False,
            "error": str(e)
        }
