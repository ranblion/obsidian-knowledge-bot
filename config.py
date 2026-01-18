import os
from dataclasses import dataclass
from typing import Optional

@dataclass
class Config:
    TELEGRAM_TOKEN: str = os.getenv("TELEGRAM_TOKEN")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY")
    FTP_HOST: str = os.getenv("FTP_HOST")
    FTP_USER: str = os.getenv("FTP_USER")
    FTP_PASS: str = os.getenv("FTP_PASS")
    OBSIDIAN_VAULT_PATH: str = os.getenv("OBSIDIAN_VAULT_PATH", "./vault")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Кэширование
    CACHE_TTL: int = 3600  # 1 час
    
config = Config()