import os
from pathlib import Path
from agents.llm import call_llm
from core.state_manager import StateManager

class ParentAgent:
    def __init__(self, state_manager: StateManager):
        self.state_manager = state_manager

    def run(self, task_description: str, workspace_path: Path, global_skill_path: Path) -> Path:
        """
        Runs the Parent Architect Agent to analyze requirements and generate specialized child instructions.
        Writes CHILD_INSTRUCTIONS.md into the workspace.
        """
        self.state_manager.update(status="parent_running")
        self.state_manager.log("Parent Architect: Loading system guidelines and local codebase details...")
        
        # Load global conventions
        global_skills = ""
        if global_skill_path.exists():
            with open(global_skill_path, "r", encoding="utf-8") as f:
                global_skills = f.read()
                
        # Load workspace specific skills if present
        local_skills = ""
        local_skill_path = workspace_path / "SKILL.md"
        if local_skill_path.exists():
            with open(local_skill_path, "r", encoding="utf-8") as f:
                local_skills = f.read()

        system_prompt = (
            "You are the Parent Architect Agent. Your job is to take a coding task, analyze it "
            "under the constraints of project coding standards (SKILL.md), and write an explicit, "
            "step-by-step instruction manual for a junior developer agent (the Child Agent).\n"
            "Keep instructions highly actionable, detail which files to edit, list expected behaviors, "
            "and suggest verification tests."
        )

        user_prompt = f"""
Incoming Task:
{task_description}

System Guidelines (Global SKILL.md):
{global_skills}

Project Specific Conventions (Local SKILL.md):
{local_skills}

Please output a comprehensive, structured Markdown file containing:
1. Target File(s) to edit
2. Detailed implementation steps
3. Coding standards to adhere to (types, naming, etc.)
4. The verification command to run to check progress
"""

        self.state_manager.log("Parent Architect: Generating child blueprint instruction set...")
        child_instructions = call_llm(user_prompt, system_instruction=system_prompt)
        
        # Write instructions to the isolated workspace
        instructions_file = workspace_path / "CHILD_INSTRUCTIONS.md"
        with open(instructions_file, "w", encoding="utf-8") as f:
            f.write(child_instructions)
            
        self.state_manager.log("Parent Architect: Blueprint CHILD_INSTRUCTIONS.md created in workspace.")
        return instructions_file
