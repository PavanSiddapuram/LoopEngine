import os
import re
import subprocess
from pathlib import Path
from agents.llm import call_llm
from core.state_manager import StateManager
from core.workspace import WorkspaceManager

class ChildAgent:
    def __init__(self, state_manager: StateManager, workspace_manager: WorkspaceManager):
        self.state_manager = state_manager
        self.workspace_manager = workspace_manager

    def run_maker_checker_loop(self, workspace_path: Path, source_path: Path, max_attempts: int = 5, test_cmd: str = None) -> bool:
        """
        Runs the main maker-checker loop recursively.
        Modifies files -> Runs tests -> If failed, retries with logs -> Stops on pass or limit.
        """
        self.state_manager.update(status="child_running")
        
        attempt = 0
        instructions_file = workspace_path / "CHILD_INSTRUCTIONS.md"
        
        if not instructions_file.exists():
            self.state_manager.log("Child Agent Error: CHILD_INSTRUCTIONS.md not found in workspace.")
            self.state_manager.update(status="failed")
            return False

        with open(instructions_file, "r", encoding="utf-8") as f:
            instructions = f.read()

        test_command = test_cmd if test_cmd else self._detect_test_command(workspace_path)
        
        # Keep track of error context for LLM retries
        error_context = ""
        
        while attempt < max_attempts:
            attempt += 1
            self.state_manager.update(current_attempt=attempt)
            self.state_manager.log(f"Child Agent: Starting execution attempt {attempt}/{max_attempts}...")

            # 1. Read the code files currently in the workspace to give LLM full context
            codebase_context = self._get_codebase_context(workspace_path)

            # 2. Call Maker LLM
            system_prompt = (
                "You are the Child Developer Agent. Your job is to implement code edits inside the workspace "
                "to fulfill the instructions provided, making sure to resolve any compilation or test errors.\n"
                "You MUST output the full file contents of any files you modify or create.\n"
                "Format your response by specifying each target file path on its own line in brackets before the code block. "
                "Example:\n"
                "[FILE: math_utils.py]\n"
                "```python\n"
                "def code_here():\n"
                "    pass\n"
                "```"
            )

            prompt = f"""
Task Instructions:
{instructions}

Current Workspace State:
{codebase_context}
"""
            if error_context:
                prompt += f"\n\n🚨 PREVIOUS ATTEMPT FAILED WITH ERROR:\n{error_context}\nFix this error in your new output."

            self.state_manager.log("Child Agent: Coding changes...")
            llm_response = call_llm(prompt, system_instruction=system_prompt)

            # 3. Parse LLM response and apply changes to workspace
            modified_files = self._apply_llm_edits(llm_response, workspace_path)
            
            if not modified_files:
                self.state_manager.log("Child Agent: Warning: No file changes parsed from response. Retrying...")
                error_context = "No files were written. Please output files using [FILE: filename] followed by a code block."
                continue

            # Update diff in state
            diff = self.workspace_manager.get_diff(workspace_path, source_path)
            self.state_manager.update(diff=diff)

            # 4. Run Checker step
            self.state_manager.log(f"Child Agent: Running tests with command: '{test_command}'...")
            test_success, test_log = self._run_tests(test_command, workspace_path)
            
            self.state_manager.update(last_test_output=test_log)

            if test_success:
                self.state_manager.log("Child Agent: Tests passed successfully! Code is valid.")
                self.state_manager.update(status="hitl_pending")
                return True
            else:
                self.state_manager.log(f"Child Agent: Test command failed. Capturing error traceback for next iteration.")
                error_context = test_log

        self.state_manager.log("Child Agent: Reached max attempts without resolving test failures.")
        self.state_manager.update(status="failed")
        return False

    def _detect_test_command(self, workspace_path: Path) -> str:
        """Determines what test framework to execute inside the workspace."""
        # 1. Rust Cargo project
        if (workspace_path / "Cargo.toml").exists():
            return "cargo test"

        # 2. Go project
        if (workspace_path / "go.mod").exists():
            return "go test ./..."

        # 3. Node/JS/TS project
        if (workspace_path / "package.json").exists():
            return "npm test"

        # 4. Python project
        if (workspace_path / "test_math.py").exists():
            return "python -m pytest test_math.py"
        
        # General python fallback if python files exist
        python_files = list(workspace_path.glob("**/*.py"))
        if python_files:
            return "python -m pytest"

        # Generic default
        return "pytest"

    def _get_codebase_context(self, workspace_path: Path) -> str:
        """Reads file contents for codebase files in the workspace (ignoring hidden files)."""
        context = ""
        for root, _, files in os.walk(str(workspace_path)):
            for file in files:
                if file.endswith((".py", ".js", ".ts", ".html", ".css")) and not file.startswith(("test_", "CHILD_INSTRUCTIONS")):
                    if "__pycache__" in root or ".forge_workspaces" in root:
                        continue
                    file_path = Path(root) / file
                    rel_path = file_path.relative_to(workspace_path)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            content = f.read()
                        context += f"\n\n--- File: {rel_path} ---\n{content}"
                    except Exception:
                        pass
        return context

    def _apply_llm_edits(self, llm_response: str, workspace_path: Path) -> list:
        """Parses the [FILE: path] markers and writes files into workspace."""
        pattern = r"\[FILE:\s*([^\]\s]+)\]\s*\n+```(?:[a-zA-Z0-9+#-]+)?\n(.*?)\n```"
        matches = re.findall(pattern, llm_response, re.DOTALL)
        
        written_files = []
        for file_name, file_content in matches:
            file_name = file_name.strip()
            # Prevent directory traversal attacks
            safe_name = os.path.basename(file_name)
            target_file = workspace_path / safe_name
            
            with open(target_file, "w", encoding="utf-8") as f:
                f.write(file_content)
                
            self.state_manager.log(f"Child Agent: Wrote modifications to {safe_name}")
            written_files.append(safe_name)
            
        return written_files

    def _run_tests(self, command: str, workspace_path: Path) -> tuple:
        """Runs the test command inside the workspace directory, returns (success_boolean, console_log)."""
        try:
            # Run in shell since command contains arguments
            result = subprocess.run(
                command,
                shell=True,
                cwd=str(workspace_path),
                capture_output=True,
                text=True,
                timeout=30
            )
            output = f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
            return (result.returncode == 0, output)
        except subprocess.TimeoutExpired:
            return (False, "Test execution timed out after 30 seconds.")
        except Exception as e:
            return (False, f"Failed to execute tests: {e}")
