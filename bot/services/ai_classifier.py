from openai import OpenAI
import json
from typing import List, Dict
from config import config
from ..utils.cache import cache

class AIClassifier:
    def __init__(self):
        self.client = OpenAI(api_key=config.OPENAI_API_KEY)
        
    @cache(ttl=config.CACHE_TTL)
    async def classify_note(self, text: str) -> Dict[str, any]:
        """Классификация заметки с помощью AI"""
        prompt = f"""
        Проанализируй текст и верни JSON с:
        1. Категория (одна из: идея, задача, контакт, ссылка, цитата, код)
        2. Ключевые теги (массив до 5 тегов)
        3. Приоритет (от 1 до 5)
        4. Краткое содержание (до 100 символов)
        
        Текст: {text[:2000]}
        """
        
        response = self.client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        
        return json.loads(response.choices[0].message.content)
    
    async def find_links(self, current_note: str, existing_notes: List[str]) -> List[str]:
        """Поиск связей между заметками"""
        prompt = f"""
        Найди возможные связи текущей заметки с существующими.
        Текущая заметка: {current_note[:1000]}
        Существующие заметки: {existing_notes[:10]}
        
        Верни массив названий связанных заметок.
        """
        
        response = self.client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}]
        )
        
        return json.loads(response.choices[0].message.content)

async def extract_technologies(self, text: str) -> List[Dict]:
    """AI-извлечение технологий из текста"""
    prompt = f"""
    Извлеки все упомянутые технологии из текста.
    Учитывай: языки программирования, фреймворки, библиотеки, инструменты.
    
    Текст: {text[:2000]}
    
    Верни JSON: {{"technologies": ["Tech1", "Tech2", ...]}}
    """
    
    response = self.client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )
    
    result = json.loads(response.choices[0].message.content)
    return result.get('technologies', [])