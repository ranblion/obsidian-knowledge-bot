import redis
import json
from datetime import datetime
from typing import Dict, Any
import hashlib
from config import config

class TaskQueue:
    def __init__(self):
        self.redis = redis.from_url(config.REDIS_URL)
        self.queue_key = "task_queue"
        
    def add_task(self, task_type: str, data: Dict[str, Any], priority: int = 0) -> str:
        """Добавление задачи в очередь"""
        task_id = hashlib.md5(f"{task_type}{datetime.now()}".encode()).hexdigest()
        task = {
            "id": task_id,
            "type": task_type,
            "data": data,
            "priority": priority,
            "created_at": datetime.now().isoformat(),
            "status": "pending"
        }
        
        # Используем sorted set для приоритетной очереди
        self.redis.zadd(self.queue_key, {json.dumps(task): -priority})
        return task_id
    
    def get_next_task(self):
        """Получение следующей задачи"""
        task_json = self.redis.zpopmax(self.queue_key, count=1)
        if task_json:
            return json.loads(task_json[0][0])
        return None