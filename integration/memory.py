"""
JARVIS MK37 - JSON-based Persistent Memory
"""

import json
import threading
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List
from .config import MEMORY_FILE
from .logger import logger

class Memory:
    """Persistent memory system using JSON"""
    
    def __init__(self):
        self.memory_file = MEMORY_FILE
        self.lock = threading.RLock()
        self.data = self._load()
    
    def _load(self) -> Dict:
        """Load memory from JSON file"""
        if self.memory_file.exists():
            try:
                data = json.loads(self.memory_file.read_text(encoding='utf-8'))
                logger.system(f"Memory loaded: {len(data)} entries")
                return data
            except Exception as e:
                logger.error(f"Memory load failed", e)
                return self._default_structure()
        return self._default_structure()
    
    def _default_structure(self) -> Dict:
        """Create default memory structure"""
        return {
            "tasks": [],
            "completed_tasks": [],
            "threats": [],
            "network_state": {},
            "automation_history": [],
            "server_connections": [],
            "metadata": {
                "created": datetime.now().isoformat(),
                "last_updated": datetime.now().isoformat(),
                "version": "3.0"
            }
        }
    
    def _save(self):
        """Save memory to JSON file"""
        with self.lock:
            try:
                self.data["metadata"]["last_updated"] = datetime.now().isoformat()
                self.memory_file.write_text(
                    json.dumps(self.data, ensure_ascii=False, indent=2),
                    encoding='utf-8'
                )
            except Exception as e:
                logger.error(f"Memory save failed", e)
    
    # ══════════ Task Management ══════════
    def add_task(self, task: str, priority: str = "normal", due_date: str = ""):
        """Add new task"""
        with self.lock:
            task_obj = {
                "id": len(self.data["tasks"]) + 1,
                "task": task,
                "priority": priority,
                "due_date": due_date,
                "created": datetime.now().isoformat(),
                "status": "pending"
            }
            self.data["tasks"].append(task_obj)
            self._save()
            logger.system(f"Task added: {task}")
            return task_obj["id"]
    
    def get_pending_tasks(self) -> List[Dict]:
        """Get all pending tasks"""
        with self.lock:
            return [t for t in self.data["tasks"] if t["status"] == "pending"]
    
    def complete_task(self, task_id: int):
        """Mark task as completed"""
        with self.lock:
            for t in self.data["tasks"]:
                if t["id"] == task_id:
                    t["status"] = "done"
                    t["completed"] = datetime.now().isoformat()
                    self.data["completed_tasks"].append(t)
                    self._save()
                    logger.system(f"Task #{task_id} completed")
                    return
    
    # ══════════ Threat Logging ══════════
    def log_threat(self, threat_type: str, details: str, severity: str = "MEDIUM"):
        """Log security threat"""
        with self.lock:
            threat = {
                "type": threat_type,
                "details": details,
                "severity": severity,
                "timestamp": datetime.now().isoformat()
            }
            self.data["threats"].append(threat)
            self._save()
            logger.security(f"{threat_type}: {details}", threat_type, severity)
    
    def get_recent_threats(self, n: int = 10) -> List[Dict]:
        """Get recent threats"""
        with self.lock:
            return self.data["threats"][-n:]
    
    # ══════════ Network State ══════════
    def update_network_state(self, state: Dict):
        """Update network monitoring state"""
        with self.lock:
            self.data["network_state"] = {
                **self.data.get("network_state", {}),
                **state,
                "updated": datetime.now().isoformat()
            }
            self._save()
    
    def get_network_state(self) -> Dict:
        """Get current network state"""
        with self.lock:
            return self.data.get("network_state", {})
    
    # ══════════ Automation History ══════════
    def log_automation(self, action: str, result: str, status: str = "success"):
        """Log automation action"""
        with self.lock:
            entry = {
                "action": action,
                "result": result,
                "status": status,
                "timestamp": datetime.now().isoformat()
            }
            self.data["automation_history"].append(entry)
            self._save()
    
    def get_automation_history(self, n: int = 20) -> List[Dict]:
        """Get automation history"""
        with self.lock:
            return self.data["automation_history"][-n:]
    
    # ══════════ Connection Tracking ══════════
    def log_connection(self, client_id: str, action: str, details: str = ""):
        """Log server connection"""
        with self.lock:
            conn = {
                "client_id": client_id,
                "action": action,
                "details": details,
                "timestamp": datetime.now().isoformat()
            }
            self.data["server_connections"].append(conn)
            self._save()
    
    def get_connections(self, n: int = 50) -> List[Dict]:
        """Get recent connections"""
        with self.lock:
            return self.data["server_connections"][-n:]
    
    # ══════════ Generic Get/Set ══════════
    def set(self, key: str, value: Any):
        """Set custom key-value"""
        with self.lock:
            self.data[key] = value
            self._save()
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get custom key-value"""
        with self.lock:
            return self.data.get(key, default)

# Global memory instance
memory = Memory()
