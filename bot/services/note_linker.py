import re
from typing import List, Dict
from datetime import datetime
from pathlib import Path
import networkx as nx
import json
from ..utils.cache import cache
from config import config

class NoteLinker:
    def __init__(self):
        self.vault_path = Path(config.OBSIDIAN_VAULT_PATH)
        self.graph = nx.Graph()
        self._build_graph()
        
    def _build_graph(self):
        """Построение графа связей между заметками"""
        # Загрузка существующих связей
        for file in self.vault_path.glob("*.md"):
            if file.is_file():
                try:
                    with open(file, 'r', encoding='utf-8') as f:
                        content = f.read()
                        self._extract_links(file.stem, content)
                except:
                    continue
    
    def _extract_links(self, source_note: str, content: str):
        """Извлечение ссылок из содержимого заметки"""
        # Поиск ссылок в формате Obsidian [[note_name]]
        pattern = r'\[\[([^\]]+)\]\]'
        links = re.findall(pattern, content)
        
        for link in links:
            # Очистка ссылки (может содержать псевдоним [[note|alias]])
            target = link.split('|')[0].strip()
            self.graph.add_edge(source_note, target)
    
    @cache(ttl=3600)
    async def find_links(self, new_note_content: str, existing_notes: List[Dict]) -> List[str]:
        """Поиск связей для новой заметки"""
        links = []
        
        # Извлечение ключевых слов
        keywords = self._extract_keywords(new_note_content)
        
        # Поиск по ключевым словам в существующих заметках
        for note in existing_notes:
            note_name = note['filename']
            note_content = note['content']
            
            # Проверка совпадения ключевых слов
            for keyword in keywords[:10]:  # Ограничиваем 10 ключевыми словами
                if keyword.lower() in note_content.lower():
                    links.append(note_name)
                    break
            
            # Проверка по графу связей
            if note_name in self.graph:
                # Ищем заметки, связанные с текущей через 2 шага
                for neighbor in self.graph.neighbors(note_name):
                    if neighbor not in links:
                        links.append(neighbor)
        
        # Ограничиваем количество ссылок
        return list(set(links))[:5]  # Максимум 5 ссылок
    
    def _extract_keywords(self, text: str, max_keywords: int = 20) -> List[str]:
        """Извлечение ключевых слов из текста"""
        # Удаляем стоп-слова
        stop_words = {'и', 'в', 'на', 'с', 'по', 'для', 'не', 'что', 'это', 'как', 'но', 'а', 'или'}
        
        # Извлекаем слова
        words = re.findall(r'\b[а-яА-Яa-zA-Z]{3,}\b', text.lower())
        
        # Фильтруем и считаем частоту
        word_freq = {}
        for word in words:
            if word not in stop_words and not word.isdigit():
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Сортируем по частоте
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        
        return [word for word, freq in sorted_words[:max_keywords]]
    
    def update_graph(self, note_name: str, links: List[str]):
        """Обновление графа связей"""
        for link in links:
            self.graph.add_edge(note_name, link)
        
        # Сохранение графа для будущего использования
        self._save_graph()
    
    def _save_graph(self):
        """Сохранение графа связей"""
        graph_data = {
            'nodes': list(self.graph.nodes()),
            'edges': list(self.graph.edges()),
            'updated': datetime.now().isoformat()
        }
        
        graph_path = self.vault_path / '.graph.json'
        with open(graph_path, 'w', encoding='utf-8') as f:
            json.dump(graph_data, f, ensure_ascii=False, indent=2)
    
    def get_suggested_connections(self, note_name: str) -> List[str]:
        """Получение предложений по связям для заметки"""
        if note_name not in self.graph:
            return []
        
        suggestions = []
        
        # Ищем заметки, связанные через общих соседей
        neighbors = list(self.graph.neighbors(note_name))
        
        for neighbor in neighbors:
            neighbor_neighbors = list(self.graph.neighbors(neighbor))
            for nn in neighbor_neighbors:
                if nn != note_name and nn not in neighbors and nn not in suggestions:
                    suggestions.append(nn)
        
        return suggestions[:10]  # Ограничиваем 10 предложениями