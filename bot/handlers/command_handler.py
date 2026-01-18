from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler
from datetime import datetime, timedelta
import json
from pathlib import Path
from ..utils.calendar_integration import CalendarIntegration
from config import config

class CommandHandler:
    def __init__(self):
        self.vault_path = Path(config.OBSIDIAN_VAULT_PATH)
        self.calendar = CalendarIntegration()
        
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /start"""
        welcome_text = """
        🤖 *Добро пожаловать в Obsidian Knowledge Bot!*
        
        Я помогу вам создать базу знаний в Obsidian:
        
        📝 *Основные команды:*
        /start - Показать это сообщение
        /help - Помощь по использованию
        /stats - Статистика заметок
        /digest - Создать ежедневный дайджест
        /search <запрос> - Поиск по заметкам
        
        🎤 *Как использовать:*
        1. Отправьте голосовое сообщение - я преобразую его в текст
        2. Напишите текст с тегом #заметка
        3. Используйте команды для управления
        
        📊 *Автоматически:*
        • Классификация заметок с помощью AI
        • Создание связей между заметками
        • Синхронизация с вашим FTP сервером
        """
        
        keyboard = [
            [InlineKeyboardButton("📖 Помощь", callback_data="help"),
             InlineKeyboardButton("📊 Статистика", callback_data="stats")],
            [InlineKeyboardButton("🔗 Веб-интерфейс", url=f"http://localhost:5000")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            welcome_text,
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
    
    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /help"""
        help_text = """
        📚 *Помощь по использованию бота*
        
        *Создание заметок:*
        1. 🎤 Голосовое сообщение - автоматически преобразуется в текст
        2. ✍️ Текст с #заметка в начале
        3. 📎 Аудиофайлы (поддерживаются mp3, wav, ogg)
        
        *Форматирование заметок:*
        • Используйте **жирный** и *курсив* в тексте
        • Добавляйте #теги для категоризации
        • Указывайте [ссылки](url) в тексте
        
        *AI-функции:*
        • Автоматическая классификация заметок
        • Поиск связей между заметками
        • Извлечение ключевых слов
        
        *Синхронизация:*
        • Автоматическая синхронизация с FTP каждые 5 минут
        • Веб-интерфейс для просмотра: http://localhost:5000
        
        *Примеры:*
        `#заметка Идея для нового проекта...`
        `#заметка Встреча с командой #встреча #команда`
        """
        
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка команды /stats"""
        try:
            # Сбор статистики
            stats = await self._collect_statistics()
            
            stats_text = f"""
            📊 *Статистика базы знаний*
            
            📝 *Заметки:* {stats['total_notes']}
            📁 *Категории:* {stats['categories']}
            🏷️ *Теги:* {stats['total_tags']}
            📅 *Последняя заметка:* {stats['last_note_date']}
            💾 *Размер базы:* {stats['total_size_mb']:.2f} MB
            
            *Популярные теги:*
            {stats['top_tags']}
            
            *Активность по дням:*
            {stats['activity_by_day']}
            """
            
            await update.message.reply_text(stats_text, parse_mode='Markdown')
            
        except Exception as e:
            await update.message.reply_text(f"Ошибка получения статистики: {str(e)}")
    
    async def create_digest(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Создание ежедневного дайджеста"""
        try:
            # Получаем заметки за последний день
            notes = await self._get_recent_notes(hours=24)
            
            if not notes:
                await update.message.reply_text("За последние 24 часа заметок не создано.")
                return
            
            # Формируем дайджест
            digest = await self._create_digest_content(notes)
            
            # Сохраняем дайджест как отдельную заметку
            digest_filename = f"digest_{datetime.now().strftime('%Y%m%d')}.md"
            digest_path = self.vault_path / digest_filename
            
            async with aiofiles.open(digest_path, 'w', encoding='utf-8') as f:
                await f.write(digest)
            
            # Отправляем в календарь
            await self.calendar.create_daily_digest(notes)
            
            # Отправляем пользователю
            await update.message.reply_text(
                f"📰 Ежедневный дайджест создан!\n"
                f"Файл: {digest_filename}\n"
                f"Заметок в дайджесте: {len(notes)}"
            )
            
        except Exception as e:
            await update.message.reply_text(f"Ошибка создания дайджеста: {str(e)}")
    
    async def search(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Поиск по заметкам"""
        query = ' '.join(context.args)
        if not query:
            await update.message.reply_text("Укажите поисковый запрос: /search <запрос>")
            return
        
        results = await self._search_notes(query)
        
        if not results:
            await update.message.reply_text(f"По запросу '{query}' ничего не найдено.")
            return
        
        response = f"🔍 *Результаты поиска по запросу: {query}*\n\n"
        
        for i, result in enumerate(results[:5], 1):  # Ограничиваем 5 результатами
            response += f"{i}. *{result['title']}*\n"
            response += f"   📅 {result['date']}\n"
            response += f"   📍 {result['path']}\n"
            response += f"   📝 {result['preview']}\n\n"
        
        if len(results) > 5:
            response += f"\n... и еще {len(results) - 5} заметок"
        
        await update.message.reply_text(response, parse_mode='Markdown')
    
    async def _collect_statistics(self) -> dict:
        """Сбор статистики по заметкам"""
        total_notes = 0
        total_size = 0
        categories = set()
        tags = set()
        note_dates = []
        
        for file in self.vault_path.glob("*.md"):
            if file.is_file():
                total_notes += 1
                total_size += file.stat().st_size
                note_dates.append(datetime.fromtimestamp(file.stat().st_mtime))
                
                # Чтение метаданных
                try:
                    async with aiofiles.open(file, 'r', encoding='utf-8') as f:
                        content = await f.read(1000)
                        
                        # Извлечение категорий и тегов
                        if 'category:' in content:
                            cat_start = content.find('category:') + 9
                            cat_end = content.find('\n', cat_start)
                            category = content[cat_start:cat_end].strip()
                            categories.add(category)
                        
                        if 'tags:' in content:
                            tags_start = content.find('tags:') + 5
                            tags_end = content.find('\n', tags_start)
                            tags_str = content[tags_start:tags_end].strip('[] ')
                            for tag in tags_str.split(','):
                                tags.add(tag.strip())
                except:
                    continue
        
        # Анализ активности по дням
        activity = {}
        for date in note_dates:
            day = date.strftime('%Y-%m-%d')
            activity[day] = activity.get(day, 0) + 1
        
        # Топ 5 тегов
        top_tags = "\n".join([f"• #{tag}" for tag in list(tags)[:5]])
        
        return {
            'total_notes': total_notes,
            'categories': len(categories),
            'total_tags': len(tags),
            'last_note_date': max(note_dates).strftime('%d.%m.%Y %H:%M') if note_dates else 'Нет заметок',
            'total_size_mb': total_size / (1024 * 1024),
            'top_tags': top_tags,
            'activity_by_day': "\n".join([f"• {day}: {count} заметок" 
                                         for day, count in list(activity.items())[-5:]])
        }
    
    async def _get_recent_notes(self, hours: int = 24) -> list:
        """Получение заметок за последние N часов"""
        notes = []
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        for file in self.vault_path.glob("*.md"):
            if file.is_file():
                mtime = datetime.fromtimestamp(file.stat().st_mtime)
                if mtime > cutoff_time:
                    async with aiofiles.open(file, 'r', encoding='utf-8') as f:
                        content = await f.read(2000)  # Читаем первые 2000 символов
                        
                        # Извлечение заголовка
                        title = file.stem
                        if content.startswith('# '):
                            title_line = content.split('\n')[0]
                            title = title_line[2:].strip()
                        
                        notes.append({
                            'title': title,
                            'path': file.name,
                            'content': content[:500],
                            'date': mtime.strftime('%H:%M'),
                            'full_path': str(file)
                        })
        
        return sorted(notes, key=lambda x: x['date'], reverse=True)
    
    async def _create_digest_content(self, notes: list) -> str:
        """Создание содержимого дайджеста"""
        digest = f"""# Ежедневный дайджест {datetime.now().strftime('%d.%m.%Y')}

## 📊 Обзор дня
Всего заметок за день: {len(notes)}

## 📝 Созданные заметки
"""
        
        for note in notes:
            digest += f"\n### {note['title']}\n"
            digest += f"*Время: {note['date']}*\n\n"
            digest += f"{note['content'][:300]}...\n"
            digest += f"[[{note['path'].replace('.md', '')}]]\n"
            digest += "---\n"
        
        digest += f"""
## 🎯 Итоги дня
{len(notes)} заметок добавлено в базу знаний.

*Дата создания дайджеста: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
        
        return digest
    
    async def _search_notes(self, query: str) -> list:
        """Поиск заметок по запросу"""
        results = []
        query_lower = query.lower()
        
        for file in self.vault_path.glob("*.md"):
            if file.is_file():
                try:
                    async with aiofiles.open(file, 'r', encoding='utf-8') as f:
                        content = await f.read()
                        
                        # Поиск в содержимом
                        if query_lower in content.lower():
                            # Извлечение заголовка
                            title = file.stem
                            lines = content.split('\n')
                            for line in lines[:5]:
                                if line.startswith('# '):
                                    title = line[2:].strip()
                                    break
                            
                            # Создание превью
                            preview_start = max(0, content.lower().find(query_lower) - 50)
                            preview = content[preview_start:preview_start + 150]
                            if preview_start > 0:
                                preview = "..." + preview
                            
                            results.append({
                                'title': title,
                                'path': file.name,
                                'date': datetime.fromtimestamp(file.stat().st_mtime).strftime('%d.%m.%Y'),
                                'preview': preview,
                                'full_path': str(file)
                            })
                except:
                    continue
        
        return sorted(results, key=lambda x: x['date'], reverse=True)
    # Добавляем новые команды
async def tech_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Генерация отчета по технологиям"""
    from ..services.tech_graph_builder import TechGraphBuilder
    
    await update.message.reply_text("🔍 Анализирую стек технологий...")
    
    tech_builder = TechGraphBuilder()
    report = await tech_builder.generate_tech_report()
    
    # Сохраняем отчет в файл
    report_path = Path(config.OBSIDIAN_VAULT_PATH) / 'tech_report.md'
    async with aiofiles.open(report_path, 'w', encoding='utf-8') as f:
        await f.write(report)
    
    # Отправляем пользователю
    await update.message.reply_document(
        document=open(report_path, 'rb'),
        filename='tech_report.md',
        caption="📊 Отчет по технологическому стеку"
    )
    
    # Пытаемся создать визуализацию
    viz_path = await tech_builder.visualize_tech_graph()
    if viz_path:
        await update.message.reply_photo(
            photo=open(viz_path, 'rb'),
            caption="📈 Визуализация графа технологий"
        )

async def show_tech_stack(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показ текущего стека технологий"""
    from ..services.tech_graph_builder import TechGraphBuilder
    
    tech_builder = TechGraphBuilder()
    tech_stack = await tech_builder.get_tech_stack()
    
    response = "🛠 *Текущий стек технологий*\n\n"
    
    for category, technologies in tech_stack.items():
        if technologies:
            response += f"*{category.upper()}*\n"
            for tech in technologies[:5]:  # Показываем по 5 технологий из каждой категории
                response += f"• {tech['name']} ({tech['usage_count']} использований)\n"
            if len(technologies) > 5:
                response += f"... и еще {len(technologies) - 5} технологий\n"
            response += "\n"
    
    await update.message.reply_text(response, parse_mode='Markdown')