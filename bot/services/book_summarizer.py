import re
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path
import aiofiles
from openai import OpenAI
from ..utils.cache import cache
from config import config

class BookSummarizer:
    def __init__(self):
        self.client = OpenAI(api_key=config.OPENAI_API_KEY)
        self.vault_path = Path(config.OBSIDIAN_VAULT_PATH)
        
    async def create_book_summary(self, book_content: str, book_title: str = None) -> Dict[str, any]:
        """Создание структурированного конспекта книги по главам"""
        
        prompt = f"""
        Проанализируй текст книги и создай структурированный конспект.
        
        {f"Название книги: {book_title}" if book_title else ""}
        
        Текст книги:
        {book_content[:15000]}  # Ограничиваем для экономии токенов
        
        Верни JSON со следующей структурой:
        {{
            "book_title": "Название книги",
            "author": "Автор если определен",
            "summary": "Краткое содержание книги (2-3 абзаца)",
            "key_ideas": ["Ключевая идея 1", "Ключевая идея 2", ...],
            "chapters": [
                {{
                    "number": 1,
                    "title": "Название главы",
                    "summary": "Краткое содержание главы",
                    "key_points": ["Пункт 1", "Пункт 2", ...],
                    "quotes": ["Цитата 1", "Цитата 2", ...],
                    "technologies_mentioned": ["Технология 1", "Технология 2", ...]
                }}
            ],
            "technologies_stack": ["Технология 1", "Технология 2", ...],
            "action_items": ["Действие 1", "Действие 2", ...],
            "tags": ["тег1", "тег2", ...]
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.3  # Более консервативно для точности
            )
            
            summary = json.loads(response.choices[0].message.content)
            
            # Обогащаем данными о технологиях
            if 'technologies_stack' not in summary:
                summary['technologies_stack'] = await self._extract_technologies(summary)
            
            return summary
            
        except Exception as e:
            print(f"Ошибка создания конспекта: {e}")
            return None
    
    async def _extract_technologies(self, book_summary: Dict) -> List[str]:
        """Извлечение технологий из конспекта книги"""
        all_text = f"{book_summary.get('summary', '')} "
        all_text += " ".join(book_summary.get('key_ideas', []))
        
        for chapter in book_summary.get('chapters', []):
            all_text += f" {chapter.get('summary', '')} "
            all_text += " ".join(chapter.get('key_points', []))
        
        # Используем TechGraphBuilder для анализа
        from .tech_graph_builder import TechGraphBuilder
        tech_analyzer = TechGraphBuilder()
        
        tech_result = await tech_analyzer.analyze_note_for_technologies(all_text)
        
        # Собираем все уникальные технологии
        all_tech = set()
        for tech_list in tech_result.values():
            all_tech.update(tech_list)
        
        return list(all_tech)
    
    async def save_book_summary(self, summary: Dict[str, any]) -> str:
        """Сохранение конспекта книги в виде заметок"""
        book_title = summary.get('book_title', 'Неизвестная книга')
        safe_title = re.sub(r'[^\w\s-]', '', book_title).replace(' ', '_')
        
        # Создаем папку для книги
        book_folder = self.vault_path / 'books' / safe_title
        book_folder.mkdir(parents=True, exist_ok=True)
        
        # 1. Основной файл книги
        main_content = self._create_main_book_note(summary, safe_title)
        main_path = book_folder / f"{safe_title}.md"
        
        async with aiofiles.open(main_path, 'w', encoding='utf-8') as f:
            await f.write(main_content)
        
        # 2. Файлы для каждой главы
        for chapter in summary.get('chapters', []):
            chapter_content = self._create_chapter_note(chapter, summary, safe_title)
            chapter_safe_title = re.sub(r'[^\w\s-]', '', chapter.get('title', f"chapter_{chapter.get('number', 1)}"))
            chapter_path = book_folder / f"{chapter_safe_title}.md"
            
            async with aiofiles.open(chapter_path, 'w', encoding='utf-8') as f:
                await f.write(chapter_content)
        
        # 3. Файл со стеком технологий
        if summary.get('technologies_stack'):
            tech_content = self._create_tech_stack_note(summary, safe_title)
            tech_path = book_folder / "tech_stack.md"
            
            async with aiofiles.open(tech_path, 'w', encoding='utf-8') as f:
                await f.write(tech_content)
        
        return str(main_path)
    
    def _create_main_book_note(self, summary: Dict, safe_title: str) -> str:
        """Создание основной заметки о книге"""
        book_title = summary.get('book_title', 'Неизвестная книга')
        
        content = f"""# 📚 {book_title}

{summary.get('author', 'Автор неизвестен')}

## 📖 Краткое содержание
{summary.get('summary', '')}

## 💡 Ключевые идеи
{chr(10).join(f'- {idea}' for idea in summary.get('key_ideas', []))}

## 🏷️ Теги
{chr(10).join(f'#{tag}' for tag in summary.get('tags', ['книга', 'конспект']))}

## 📋 Содержание
"""
        
        for chapter in summary.get('chapters', []):
            chapter_title = chapter.get('title', f"Глава {chapter.get('number')}")
            content += f"{chapter.get('number')}. [[{chapter_title}]]\n"
        
        content += f"""
## 🛠 Технологии
[[tech_stack|Стек технологий упомянутых в книге]]

## 🎯 Рекомендации к действию
{chr(10).join(f'- {item}' for item in summary.get('action_items', []))}

---
*Конспект создан автоматически {datetime.now().strftime('%d.%m.%Y %H:%M')}*
"""
        
        return content
    
    def _create_chapter_note(self, chapter: Dict, book_summary: Dict, book_safe_title: str) -> str:
        """Создание заметки для главы"""
        chapter_title = chapter.get('title', f"Глава {chapter.get('number')}")
        book_title = book_summary.get('book_title', 'Неизвестная книга')
        
        content = f"""# {chapter_title}

[[{book_title}|← Назад к книге]]

## 📝 Содержание главы
{chapter.get('summary', '')}

## 🔑 Ключевые моменты
{chr(10).join(f'- {point}' for point in chapter.get('key_points', []))}

## 💬 Цитаты
{chr(10).join(f'> {quote}' for quote in chapter.get('quotes', []))}

## 🛠 Упомянутые технологии
{chr(10).join(f'- {tech}' for tech in chapter.get('technologies_mentioned', []))}

---
*Глава {chapter.get('number')} книги "{book_title}"*
"""
        
        return content
    
    def _create_tech_stack_note(self, summary: Dict, book_safe_title: str) -> str:
        """Создание заметки со стеком технологий книги"""
        book_title = summary.get('book_title', 'Неизвестная книга')
        
        content = f"""# 🛠 Стек технологий: {book_title}

[[{book_title}|← Назад к книге]]

## 📊 Все упомянутые технологии
{chr(10).join(f'- [[{tech}]]' for tech in summary.get('technologies_stack', []))}

## 🎯 Рекомендации по изучению

### Высокий приоритет
*Технологии, критически важные для понимания книги*

### Средний приоритет
*Дополнительные технологии, расширяющие понимание*

### Низкий приоритет
*Специфичные технологии для углубленного изучения*

## 🔗 Связи с другими заметками
<!-- Автоматически заполнятся ссылки на заметки где упоминаются эти технологии -->

---
*Сгенерировано автоматически {datetime.now().strftime('%d.%m.%Y %H:%M')}*
"""
        
        return content
    
    async def add_to_global_tech_stack(self, technologies: List[str]):
        """Добавление технологий из книги в глобальный стек"""
        # Этот метод будет интегрирован с TechGraphBuilder
        tech_graph_path = self.vault_path / 'global_tech_stack.md'
        
        if not tech_graph_path.exists():
            await self._create_global_tech_stack_file()
        
        async with aiofiles.open(tech_graph_path, 'r', encoding='utf-8') as f:
            content = await f.read()
        
        # Добавляем новые технологии
        existing_tech = re.findall(r'\[\[([^\]]+)\]\]', content)
        new_tech = [tech for tech in technologies if tech not in existing_tech]
        
        if new_tech:
            # Находим место для вставки
            lines = content.split('\n')
            for i, line in enumerate(lines):
                if '## Все технологии' in line:
                    insert_pos = i + 1
                    for tech in new_tech:
                        lines.insert(insert_pos, f"- [[{tech}]]")
                    break
            
            async with aiofiles.open(tech_graph_path, 'w', encoding='utf-8') as f:
                await f.write('\n'.join(lines))
    
    async def _create_global_tech_stack_file(self):
        """Создание глобального файла стека технологий"""
        content = """# 🗃️ Глобальный стек технологий

*Все технологии упомянутые во всех книгах и заметках*

## 📊 Статистика
- Всего технологий: 0
- Категорий: 0
- Последнее обновление: {datetime.now().strftime('%d.%m.%Y %H:%M')}

## 🏷️ По категориям

### Языки программирования

### Фреймворки

### Базы данных

### Инструменты

## 📚 Из книг

## 📝 Из заметок

## Все технологии

---
*Файл обновляется автоматически при добавлении новых заметок и книг*
"""
        
        global_tech_path = self.vault_path / 'global_tech_stack.md'
        async with aiofiles.open(global_tech_path, 'w', encoding='utf-8') as f:
            await f.write(content)