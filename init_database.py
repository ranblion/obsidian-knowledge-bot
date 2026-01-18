import sqlite3
from pathlib import Path
import json
from datetime import datetime

def init_database():
    """Инициализация базы данных SQLite"""
    db_path = Path('notes.db')
    
    if db_path.exists():
        print("База данных уже существует")
        return
    
    conn = sqlite3.connect('notes.db')
    cursor = conn.cursor()
    
    # Создание таблицы заметок
    cursor.execute('''
    CREATE TABLE notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT,
        category TEXT,
        tags TEXT,
        priority INTEGER DEFAULT 3,
        file_path TEXT UNIQUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        ai_metadata TEXT
    )
    ''')
    
    # Создание таблицы связей
    cursor.execute('''
    CREATE TABLE note_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_note_id INTEGER,
        target_note_id INTEGER,
        link_type TEXT,
        strength REAL DEFAULT 1.0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (source_note_id) REFERENCES notes (id),
        FOREIGN KEY (target_note_id) REFERENCES notes (id)
    )
    ''')
    
    # Создание таблицы пользователей
    cursor.execute('''
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        telegram_id INTEGER UNIQUE,
        username TEXT,
        first_name TEXT,
        last_name TEXT,
        settings TEXT DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Создание таблицы задач
    cursor.execute('''
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id TEXT UNIQUE,
        task_type TEXT,
        status TEXT DEFAULT 'pending',
        data TEXT,
        result TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        completed_at TIMESTAMP
    )
    ''')
    
    # Создание индексов
    cursor.execute('CREATE INDEX idx_notes_category ON notes(category)')
    cursor.execute('CREATE INDEX idx_notes_tags ON notes(tags)')
    cursor.execute('CREATE INDEX idx_notes_created ON notes(created_at)')
    cursor.execute('CREATE INDEX idx_tasks_status ON tasks(status)')
    cursor.execute('CREATE INDEX idx_links_source ON note_links(source_note_id)')
    
    conn.commit()
    conn.close()
    
    print("База данных успешно создана")
    
    # Создание начальных настроек
    create_default_settings()

def create_default_settings():
    """Создание файла настроек по умолчанию"""
    default_settings = {
        "ftp": {
            "sync_interval": 300,
            "auto_sync": True,
            "compression": True
        },
        "ai": {
            "enabled": True,
            "model": "gpt-3.5-turbo",
            "max_tokens": 1000,
            "temperature": 0.7
        },
        "notifications": {
            "daily_digest": True,
            "digest_time": "20:00",
            "calendar_integration": True
        },
        "audio": {
            "compression_quality": "medium",
            "auto_delete_original": False,
            "sample_rate": 22050
        }
    }
    
    settings_path = Path('settings.json')
    with open(settings_path, 'w', encoding='utf-8') as f:
        json.dump(default_settings, f, indent=2, ensure_ascii=False)
    
    print("Настройки по умолчанию созданы")

if __name__ == '__main__':
    init_database()