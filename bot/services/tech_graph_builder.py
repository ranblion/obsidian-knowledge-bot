import re
import json
from typing import List, Dict, Set
from collections import defaultdict
import networkx as nx
from datetime import datetime
from pathlib import Path
import aiofiles
from ..utils.cache import cache
from config import config

class TechGraphBuilder:
    def __init__(self):
        self.vault_path = Path(config.OBSIDIAN_VAULT_PATH)
        self.tech_graph = nx.DiGraph()  # Ориентированный граф для зависимостей
        self.tech_stack = defaultdict(set)  # Стек технологий по категориям
        self._load_known_technologies()
        
    def _load_known_technologies(self):
        """Загрузка известных технологий из базы данных"""
        self.tech_categories = {
            'programming': {
                'languages': {'Python', 'JavaScript', 'Java', 'C++', 'Go', 'Rust', 'TypeScript', 'Swift', 'Kotlin'},
                'frameworks': {'Django', 'Flask', 'React', 'Vue', 'Angular', 'Spring', 'FastAPI', 'Express'},
                'databases': {'PostgreSQL', 'MySQL', 'MongoDB', 'Redis', 'Elasticsearch', 'SQLite'},
                'tools': {'Docker', 'Kubernetes', 'Git', 'CI/CD', 'AWS', 'Azure', 'GCP'}
            },
            'data_science': {
                'ml_frameworks': {'TensorFlow', 'PyTorch', 'Scikit-learn', 'Keras'},
                'analytics': {'Pandas', 'NumPy', 'SciPy', 'Matplotlib', 'Seaborn'},
                'big_data': {'Spark', 'Hadoop', 'Kafka', 'Airflow'}
            },
            'devops': {
                'containers': {'Docker', 'Podman', 'containerd'},
                'orchestration': {'Kubernetes', 'Docker Swarm', 'Nomad'},
                'monitoring': {'Prometheus', 'Grafana', 'ELK Stack'}
            }
        }
        
    async def analyze_note_for_technologies(self, note_content: str) -> Dict[str, List[str]]:
        """Анализ заметки на наличие технологий"""
        found_tech = defaultdict(list)
        content_lower = note_content.lower()
        
        # Поиск технологий по категориям
        for category, subcategories in self.tech_categories.items():
            for subcategory, technologies in subcategories.items():
                for tech in technologies:
                    # Поиск с учетом разных написаний
                    patterns = [
                        tech.lower(),
                        tech.lower().replace('-', ' '),
                        tech.lower().replace(' ', '-'),
                        f'#{tech.lower().replace(" ", "")}',
                        f'[[{tech}]]'
                    ]
                    
                    for pattern in patterns:
                        if pattern in content_lower:
                            found_tech[f"{category}.{subcategory}"].append(tech)
                            break
        
        # Поиск технологий по регулярным выражениям
        tech_patterns = {
            'version': r'\b\d+\.\d+(\.\d+)?\b',  # Версии типа 1.2.3
            'api': r'\bAPI\b|\bREST\b|\bGraphQL\b|\bgRPC\b',
            'cloud': r'\bAWS\b|\bAzure\b|\bGCP\b|\bcloud\b',
            'methodology': r'\bAgile\b|\bScrum\b|\bKanban\b|\bCI/CD\b'
        }
        
        for pattern_name, pattern in tech_patterns.items():
            matches = re.findall(pattern, note_content, re.IGNORECASE)
            if matches:
                found_tech['patterns'].extend(list(set(matches)))
        
        return dict(found_tech)
    
    async def update_tech_graph(self, note_id: str, technologies: Dict[str, List[str]]):
        """Обновление графа технологий на основе заметки"""
        # Добавляем технологии как узлы
        for category_tech_list in technologies.values():
            for tech in category_tech_list:
                if not self.tech_graph.has_node(tech):
                    self.tech_graph.add_node(tech, type='technology')
                
                # Связываем технологию с заметкой
                self.tech_graph.add_edge(note_id, tech, relation='uses')
                self.tech_graph.add_edge(tech, note_id, relation='used_in')
        
        # Определяем зависимости между технологиями
        await self._find_tech_dependencies(technologies)
        
        # Сохраняем граф
        await self._save_tech_graph()
    
    async def _find_tech_dependencies(self, technologies: Dict[str, List[str]]):
        """Поиск зависимостей между технологиями"""
        tech_list = []
        for techs in technologies.values():
            tech_list.extend(techs)
        
        # Простые правила зависимостей
        dependencies = {
            'Django': ['Python'],
            'Flask': ['Python'],
            'React': ['JavaScript'],
            'TypeScript': ['JavaScript'],
            'PyTorch': ['Python'],
            'TensorFlow': ['Python'],
            'Docker': ['Linux'],
            'Kubernetes': ['Docker'],
            'PostgreSQL': ['SQL'],
            'MongoDB': ['NoSQL']
        }
        
        for tech in tech_list:
            if tech in dependencies:
                for dep in dependencies[tech]:
                    if dep in tech_list:
                        self.tech_graph.add_edge(tech, dep, relation='depends_on')
    
    async def get_tech_stack(self) -> Dict[str, List[Dict]]:
        """Получение стека технологий с метаданными"""
        tech_stack = {}
        
        for category, subcategories in self.tech_categories.items():
            tech_stack[category] = []
            for subcategory, technologies in subcategories.items():
                for tech in technologies:
                    if self.tech_graph.has_node(tech):
                        # Собираем статистику по технологии
                        in_degree = self.tech_graph.in_degree(tech)
                        out_degree = self.tech_graph.out_degree(tech)
                        
                        # Находим связанные заметки
                        related_notes = []
                        for neighbor in self.tech_graph.neighbors(tech):
                            if 'note_' in neighbor:
                                related_notes.append(neighbor)
                        
                        tech_stack[category].append({
                            'name': tech,
                            'category': subcategory,
                            'usage_count': in_degree + out_degree,
                            'related_notes': related_notes[:5],  # Ограничиваем 5 заметками
                            'dependencies': list(self.tech_graph.predecessors(tech)),
                            'dependents': list(self.tech_graph.successors(tech))
                        })
        
        return tech_stack
    
    async def generate_tech_report(self) -> str:
        """Генерация отчета по технологиям"""
        tech_stack = await self.get_tech_stack()
        
        report = "# 📊 Отчет по технологическому стеку\n\n"
        report += f"*Сгенерировано: {datetime.now().strftime('%d.%m.%Y %H:%M')}*\n\n"
        
        total_tech = sum(len(techs) for techs in tech_stack.values())
        report += f"## 📈 Общая статистика\n"
        report += f"- Всего технологий в стеке: **{total_tech}**\n"
        
        for category, technologies in tech_stack.items():
            if technologies:
                report += f"\n## 🏷️ {category.upper()}\n"
                
                # Группируем по подкатегориям
                by_subcategory = defaultdict(list)
                for tech in technologies:
                    by_subcategory[tech['category']].append(tech)
                
                for subcat, techs in by_subcategory.items():
                    report += f"\n### {subcat}\n"
                    for tech in sorted(techs, key=lambda x: x['usage_count'], reverse=True):
                        report += f"- **{tech['name']}** "
                        report += f"(используется в {tech['usage_count']} заметках)\n"
                        if tech['dependencies']:
                            report += f"  ↳ Зависит от: {', '.join(tech['dependencies'])}\n"
        
        # Топ технологий
        all_tech = []
        for category_techs in tech_stack.values():
            all_tech.extend(category_techs)
        
        top_tech = sorted(all_tech, key=lambda x: x['usage_count'], reverse=True)[:10]
        if top_tech:
            report += "\n## 🏆 Топ-10 технологий\n"
            for i, tech in enumerate(top_tech, 1):
                report += f"{i}. **{tech['name']}** - {tech['usage_count']} использований\n"
        
        return report
    
    async def _save_tech_graph(self):
        """Сохранение графа технологий"""
        graph_data = {
            'nodes': [
                {'id': node, 'type': self.tech_graph.nodes[node].get('type', 'unknown')}
                for node in self.tech_graph.nodes()
            ],
            'edges': [
                {'source': u, 'target': v, 'relation': self.tech_graph[u][v].get('relation', 'related')}
                for u, v in self.tech_graph.edges()
            ],
            'updated': datetime.now().isoformat()
        }
        
        graph_path = self.vault_path / 'tech_graph.json'
        async with aiofiles.open(graph_path, 'w', encoding='utf-8') as f:
            await f.write(json.dumps(graph_data, ensure_ascii=False, indent=2))
    
    async def visualize_tech_graph(self, output_format: str = 'png'):
        """Визуализация графа технологий"""
        try:
            import matplotlib.pyplot as plt
            
            plt.figure(figsize=(15, 10))
            
            # Раскладка графа
            pos = nx.spring_layout(self.tech_graph, k=1, iterations=50)
            
            # Разные цвета для разных типов узлов
            node_colors = []
            for node in self.tech_graph.nodes():
                if self.tech_graph.nodes[node].get('type') == 'technology':
                    node_colors.append('lightblue')
                else:
                    node_colors.append('lightgreen')
            
            # Рисуем граф
            nx.draw_networkx_nodes(self.tech_graph, pos, node_color=node_colors, node_size=500)
            nx.draw_networkx_edges(self.tech_graph, pos, edge_color='gray', alpha=0.5)
            nx.draw_networkx_labels(self.tech_graph, pos, font_size=8)
            
            plt.title("Граф технологий")
            plt.axis('off')
            
            # Сохраняем изображение
            output_path = self.vault_path / f'tech_graph.{output_format}'
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            return str(output_path)
        except Exception as e:
            print(f"Ошибка визуализации графа: {e}")
            return None