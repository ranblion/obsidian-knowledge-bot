from telegram import Update
from telegram.ext import ContextTypes
from ..services.audio_processor import AudioProcessor
from ..services.ai_classifier import AIClassifier
from ..services.note_linker import NoteLinker
from ..services.ftp_sync import FTPSync
from ..queue.task_queue import TaskQueue
import aiofiles
import json

class VoiceHandler:
    def __init__(self):
        self.audio_processor = AudioProcessor()
        self.classifier = AIClassifier()
        self.note_linker = NoteLinker()
        self.ftp_sync = FTPSync()
        self.task_queue = TaskQueue()
    
    async def handle_voice_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка голосовых сообщений"""
        user_id = update.effective_user.id
        voice_file = await update.message.voice.get_file()
        
        # Добавляем задачу в очередь
        task_id = self.task_queue.add_task(
            task_type="process_voice",
            data={
                "user_id": user_id,
                "file_id": voice_file.file_id,
                "chat_id": update.effective_chat.id
            },
            priority=5
        )
        
        await update.message.reply_text(
            f"🎤 Голосовое сообщение принято в обработку (ID: {task_id[:8]})"
        )
    
    async def _process_voice_task(self, task_data: dict):
        """Фоновая обработка голосового сообщения"""
        # Скачивание файла
        voice_file = await task_data["file_id"].get_file()
        async with aiofiles.tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
            await voice_file.download_to_drive(tmp.name)
            
            # Преобразование в текст
            text = await self.audio_processor.process_voice_message(tmp.name)
            
            if text:
                # Классификация
                classification = await self.classifier.classify_note(text)
                
                # Создание заметки
                note_content = self._create_note_content(text, classification)
                note_path = await self._save_note(note_content, classification)
                
                # Синхронизация с FTP
                await self.ftp_sync.sync_to_ftp(note_path)
                
                # Отправка уведомления пользователю
                await self._send_notification(task_data["chat_id"], note_path, classification)
    
    def _create_note_content(self, text: str, classification: dict) -> str:
        """Создание содержимого заметки в формате Obsidian"""
        tags = " ".join([f"#{tag}" for tag in classification.get("tags", [])])
        
        return f"""---
category: {classification.get('category', 'idea')}
priority: {classification.get('priority', 3)}
summary: {classification.get('summary', '')}
tags: [{', '.join(classification.get('tags', []))}]
---

# {classification.get('summary', 'Новая заметка')}

{text}

## Метаданные
- Дата создания: {datetime.now().strftime('%Y-%m-%d %H:%M')}
- Категория: {classification.get('category')}
- Приоритет: {classification.get('priority')}

{tags}
"""