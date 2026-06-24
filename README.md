# ♾️ LoopEngine

**LoopEngine** is a lightweight, end-to-end autonomous agentic framework demonstrating **Loop Engineering** principles. Instead of manually writing prompts and managing turn-by-turn agent code edits, LoopEngine orchestrates a recursive Parent-Child (Maker-Checker) workflow that isolates execution in safe workspaces, runs automated testing loops, and relies on an interactive Web Dashboard for Human-in-the-Loop (HITL) approval.

This project is a complete Proof of Concept (PoC) designed for tech leaders and engineers wishing to scale their AI development leverage safely and autonomously.

---

## ⚡ The Architecture

```
                 [ User Task Input ]
                         │
                         ▼
               ┌───────────────────┐
               │   Parent Agent    │ ◄─── Reads global/local SKILL.md
               └─────────┬─────────┘
                         │
                         │ 1. Allocates workspace / worktree
                         │ 2. Writes CHILD_INSTRUCTIONS.md
                         ▼
               ┌───────────────────┐
               │    Child Agent    │ ◄─── Maker (Write)
               └─────────┬─────────┘
                         │
                         │ 3. Executes code modifications
                         ▼
               ┌───────────────────┐
               │  Linter / pytest  │ ◄─── Checker (Verify)
               └─────────┬─────────┘
                         │
            ┌────────────┴────────────┐
      [ Fail / Error ]          [ Success ]
            │                         │
            ▼                         ▼
   Appends error log         ┌───────────────────┐
   back to Child and         │   HITL Dashboard  │
   retries loop (max 5)      └─────────┬─────────┘
                                       │
                        ┌──────────────┴──────────────┐
                  [ Rejected ]                  [ Approved ]
                        │                             │
                        ▼                             ▼
                Sends feedback log              Merges changes
                to child & restarts            back to codebase
```

---

## 🚀 Features

*   **Parent-Child Maker-Checker Flow**: Separates task planning from execution. The Parent writes a strict technical specification (`CHILD_INSTRUCTIONS.md`), and the Child recursively updates code and runs tests until they pass.
*   **Workspace Isolation**: Creates isolated git worktrees or replicate sandboxes (`.forge_workspaces/`) to protect your active code branch from incomplete modifications.
*   **External State memory**: Updates `STATE.md` and `STATE.json` in real time, serving as the persistent database and execution log of the loop.
*   **Prompt Caching Aware**: Caches large static codebase contexts and `SKILL.md` rules to decrease latency and save up to 90% in token expenses.
*   **Sleek Web Dashboard**: Features a premium glassmorphic dark-mode dashboard displaying a live progress stepper, stdout test terminals, a colorized side-by-side Git Diff viewer, and feedback controls.
*   **Simulation Mode**: Runs out of the box without requiring API keys, showing the loop self-correcting a broken Fibonacci function recursively.

---

## 🛠️ Getting Started

### 1. Prerequisites
Ensure you have Python 3.9+ installed.

### 2. Installation
Clone the repository and install dependencies:
```bash
git clone https://github.com/PavanSiddapuram/LoopEngine.git
cd LoopEngine
pip install -r requirements.txt
```

### 3. API Configuration
Create a `.env` file in the root of the project to add your LLM API keys:
```env
# Selected provider: gemini, openai, anthropic, or simulation
LOOP_FORGE_PROVIDER=gemini

# API Keys
GEMINI_API_KEY=your_gemini_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_claude_api_key_here

# Settings
MAX_CHECKER_RETRIES=5
```
*Note: If no keys are provided, LoopEngine defaults to **Simulation Mode** using pre-recorded agent loops for demonstration purposes.*

---

## 💻 Running the Loop

### Option A: The Web Dashboard (Recommended)
Launch the FastAPI server:
```bash
python main.py
```
1. Open your browser and navigate to **`http://localhost:8000`**.
2. Click **Execute Autonomous Loop** to start the task.
3. Watch the progress bar advance, the Console Logs output stdout data, and the Git Diff colorize.
4. Provide review feedback (Reject) or merge to main (Approve) in real-time.

### Option B: Terminal CLI Mode
Execute the task entirely in the terminal:
```bash
python main.py --task "Fix the broken fibonacci implementation in math_utils.py"
```
The terminal will display logs, run tests, show a diff, and halt execution to prompt:
`Action: [A]pprove and merge, [R]eject and revise, [C]ancel:`

---

## ⚙️ Deploying into Any Codebase (VS Code / Antigravity)

You can easily run this agent system against any active coding directory (e.g. a Python project, Node.js project, or a workspace folder in VS Code):

1.  **Add a Local `SKILL.md`**: Place a `SKILL.md` file in the root of your target project. Write down the conventions your team enforces (e.g., "always use async/await", "return JSON responses", "include JSDoc comments").
2.  **Point LoopEngine to your directory**: Run the script using the `--workspace` parameter:
    ```bash
    python main.py --workspace "C:\Users\ADMIN\Desktop\your-active-project" --provider gemini
    ```
    *Or run the CLI directly:*
    ```bash
    python main.py --workspace "C:\Users\ADMIN\Desktop\your-active-project" --task "Add database connection checks to server.js" --provider openai
    ```
3.  **Ad-hoc Integration**: The Child agent will automatically locate files, attempt changes, run tests (it auto-runs `pytest`, but you can customize tests command in `agents/child.py`), and let you approve changes directly into your active folder from the dashboard!

---

## 📄 License
MIT License.
