import json
from pathlib import Path
from datetime import datetime

class StateManager:
    def __init__(self, state_file_path: Path):
        self.state_file_path = state_file_path
        self.json_file_path = state_file_path.with_suffix(".json")
        
        # Default state structure
        self.state = {
            "task_id": "",
            "status": "idle",  # idle, parent_running, child_running, hitl_pending, approved, rejected, failed
            "task_description": "",
            "current_attempt": 0,
            "max_attempts": 5,
            "logs": [],
            "diff": "",
            "last_test_output": "",
            "updated_at": ""
        }
        self.load_state()

    def load_state(self):
        """Loads state from JSON if it exists, otherwise initializes a blank slate."""
        if self.json_file_path.exists():
            try:
                with open(self.json_file_path, "r", encoding="utf-8") as f:
                    self.state = json.load(f)
            except Exception:
                pass

    def save_state(self):
        """Saves current state in JSON format and renders it to a beautiful STATE.md markdown file."""
        self.state["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Save JSON
        with open(self.json_file_path, "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=2)
            
        # Render STATE.md
        md_content = self.render_markdown()
        with open(self.state_file_path, "w", encoding="utf-8") as f:
            f.write(md_content)

    def log(self, message: str):
        """Appends a timestamped log to the execution log list."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        self.state["logs"].append(log_entry)
        print(f"[State] {message}")
        self.save_state()

    def update(self, **kwargs):
        """Updates specific fields in the state."""
        for key, val in kwargs.items():
            if key in self.state:
                self.state[key] = val
        self.save_state()

    def reset(self, task_id: str, description: str, max_attempts: int = 5):
        """Resets the state for a new task execution."""
        self.state = {
            "task_id": task_id,
            "status": "parent_running",
            "task_description": description,
            "current_attempt": 0,
            "max_attempts": max_attempts,
            "logs": [],
            "diff": "",
            "last_test_output": "",
            "updated_at": ""
        }
        self.log(f"Initializing LoopEngine run for task: {task_id}")
        self.save_state()

    def render_markdown(self) -> str:
        """Translates current state dict into a clean, human-readable markdown format (STATE.md)."""
        status_badges = {
            "idle": "💤 Idle",
            "parent_running": "🧠 Parent Architect Processing",
            "child_running": "🛠️ Child Maker-Checker Iterating",
            "hitl_pending": "⚠️ HITL Approval Required",
            "approved": "✅ Approved & Synced",
            "rejected": "❌ Rejected by Human",
            "failed": "🚨 Execution Failed"
        }
        
        status_text = status_badges.get(self.state["status"], self.state["status"].upper())
        
        md = f"""# LoopEngine Active State Spine

This file is automatically managed by the LoopEngine runtime. It acts as the external persistent memory.

- **Status**: {status_text}
- **Task ID**: `{self.state["task_id"]}`
- **Attempt**: `{self.state["current_attempt"]} / {self.state["max_attempts"]}`
- **Last Updated**: `{self.state["updated_at"]}`

---

## 📋 Task Description
{self.state["task_description"]}

---

## 🛠️ Active Git/Workspace Diff
"""
        if self.state["diff"].strip():
            md += f"```diff\n{self.state['diff']}\n```\n"
        else:
            md += "_No active modifications detected yet._\n"
            
        md += "\n---\n\n## 🧪 Last Execution Test Results\n"
        if self.state["last_test_output"].strip():
            md += f"```text\n{self.state['last_test_output']}\n```\n"
        else:
            md += "_No tests executed in this turn._\n"
            
        md += "\n---\n\n## 🪵 Console Logs\n"
        for log in reversed(self.state["logs"]):
            md += f"- {log}\n"
            
        return md
