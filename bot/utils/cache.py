import redis
import pickle
import hashlib
import asyncio
from functools import wraps
from typing import Any, Callable, Optional
from datetime import timedelta
from config import config

class Cache:
    def __init__(self):
        self.redis = redis.from_url(config.REDIS_URL)
        self.local_cache = {}
        self.local_cache_ttl = {}
        
    def generate_key(self, func: Callable, *args, **kwargs) -> str:
        """Генерация ключа кэша на основе функции и аргументов"""
        key_parts = [
            func.__module__,
            func.__name__,
            str(args),
            str(sorted(kwargs.items()))
        ]
        key_string = ':'.join(key_parts)
        return f"cache:{hashlib.md5(key_string.encode()).hexdigest()}"
    
    async def get(self, key: str) -> Optional[Any]:
        """Получение значения из кэша"""
        # Проверяем локальный кэш
        if key in self.local_cache:
            ttl = self.local_cache_ttl.get(key, 0)
            if ttl > asyncio.get_event_loop().time():
                return self.local_cache[key]
            else:
                # Удаляем просроченный локальный кэш
                del self.local_cache[key]
                del self.local_cache_ttl[key]
        
        # Проверяем Redis
        try:
            cached_data = self.redis.get(key)
            if cached_data:
                data = pickle.loads(cached_data)
                # Сохраняем в локальный кэш
                self.local_cache[key] = data
                self.local_cache_ttl[key] = asyncio.get_event_loop().time() + 60  # 60 секунд
                return data
        except Exception as e:
            print(f"Ошибка чтения из Redis кэша: {e}")
        
        return None
    
    async def set(self, key: str, value: Any, ttl: int = 3600):
        """Сохранение значения в кэш"""
        # Сохраняем в локальный кэш
        self.local_cache[key] = value
        self.local_cache_ttl[key] = asyncio.get_event_loop().time() + min(60, ttl)
        
        # Сохраняем в Redis
        try:
            serialized = pickle.dumps(value)
            self.redis.setex(key, ttl, serialized)
        except Exception as e:
            print(f"Ошибка сохранения в Redis кэш: {e}")
    
    async def delete(self, key: str):
        """Удаление значения из кэша"""
        # Удаляем из локального кэша
        self.local_cache.pop(key, None)
        self.local_cache_ttl.pop(key, None)
        
        # Удаляем из Redis
        try:
            self.redis.delete(key)
        except Exception as e:
            print(f"Ошибка удаления из Redis кэша: {e}")
    
    async def clear_pattern(self, pattern: str):
        """Очистка кэша по паттерну"""
        try:
            keys = self.redis.keys(pattern)
            if keys:
                self.redis.delete(*keys)
        except Exception as e:
            print(f"Ошибка очистки кэша по паттерну: {e}")
        
        # Очищаем локальный кэш
        keys_to_delete = [k for k in self.local_cache if pattern in k]
        for key in keys_to_delete:
            del self.local_cache[key]
            del self.local_cache_ttl[key]

# Глобальный экземпляр кэша
cache_instance = Cache()

def cache(ttl: int = 3600):
    """Декоратор для кэширования результатов функций"""
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Генерируем ключ кэша
            key = cache_instance.generate_key(func, *args, **kwargs)
            
            # Пытаемся получить из кэша
            cached_result = await cache_instance.get(key)
            if cached_result is not None:
                return cached_result
            
            # Выполняем функцию
            result = await func(*args, **kwargs)
            
            # Сохраняем в кэш
            if result is not None:
                await cache_instance.set(key, result, ttl)
            
            return result
        return wrapper
    return decorator

def cache_sync(ttl: int = 3600):
    """Декоратор для синхронных функций"""
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Для синхронных функций используем простой in-memory кэш
            key = cache_instance.generate_key(func, *args, **kwargs)
            
            if key in cache_instance.local_cache:
                ttl_time = cache_instance.local_cache_ttl.get(key, 0)
                if ttl_time > asyncio.get_event_loop().time():
                    return cache_instance.local_cache[key]
            
            result = func(*args, **kwargs)
            
            if result is not None:
                cache_instance.local_cache[key] = result
                cache_instance.local_cache_ttl[key] = asyncio.get_event_loop().time() + ttl
            
            return result
        return wrapper
    return decorator