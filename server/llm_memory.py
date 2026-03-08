"""
LLM Memory System
=================
Keeps LLM context clean by storing facts externally.
Smaller LLMs can query memory instead of keeping everything in prompt.
"""

import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path


class LLMMemory:
    """
    Simple memory system for LLM context management.

    Memory types:
    - project: What the user is working on (building type, size, etc.)
    - preference: User preferences discovered during conversation
    - result: Results of previous operations
    - fact: Key facts extracted from conversation
    """

    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = Path(__file__).parent / "llm_memory.db"
        self.db_path = str(db_path)
        self._init_db()

    def _init_db(self):
        """Create tables if they don't exist."""
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        # Memory table - stores facts/context
        c.execute('''CREATE TABLE IF NOT EXISTS memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory_type TEXT,           -- project, preference, result, fact
            key TEXT,                   -- identifier (e.g., "building_type", "wall_count")
            value TEXT,                 -- the actual content
            confidence REAL DEFAULT 1.0,-- how confident we are (0-1)
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP,       -- optional expiry
            UNIQUE(memory_type, key)
        )''')

        # Conversation summary table - compressed history
        c.execute('''CREATE TABLE IF NOT EXISTS conversation_summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            summary TEXT,
            turn_count INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')

        conn.commit()
        conn.close()

    def remember(self, memory_type: str, key: str, value: str, confidence: float = 1.0, expires_in_hours: int = None):
        """
        Store a memory. Updates if key already exists.

        Examples:
            memory.remember("project", "building_type", "residential house")
            memory.remember("preference", "wall_type", "brick exterior")
            memory.remember("result", "last_wall_count", "16 walls created")
        """
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        expires_at = None
        if expires_in_hours:
            from datetime import timedelta
            expires_at = datetime.now() + timedelta(hours=expires_in_hours)

        c.execute('''INSERT INTO memory (memory_type, key, value, confidence, updated_at, expires_at)
                     VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, ?)
                     ON CONFLICT(memory_type, key) DO UPDATE SET
                        value = excluded.value,
                        confidence = excluded.confidence,
                        updated_at = CURRENT_TIMESTAMP,
                        expires_at = excluded.expires_at''',
                  (memory_type, key, value, confidence, expires_at))

        conn.commit()
        conn.close()
        print(f"   💾 Remembered: {memory_type}.{key} = {value[:50]}...")

    def recall(self, memory_type: str = None, key: str = None, limit: int = 10) -> List[Dict]:
        """
        Retrieve memories. Can filter by type and/or key.

        Examples:
            memory.recall("project")  # All project context
            memory.recall(key="building")  # Anything about "building"
            memory.recall()  # All recent memories
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        query = "SELECT * FROM memory WHERE (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)"
        params = []

        if memory_type:
            query += " AND memory_type = ?"
            params.append(memory_type)

        if key:
            query += " AND key LIKE ?"
            params.append(f"%{key}%")

        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)

        c.execute(query, params)
        rows = c.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    def recall_for_prompt(self, query: str = None, max_tokens: int = 500) -> str:
        """
        Get relevant memories formatted for LLM prompt.
        Keeps it concise for smaller LLMs.
        """
        memories = []

        # Always include project context
        project_memories = self.recall("project", limit=5)
        if project_memories:
            memories.append("Project Context:")
            for m in project_memories:
                memories.append(f"  - {m['key']}: {m['value']}")

        # Include recent results (last 3)
        result_memories = self.recall("result", limit=3)
        if result_memories:
            memories.append("Recent Results:")
            for m in result_memories:
                memories.append(f"  - {m['value']}")

        # Include preferences
        pref_memories = self.recall("preference", limit=3)
        if pref_memories:
            memories.append("User Preferences:")
            for m in pref_memories:
                memories.append(f"  - {m['key']}: {m['value']}")

        if not memories:
            return ""

        result = "\n".join(memories)

        # Truncate if too long (rough estimate: 4 chars per token)
        max_chars = max_tokens * 4
        if len(result) > max_chars:
            result = result[:max_chars] + "\n  ... (more in memory)"

        return result

    def forget(self, memory_type: str = None, key: str = None):
        """
        Clear memories. Can be selective or clear all.

        Examples:
            memory.forget("result")  # Clear all results
            memory.forget(key="wall")  # Forget anything about walls
            memory.forget()  # Clear everything
        """
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        if memory_type and key:
            c.execute("DELETE FROM memory WHERE memory_type = ? AND key = ?", (memory_type, key))
        elif memory_type:
            c.execute("DELETE FROM memory WHERE memory_type = ?", (memory_type,))
        elif key:
            c.execute("DELETE FROM memory WHERE key LIKE ?", (f"%{key}%",))
        else:
            c.execute("DELETE FROM memory")

        conn.commit()
        conn.close()
        print("   🗑️ Memory cleared")

    def summarize_conversation(self, messages: List[Dict]) -> str:
        """
        Create a compressed summary of conversation history.
        Useful for maintaining context without full history.
        """
        if not messages:
            return ""

        # Extract key points from messages
        points = []
        for msg in messages[-10:]:  # Last 10 messages
            content = msg.get("content", "")
            if isinstance(content, list):
                content = " ".join([b.get("text", "") for b in content if isinstance(b, dict)])

            role = msg.get("role", "user")
            if role == "user" and len(content) > 20:
                # Truncate long user messages
                points.append(f"User asked: {content[:100]}...")
            elif role == "assistant" and len(content) > 20:
                points.append(f"Assistant: {content[:100]}...")

        summary = "\n".join(points[-5:])  # Keep last 5 points

        # Store summary
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("INSERT INTO conversation_summary (summary, turn_count) VALUES (?, ?)",
                  (summary, len(messages)))
        conn.commit()
        conn.close()

        return summary

    def get_context_for_llm(self, current_query: str) -> Dict:
        """
        Get all relevant context for the LLM in a structured format.
        Returns dict with 'memory', 'summary', and 'hints'.
        """
        return {
            "memory": self.recall_for_prompt(current_query),
            "recent_results": [m["value"] for m in self.recall("result", limit=2)],
            "project": {m["key"]: m["value"] for m in self.recall("project", limit=5)},
        }


# Global instance
_memory = None

def get_memory() -> LLMMemory:
    """Get the global memory instance."""
    global _memory
    if _memory is None:
        _memory = LLMMemory()
    return _memory


# Convenience functions for tools to use
def remember(memory_type: str, key: str, value: str, **kwargs):
    """Quick way to store a memory."""
    get_memory().remember(memory_type, key, value, **kwargs)

def recall(memory_type: str = None, key: str = None, **kwargs) -> List[Dict]:
    """Quick way to retrieve memories."""
    return get_memory().recall(memory_type, key, **kwargs)

def recall_context() -> str:
    """Get memory context formatted for LLM prompt."""
    return get_memory().recall_for_prompt()
