from flask import Flask, render_template, request, jsonify
import sqlite3
from pathlib import Path
from config import config

app = Flask(__name__)

def get_db_connection():
    conn = sqlite3.connect('notes.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/notes', methods=['GET'])
def get_notes():
    conn = get_db_connection()
    notes = conn.execute('SELECT * FROM notes ORDER BY created_at DESC').fetchall()
    conn.close()
    return jsonify([dict(note) for note in notes])

@app.route('/api/notes/<int:note_id>', methods=['PUT'])
def update_note(note_id):
    data = request.json
    conn = get_db_connection()
    conn.execute('UPDATE notes SET title = ?, content = ? WHERE id = ?',
                 (data['title'], data['content'], note_id))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/graph')
def graph_view():
    """Граф связей между заметками"""
    return render_template('graph.html')