from celery import Celery
from config import config
import asyncio
from services.audio_processor import AudioProcessor
from services.ai_classifier import AIClassifier
from services.ftp_sync import FTPSync

# Создание Celery приложения
celery_app = Celery(
    'obsidian_bot',
    broker=config.REDIS_URL,
    backend=config.REDIS_URL,
    include=['bot.queue.tasks']
)

# Конфигурация
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Europe/Moscow',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 минут
    worker_max_tasks_per_child=100,
    worker_prefetch_multiplier=1,
)

@celery_app.task(name='process_voice_task')
def process_voice_task(file_path: str, user_id: int):
    """Задача обработки голосового сообщения"""
    processor = AudioProcessor()
    
    # Запуск асинхронной функции в синхронном контексте
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        text = loop.run_until_complete(
            processor.process_voice_message(file_path)
        )
        
        if text:
            # Классификация текста
            classifier = AIClassifier()
            classification = loop.run_until_complete(
                classifier.classify_note(text)
            )
            
            return {
                'text': text,
                'classification': classification,
                'user_id': user_id
            }
    finally:
        loop.close()
    
    return None

@celery_app.task(name='sync_to_ftp_task')
def sync_to_ftp_task(file_path: str):
    """Задача синхронизации с FTP"""
    ftp_sync = FTPSync()
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        result = loop.run_until_complete(
            ftp_sync.sync_to_ftp(file_path)
        )
        return {'status': 'success', 'file': file_path}
    except Exception as e:
        return {'status': 'error', 'error': str(e), 'file': file_path}
    finally:
        loop.close()

@celery_app.task(name='process_batch_voice')
def process_batch_voice(file_paths: list):
    """Пакетная обработка голосовых сообщений"""
    results = []
    for file_path in file_paths:
        result = process_voice_task.delay(file_path, 0)
        results.append(result.id)
    
    return {'task_ids': results}

if __name__ == '__main__':
    celery_app.start()