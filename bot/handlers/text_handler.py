from telegram import Update
from telegram.ext import ContextTypes
from datetime import datetime
import re
from pathlib import Path
from ..services.ai_classifier import AIClassifier
from ..services.note_linker import NoteLinker
from ..services.ftp_sync import FTPSync
from ..queue.task_queue import TaskQueue
from config import config
import aiofiles
import json

class TextHandler:
    def __init__(self):
        self.classifier = AIClassifier()
        self.note_linker = NoteLinker()
        self.ftp_sync = FTPSync()
        self.task_queue = TaskQueue()
        self.vault_path = Path(config.OBSIDIAN_VAULT_PATH)
        
    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка текстовых сообщений"""
        text = update.message.text
        user_id = update.effective_user.id
        
        # Проверяем, является ли сообщение командой на создание заметки
        if text.startswith('/note') or text.startswith('#заметка'):
            # Добавляем задачу в очередь
            task_id = self.task_queue.add_task(
                task_type="process_text",
                data={
                    "user_id": user_id,
                    "text": text.replace('/note', '').replace('#заметка', '').strip(),
                    "chat_id": update.effective_chat.id,
                    "message_id": update.message.message_id
                },
                priority=3
            )
            
            await update.message.reply_text(
                f"📝 Заметка принята в обработку (ID: {task_id[:8]})"
            )
        else:
            # Обработка простого текста как быстрой заметки
            await self.create_quick_note(text, update)
    
    async def create_quick_note(self, text: str, update: Update):
        """Создание быстрой заметки"""
        # Извлекаем заголовок из первых слов
        title = ' '.join(text.split()[:5])[:50] + "..."
        
        # Создаем простую заметку
        note_content = f"""# Быстрая заметка

{text}

---
created: {datetime.now().strftime('%Y-%m-%d %H:%M')}
chat_id: {update.effective_chat.id}
message_id: {update.message.message_id}
"""
        
        # Сохраняем заметку
        filename = f"quick_note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        filepath = self.vault_path / filename
        
        async with aiofiles.open(filepath, 'w', encoding='utf-8') as f:
            await f.write(note_content)
        
        # Синхронизация с FTP
        await self.ftp_sync.sync_to_ftp(str(filepath))
        
        await update.message.reply_text(
            f"✅ Быстрая заметка сохранена: {filename}"
        )
    
    async def _process_text_task(self, task_data: dict):
        """Фоновая обработка текстовой заметки"""
        text = task_data["text"]
        
        # Классификация текста
        classification = await self.classifier.classify_note(text)
        
        # Поиск связанных заметок
        existing_notes = await self._get_existing_notes()
        linked_notes = await self.note_linker.find_links(text, existing_notes)
        
        # Создание содержимого заметки
        note_content = self._format_note_content(text, classification, linked_notes)
        
        # Сохранение заметки
        filename = self._generate_filename(classification)
        filepath = self.vault_path / filename
        
        async with aiofiles.open(filepath, 'w', encoding='utf-8') as f:
            await f.write(note_content)
        
        # Синхронизация с FTP
        await self.ftp_sync.sync_to_ftp(str(filepath))
        
        # Уведомление пользователю
        await self._send_notification(task_data["chat_id"], filename, classification)
    
    def _format_note_content(self, text: str, classification: dict, linked_notes: list) -> str:
        """Форматирование содержимого заметки"""
        tags = classification.get('tags', [])
        category = classification.get('category', 'note')
        
        # Создание ссылок на связанные заметки
        links_section = ""
        if linked_notes:
            links_section = "\n\n## Связанные заметки\n"
            for note in linked_notes[:5]:  # Ограничиваем 5 ссылками
                links_section += f"- [[{note}]]\n"
        
        return f"""---
title: {classification.get('summary', 'Новая заметка')[:100]}
category: {category}
priority: {classification.get('priority', 3)}
tags: [{', '.join(tags)}]
created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
---

# {classification.get('summary', 'Новая заметка')}

{text}

## Метаданные
- **Категория**: {category}
- **Приоритет**: {classification.get('priority', 3)}
- **Ключевые слова**: {', '.join(tags)}

{links_section}

---
*Создано автоматически через Telegram бота*
"""
    
    def _generate_filename(self, classification: dict) -> str:
        """Генерация имени файла"""
        category = classification.get('category', 'note')
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        summary = classification.get('summary', 'note')[:30]
        
        # Очистка от специальных символов
        clean_summary = re.sub(r'[^\w\s-]', '', summary)
        clean_summary = re.sub(r'[-\s]+', '_', clean_summary)
        
        return f"{category}_{timestamp}_{clean_summary}.md"
    
    async def _get_existing_notes(self) -> list:
        """Получение списка существующих заметок"""
        notes = []
        for file in self.vault_path.glob("*.md"):
            async with aiofiles.open(file, 'r', encoding='utf-8') as f:
                content = await f.read(500)  # Читаем только начало
                notes.append({
                    'filename': file.stem,
                    'content': content
                })
        return notes
    
    async def _send_notification(self, chat_id: int, filename: str, classification: dict):
        """Отправка уведомления пользователю"""
        # Эта функция требует доступа к боту
        # В реальной реализации нужно передавать context
        pass
# Добавляем в TextHandler новый метод
async def handle_book_summary(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка команд для создания конспекта книги"""
    text = update.message.text
    
    # Проверяем команду на создание конспекта книги
    if text.startswith('/book_summary') or text.startswith('#конспект_книги'):
        book_content = text.replace('/book_summary', '').replace('#конспект_книги', '').strip()
        
        if not book_content:
            await update.message.reply_text(
                "Укажите текст книги или название для анализа.\n"
                "Пример: /book_summary Название: Чистый код\nСодержание..."
            )
            return
        
        await update.message.reply_text("📚 Начинаю анализ книги...")
        
        # Создаем конспект
        from ..services.book_summarizer import BookSummarizer
        summarizer = BookSummarizer()
        
        # Извлекаем название книги если указано
        book_title = None
        if 'Название:' in book_content:
            parts = book_content.split('Название:', 1)
            book_title = parts[1].split('\n')[0].strip()
            book_content = parts[1][len(book_title):].strip()
        
        summary = await summarizer.create_book_summary(book_content, book_title)
        
        if summary:
            # Сохраняем конспект
            saved_path = await summarizer.save_book_summary(summary)
            
            # Добавляем технологии в глобальный стек
            if summary.get('technologies_stack'):
                await summarizer.add_to_global_tech_stack(summary['technologies_stack'])
            
            await update.message.reply_text(
                f"✅ Конспект книги сохранен!\n"
                f"📖 {summary.get('book_title', 'Неизвестная книга')}\n"
                f"📝 Глав: {len(summary.get('chapters', []))}\n"
                f"🛠 Технологий найдено: {len(summary.get('technologies_stack', []))}\n"
                f"📁 Путь: {saved_path}"
            )
        else:
            await update.message.reply_text("❌ Не удалось создать конспект книги")