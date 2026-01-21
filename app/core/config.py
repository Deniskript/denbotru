"""Configuration module using Pydantic Settings."""

from pydantic_settings import BaseSettings
from typing import Optional
import logging


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Telegram
    bot_token: str
    
    # PostgreSQL
    db_host: str
    db_port: int = 5432
    db_name: str
    db_user: str
    db_password: str
    
    # Redis
    redis_host: str
    redis_port: int = 6379
    redis_password: Optional[str] = None
    
    # AI (OpenRouter)
    openrouter_api_key: str = ""
    anthropic_api_key: str = ""  # Deprecated, use openrouter_api_key
    ai_model: str = "anthropic/claude-3.5-sonnet"
    
    # Data Providers
    coingecko_api_key: Optional[str] = None
    cryptocompare_api_key: Optional[str] = None
    bybit_api_key: Optional[str] = None
    bybit_secret_key: Optional[str] = None
    
    # Whale Alert (optional)
    whale_alert_api_key: str = ""
    
    # API Settings
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_domain: str = ""
    
    # WebApp Domain
    webapp_domain: str = ""  # Твой домен для Mini App
    
    # App Settings
    debug: bool = False
    free_analyses_per_day: int = 3
    subscription_price_usd: float = 9.99
    cache_ttl_seconds: int = 300
    log_level: str = "INFO"
    
    class Config:
        """Pydantic config."""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
    
    @property
    def database_url(self) -> str:
        """Generate PostgreSQL connection URL.
        
        Returns:
            Database connection string
        """
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    @property
    def redis_url(self) -> str:
        """Generate Redis connection URL.
        
        Returns:
            Redis connection string
        """
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}"
        return f"redis://{self.redis_host}:{self.redis_port}"
    
    def validate_config(self) -> bool:
        """Validate critical configuration parameters.
        
        Returns:
            True if configuration is valid
            
        Raises:
            ValueError: If critical parameters are missing
        """
        errors = []
        
        if not self.bot_token or self.bot_token == "your_telegram_bot_token":
            errors.append("BOT_TOKEN is not configured")
        
        if not self.db_password or self.db_password == "your_password":
            errors.append("DB_PASSWORD is not configured")
        
        if not self.openrouter_api_key and not self.anthropic_api_key:
            errors.append("OPENROUTER_API_KEY is not configured")
        
        # Support legacy anthropic_api_key
        if not self.openrouter_api_key and self.anthropic_api_key:
            self.openrouter_api_key = self.anthropic_api_key
        
        if errors:
            error_msg = "Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors)
            raise ValueError(error_msg)
        
        return True
    
    def setup_logging(self):
        """Setup logging configuration."""
        # Определяем уровень логирования
        if self.debug:
            level = logging.DEBUG
        else:
            level = getattr(logging, self.log_level.upper(), logging.INFO)
        
        logging.basicConfig(
            level=level,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )


# Global settings instance
settings = Settings()
