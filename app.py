import asyncio
import json
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks, Request, HTTPException
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from config import BASE_DIR, WORKSPACE_DIR, STATE_FILE_PATH, MAX_CHECKER_RETRIES
from core.state_manager import StateManager
from core.workspace import WorkspaceManager
from agents.parent import ParentAgent
from agents.child import ChildAgent

app = FastAPI(title="LoopEngine Web Dashboard")

# Initialize global managers
state_manager = StateManager(STATE_FILE_PATH)
workspace_manager = WorkspaceManager(BASE_DIR)
parent_agent = ParentAgent(state_manager)
child_agent = ChildAgent(state_manager, workspace_manager)

# Setup directories
static_dir = BASE_DIR / "static"
templates_dir = BASE_DIR / "templates"
static_dir.mkdir(exist_ok=True)
templates_dir.mkdir(exist_ok=True)

# Mount static files and templates
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
templates = Jinja2Templates(directory=str(templates_dir))


class TaskRequest(BaseModel):
    task: str


async def run_agent_loop_async(task_description: str):
    """Asynchronous background worker executing the parent-child loop."""
    task_id = f"task_{int(asyncio.get_event_loop().time())}"
    state_manager.reset(task_id, task_description, max_attempts=MAX_CHECKER_RETRIES)
    
    try:
        # 1. Setup isolated workspace
        workspace_path = workspace_manager.setup_workspace(task_id, WORKSPACE_DIR)
        state_manager.log(f"Workspace isolated at: {workspace_path.name}")
        
        # 2. Parent Architect generates instructions
        global_skill_path = BASE_DIR / "SKILL.md"
        parent_agent.run(task_description, workspace_path, global_skill_path)
        
        # 3. Child Agent executes Maker-Checker loop
        child_agent.run_maker_checker_loop(workspace_path, WORKSPACE_DIR, max_attempts=MAX_CHECKER_RETRIES)
        
    except Exception as e:
        state_manager.log(f"Fatal execution crash: {e}")
        state_manager.update(status="failed")


@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    state_manager.load_state()
    return templates.TemplateResponse(request, "index.html", {"state": state_manager.state})


@app.get("/api/state")
async def get_state():
    state_manager.load_state()
    return state_manager.state


@app.post("/api/run")
async def trigger_run(payload: TaskRequest, background_tasks: BackgroundTasks):
    state_manager.load_state()
    if state_manager.state["status"] in ["parent_running", "child_running"]:
        raise HTTPException(status_code=400, detail="Loop execution already in progress.")
        
    # Queue execution
    background_tasks.add_task(run_agent_loop_async, payload.task)
    return {"message": "Agent loop execution started in background."}


@app.post("/api/approve")
async def approve_changes():
    state_manager.load_state()
    if state_manager.state["status"] != "hitl_pending":
        raise HTTPException(status_code=400, detail="No changes pending approval.")
        
    task_id = state_manager.state["task_id"]
    workspace_path = workspace_manager.workspaces_root / task_id
    
    # Apply changes back to source
    workspace_manager.apply_changes(workspace_path, WORKSPACE_DIR)
    
    # Cleanup workspace
    workspace_manager.clean_workspace(task_id, WORKSPACE_DIR)
    
    state_manager.log("Human Approved: Changes successfully merged into codebase.")
    state_manager.update(status="approved")
    return {"status": "approved"}


class RejectionRequest(BaseModel):
    feedback: str


@app.post("/api/reject")
async def reject_changes(payload: RejectionRequest, background_tasks: BackgroundTasks):
    state_manager.load_state()
    if state_manager.state["status"] != "hitl_pending":
        raise HTTPException(status_code=400, detail="No changes pending review.")
        
    task_id = state_manager.state["task_id"]
    state_manager.log(f"Human Rejected: Revising with feedback: '{payload.feedback}'")
    state_manager.update(status="rejected")
    
    # Re-run Child loop in background with the human feedback
    async def rerun_child_with_feedback(feedback_str: str):
        state_manager.update(status="child_running")
        workspace_path = workspace_manager.workspaces_root / task_id
        
        # Append feedback to instructions so child can read it
        instructions_file = workspace_path / "CHILD_INSTRUCTIONS.md"
        if instructions_file.exists():
            with open(instructions_file, "a", encoding="utf-8") as f:
                f.write(f"\n\n### 🔴 HUMAN REVIEW FEEDBACK:\n{feedback_str}\n")
                
        # Re-run loop
        child_agent.run_maker_checker_loop(workspace_path, WORKSPACE_DIR, max_attempts=MAX_CHECKER_RETRIES)
        
    background_tasks.add_task(rerun_child_with_feedback, payload.feedback)
    return {"status": "re-iterating"}


@app.get("/api/stream")
async def get_stream(request: Request):
    """Server-Sent Events (SSE) route to push state changes to UI in real-time."""
    async def event_generator():
        last_updated = ""
        while True:
            if await request.is_disconnected():
                break
                
            state_manager.load_state()
            current_updated = state_manager.state.get("updated_at", "")
            
            # Yield state update on change
            if current_updated != last_updated:
                last_updated = current_updated
                yield f"data: {json.dumps(state_manager.state)}\n\n"
                
            await asyncio.sleep(0.4)
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")
