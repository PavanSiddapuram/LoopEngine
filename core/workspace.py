import os
import shutil
import subprocess
from pathlib import Path

class WorkspaceManager:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.workspaces_root = base_dir / ".forge_workspaces"
        self.workspaces_root.mkdir(exist_ok=True)

    def is_git_repo(self, path: Path) -> bool:
        """Checks if the path is inside a git repository."""
        try:
            res = subprocess.run(
                ["git", "rev-parse", "--is-inside-work-tree"],
                cwd=str(path),
                capture_output=True,
                text=True,
                check=False
            )
            return res.returncode == 0
        except FileNotFoundError:
            return False

    def setup_workspace(self, task_id: str, source_dir: Path) -> Path:
        """
        Creates an isolated workspace for the agent to run in.
        Attempts git worktree first, falls back to copying files.
        """
        workspace_path = self.workspaces_root / task_id
        
        # Ensure cleanup of any stale workspace folder first
        if workspace_path.exists():
            shutil.rmtree(workspace_path, ignore_errors=True)

        if self.is_git_repo(source_dir):
            try:
                # 1. Create a unique branch name
                branch_name = f"forge-task-{task_id}"
                
                # 2. Add git worktree
                print(f"[Workspace] Creating Git worktree for branch {branch_name}...")
                subprocess.run(
                    ["git", "checkout", "-b", branch_name],
                    cwd=str(source_dir),
                    capture_output=True,
                    check=True
                )
                subprocess.run(
                    ["git", "worktree", "add", str(workspace_path), branch_name],
                    cwd=str(source_dir),
                    capture_output=True,
                    check=True
                )
                # Go back to main branch in source
                subprocess.run(
                    ["git", "checkout", "-"],
                    cwd=str(source_dir),
                    capture_output=True,
                    check=True
                )
                print(f"[Workspace] Git worktree successfully initialized at {workspace_path}")
                return workspace_path
            except Exception as e:
                print(f"[Workspace] Git worktree failed: {e}. Falling back to directory replication...")

        # Fallback: Deep copy the directory
        print(f"[Workspace] Copying {source_dir} -> {workspace_path}...")
        # Ignore git files and existing workspaces folder
        def ignore_patterns(path, names):
            ignored = [".git", ".forge_workspaces", "__pycache__", ".pytest_cache"]
            return [name for name in names if name in ignored]
            
        shutil.copytree(source_dir, workspace_path, ignore=ignore_patterns)
        print(f"[Workspace] Copied sandbox initialized at {workspace_path}")
        return workspace_path

    def get_diff(self, workspace_path: Path, source_path: Path) -> str:
        """Generates a text-based diff comparing workspace modifications to the source."""
        diff_str = ""
        # Let's perform a manual file-by-file comparison to make it 100% reliable across both modes
        for root, _, files in os.walk(str(workspace_path)):
            for file in files:
                if "__pycache__" in root or ".pytest_cache" in root or ".git" in root:
                    continue
                file_workspace = Path(root) / file
                rel_path = file_workspace.relative_to(workspace_path)
                file_source = source_path / rel_path

                if not file_source.exists():
                    diff_str += f"\n--- /dev/null\n+++ {rel_path}\n"
                    diff_str += f"@@ New File @@\n"
                    try:
                        with open(file_workspace, "r", encoding="utf-8") as f:
                            content = f.read()
                        diff_str += "\n".join(f"+ {line}" for line in content.splitlines()) + "\n"
                    except Exception:
                        diff_str += "+ [Binary or non-UTF8 content]\n"
                else:
                    try:
                        with open(file_source, "r", encoding="utf-8") as fs, open(file_workspace, "r", encoding="utf-8") as fw:
                            lines_s = fs.readlines()
                            lines_w = fw.readlines()
                        
                        if lines_s != lines_w:
                            import difflib
                            diff_lines = list(difflib.unified_diff(
                                lines_s, lines_w,
                                fromfile=f"original/{rel_path}",
                                tofile=f"workspace/{rel_path}",
                                lineterm=""
                            ))
                            if diff_lines:
                                diff_str += "\n".join(diff_lines) + "\n"
                    except Exception:
                        pass
        return diff_str

    def apply_changes(self, workspace_path: Path, source_path: Path):
        """Applies changes from the workspace back to the source directory."""
        print(f"[Workspace] Applying changes: {workspace_path} -> {source_path}")
        for root, _, files in os.walk(str(workspace_path)):
            for file in files:
                if "__pycache__" in root or ".pytest_cache" in root or ".git" in root:
                    continue
                file_workspace = Path(root) / file
                rel_path = file_workspace.relative_to(workspace_path)
                file_source = source_path / rel_path

                # Create directories in target if needed
                file_source.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file_workspace, file_source)
        print("[Workspace] Sync complete.")

    def clean_workspace(self, task_id: str, source_path: Path):
        """Cleans up the workspace files."""
        workspace_path = self.workspaces_root / task_id
        if not workspace_path.exists():
            return
            
        print(f"[Workspace] Cleaning up workspace: {workspace_path}")
        if self.is_git_repo(source_path):
            try:
                # Remove worktree
                subprocess.run(
                    ["git", "worktree", "remove", "--force", str(workspace_path)],
                    cwd=str(source_path),
                    capture_output=True,
                    check=False
                )
                branch_name = f"forge-task-{task_id}"
                subprocess.run(
                    ["git", "branch", "-D", branch_name],
                    cwd=str(source_path),
                    capture_output=True,
                    check=False
                )
            except Exception:
                pass
                
        shutil.rmtree(workspace_path, ignore_errors=True)
        print("[Workspace] Cleanup finished.")
