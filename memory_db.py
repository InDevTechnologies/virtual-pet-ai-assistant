import sqlite3
import numpy as np
from datetime import datetime
import json
import os

try:
    from sentence_transformers import SentenceTransformer
    EMBEDDING_AVAILABLE = True
except ImportError:
    EMBEDDING_AVAILABLE = False

class MemoryDB:
    def __init__(self, db_path="memory.db", persona_path="persona.json"):
        print("[System] Initializing SQLite Memory Vector Database & Persona Engine...")
        self.db_path = db_path
        self.persona_path = persona_path
        
        if EMBEDDING_AVAILABLE:
            self.encoder = SentenceTransformer('all-MiniLM-L6-v2')
        else:
            print("[System Warning] sentence-transformers not installed. Semantic search disabled.")
            
        self._init_db()
        self._init_persona()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                user_text TEXT,
                ai_response TEXT,
                emotion TEXT,
                embedding BLOB
            )
        ''')
        conn.commit()
        conn.close()

    def _init_persona(self):
        if not os.path.exists(self.persona_path):
            default_persona = {
                "name": "Rick",
                "relationship_vibe": "Curious and polite new friend",
                "user_facts": ["I just met my owner."],
                "dynamic_prompt": "You are a helpful, curious, and friendly AI desktop pet."
            }
            self.save_persona(default_persona)

    def load_persona(self):
        try:
            with open(self.persona_path, 'r') as f:
                return json.load(f)
        except Exception:
            return {"name": "Rick", "relationship_vibe": "Friendly", "user_facts": [], "dynamic_prompt": "You are a friendly AI."}

    def save_persona(self, persona_data):
        with open(self.persona_path, 'w') as f:
            json.dump(persona_data, f, indent=4)
        print("[MemoryDB] Subconscious persona successfully updated and saved to disk.")

    def log_interaction(self, user_text, ai_response, emotion):
        if not EMBEDDING_AVAILABLE:
            return
            
        timestamp = datetime.now().isoformat()
        text_to_embed = f"User: {user_text} | AI: {ai_response}"
        embedding = self.encoder.encode(text_to_embed).astype(np.float32).tobytes()
        
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''
            INSERT INTO interactions (timestamp, user_text, ai_response, emotion, embedding)
            VALUES (?, ?, ?, ?, ?)
        ''', (timestamp, user_text, ai_response, emotion, embedding))
        conn.commit()
        conn.close()

    def get_recent_logs(self, limit=15):
        """Fetches the most recent interactions for the Dream State to analyze."""
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('SELECT user_text, ai_response FROM interactions ORDER BY id DESC LIMIT ?', (limit,))
        rows = c.fetchall()
        conn.close()
        
        # Reverse to chronological order
        rows.reverse()
        return [{"user": r[0], "ai": r[1]} for r in rows]

    def search_semantic(self, query, top_k=3):
        if not EMBEDDING_AVAILABLE:
            return []
            
        query_embedding = self.encoder.encode(query).astype(np.float32)
        
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('SELECT user_text, ai_response, embedding FROM interactions')
        rows = c.fetchall()
        conn.close()
        
        if not rows: return []
        
        results = []
        for row in rows:
            user_text, ai_response, emb_blob = row
            db_embedding = np.frombuffer(emb_blob, dtype=np.float32)
            
            similarity = np.dot(query_embedding, db_embedding) / (np.linalg.norm(query_embedding) * np.linalg.norm(db_embedding))
            if similarity > 0.4: 
                results.append((similarity, f"User said: {user_text} | You replied: {ai_response}"))
                
        results.sort(key=lambda x: x[0], reverse=True)
        return [res[1] for res in results[:top_k]]