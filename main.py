import os
import argparse
import uvicorn
from pathlib import Path

from config import BASE_DIR, WORKSPACE_DIR, STATE_FILE_PATH, MAX_CHECKER_RETRIES, DEFAULT_PROVIDER
from core.state_manager import StateManager
from core.workspace import WorkspaceManager
from agents.parent import ParentAgent
from agents.child import ChildAgent


def run_cli_loop(task_description: str, workspace_dir: Path, provider: str, test_cmd: str = None):
    """Executes the LoopEngine run directly inside the terminal CLI."""
    state_manager = StateManager(STATE_FILE_PATH)
    workspace_manager = WorkspaceManager(BASE_DIR)
    parent_agent = ParentAgent(state_manager)
    child_agent = ChildAgent(state_manager, workspace_manager)

    task_id = f"task_{int(os.getpid())}"
    state_manager.reset(task_id, task_description, max_attempts=MAX_CHECKER_RETRIES)
    
    # 1. Setup isolated workspace
    workspace_path = workspace_manager.setup_workspace(task_id, workspace_dir)
    state_manager.log(f"Workspace isolated at: {workspace_path.name}")
    
    # 2. Run Parent Agent to generate instructions
    global_skill_path = BASE_DIR / "SKILL.md"
    parent_agent.run(task_description, workspace_path, global_skill_path)

    # 3. Child Agent maker-checker loop
    success = child_agent.run_maker_checker_loop(workspace_path, workspace_dir, max_attempts=MAX_CHECKER_RETRIES, test_cmd=test_cmd)
    
    while success:
        # Get latest state to render diff
        state_manager.load_state()
        print("\n" + "="*50)
        print("[ALERT] HUMAN REVIEW GATEWAY: Autonomous code modifications complete.")
        print("="*50)
        print(f"Diff Summary:\n{state_manager.state['diff']}")
        print("="*50)
        
        choice = input("\nAction: [A]pprove and merge, [R]eject and revise, [C]ancel: ").strip().lower()
        
        if choice == "a":
            # Sync workspace changes back to source repo
            workspace_manager.apply_changes(workspace_path, workspace_dir)
            workspace_manager.clean_workspace(task_id, workspace_dir)
            state_manager.log("CLI Human Approved: Changes successfully merged.")
            state_manager.update(status="approved")
            print("[SUCCESS] Code approved and merged successfully!")
            break
            
        elif choice == "r":
            feedback = input("Provide revision details for the agent: ").strip()
            if not feedback:
                print("Feedback cannot be blank.")
                continue
                
            state_manager.log(f"CLI Human Rejected: Revising with feedback: '{feedback}'")
            state_manager.update(status="rejected")
            
            # Append feedback to instructions
            instructions_file = workspace_path / "CHILD_INSTRUCTIONS.md"
            if instructions_file.exists():
                with open(instructions_file, "a", encoding="utf-8") as f:
                    f.write(f"\n\n### 🔴 HUMAN REVIEW FEEDBACK:\n{feedback}\n")
            
            # Re-run Child Loop
            success = child_agent.run_maker_checker_loop(workspace_path, workspace_dir, max_attempts=MAX_CHECKER_RETRIES, test_cmd=test_cmd)
            
        else:
            workspace_manager.clean_workspace(task_id, workspace_dir)
            state_manager.log("CLI Run Cancelled: Workspace discarded.")
            state_manager.update(status="idle")
            print("Workspace discarded. Run cancelled.")
            break
            
    if not success and state_manager.state["status"] == "failed":
        print("\n[ERROR] Loop execution failed: Child agent could not pass tests.")
        workspace_manager.clean_workspace(task_id, workspace_dir)


def main():
    parser = argparse.ArgumentParser(description="LoopEngine: Autonomous Developer Loop Orchestrator")
    
    parser.add_argument("--task", type=str, help="Run a coding task directly in terminal CLI")
    parser.add_argument("--server", action="store_true", help="Launch the FastAPI Web Dashboard")
    parser.add_argument("--workspace", type=str, help="Override target workspace directory")
    parser.add_argument("--provider", type=str, choices=["gemini", "openai", "anthropic", "simulation"], 
                        default=DEFAULT_PROVIDER, help="Select active LLM Provider")
    parser.add_argument("--port", type=int, default=8000, help="Web dashboard server port")
    parser.add_argument("--test-cmd", type=str, help="Override automated test command checker")
    
    args = parser.parse_args()

    # Load custom workspace if supplied
    workspace_dir = WORKSPACE_DIR
    if args.workspace:
        workspace_dir = Path(args.workspace).resolve()
        if not workspace_dir.exists():
            print(f"Error: Workspace path {workspace_dir} does not exist.")
            return
        os.environ["LOOP_FORGE_WORKSPACE"] = str(workspace_dir)

    # Route operation
    if args.task:
        print(f"Starting CLI run against workspace: {workspace_dir}")
        print(f"Active Provider: {args.provider.upper()}")
        run_cli_loop(args.task, workspace_dir, args.provider, args.test_cmd)
    else:
        # Default: Launch server
        print(f"Starting Web Dashboard server...")
        print(f"Targeting Codebase Workspace: {workspace_dir}")
        print(f"Active Provider: {args.provider.upper()}")
        print(f"\n>>> Open: http://localhost:{args.port} in your browser to view dashboard.\n")
        
        # Start server
        uvicorn.run("app:app", host="127.0.0.1", port=args.port, reload=False)


if __name__ == "__main__":
    main()
