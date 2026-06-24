import fs from 'fs';
import path from 'path';
import { execSync } from 'child_process';
import readline from 'readline/promises';
import { stdin as input, stdout as output } from 'process';

// Try loading dotenv
try {
  const dotenv = await import('dotenv');
  dotenv.config();
} catch (e) {
  // dotenv not installed, continue
}

const BASE_DIR = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')));
const DEFAULT_WORKSPACE = path.join(BASE_DIR, 'sample_project');

// Parse CLI Arguments
const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const arg = process.argv[i];
  if (arg.startsWith('--')) {
    const key = arg.slice(2);
    if (i + 1 < process.argv.length && !process.argv[i + 1].startsWith('--')) {
      args[key] = process.argv[i + 1];
      i++;
    } else {
      args[key] = true;
    }
  } else if (!args.task) {
    args.task = arg; // Task can be a plain string
  }
}

// Configs
const WORKSPACE_DIR = args.workspace ? path.resolve(args.workspace) : DEFAULT_WORKSPACE;
const PROVIDER = args.provider || process.env.LOOP_ENGINE_PROVIDER || process.env.LOOP_FORGE_PROVIDER || 'simulation';
const TEST_CMD = args.test_cmd || args['test-cmd'] || null;
const MAX_ATTEMPTS = parseInt(process.env.MAX_CHECKER_RETRIES || '5', 10);
const STATE_FILE = path.join(BASE_DIR, 'STATE.md');
const STATE_JSON = path.join(BASE_DIR, 'STATE.json');

// Initialize State
let state = {
  task_id: '',
  status: 'idle',
  task_description: args.task || '',
  current_attempt: 0,
  max_attempts: MAX_ATTEMPTS,
  logs: [],
  diff: '',
  last_test_output: '',
  updated_at: ''
};

function logState(message) {
  const time = new Date().toLocaleTimeString();
  const entry = `[${time}] ${message}`;
  state.logs.push(entry);
  console.log(`[State] ${message}`);
  saveState();
}

function updateState(fields) {
  state = { ...state, ...fields, updated_at: new Date().toISOString() };
  saveState();
}

function saveState() {
  fs.writeFileSync(STATE_JSON, JSON.stringify(state, null, 2), 'utf-8');
  
  // Render STATE.md
  const statusLabels = {
    idle: '💤 Idle',
    parent_running: '🧠 Parent Architect Processing',
    child_running: '🛠️ Child Maker-Checker Iterating',
    hitl_pending: '⚠️ HITL Approval Required',
    approved: '✅ Approved & Synced',
    rejected: '❌ Rejected by Human',
    failed: '🚨 Execution Failed'
  };
  
  const md = `# LoopEngine Active State Spine (JS Swarm)

This file is automatically managed by the LoopEngine JS orchestrator.

- **Status**: ${statusLabels[state.status] || state.status.toUpperCase()}
- **Task ID**: \`${state.task_id}\`
- **Attempt**: \`${state.current_attempt} / ${state.max_attempts}\`
- **Last Updated**: \`${state.updated_at}\`

---

## 📋 Task Description
${state.task_description}

---

## 🛠️ Active Git/Workspace Diff
${state.diff ? `\`\`\`diff\n${state.diff}\n\`\`\`` : '_No active modifications detected yet._'}

---

## 🧪 Last Execution Test Results
${state.last_test_output ? `\`\`\`text\n${state.last_test_output}\n\`\`\`` : '_No tests executed in this turn._'}

---

## 🪵 Console Logs
${state.logs.slice().reverse().map(l => `- ${l}`).join('\n')}
`;
  fs.writeFileSync(STATE_FILE, md, 'utf-8');
}

// Helper to determine if target path is a git repo
function isGitRepo(dir) {
  try {
    execSync('git rev-parse --is-inside-work-tree', { cwd: dir, stdio: 'ignore' });
    return true;
  } catch (e) {
    return false;
  }
}

// Workspace Copy / Worktree Setup
function setupWorkspace(taskId, sourceDir) {
  const workspacesRoot = path.join(BASE_DIR, '.forge_workspaces');
  if (!fs.existsSync(workspacesRoot)) fs.mkdirSync(workspacesRoot);
  
  const workspacePath = path.join(workspacesRoot, taskId);
  if (fs.existsSync(workspacePath)) {
    fs.rmSync(workspacePath, { recursive: true, force: true });
  }
  
  if (isGitRepo(sourceDir)) {
    try {
      const branchName = `forge-task-${taskId}`;
      logState(`Creating Git worktree branch ${branchName}...`);
      execSync(`git checkout -b ${branchName}`, { cwd: sourceDir, stdio: 'ignore' });
      execSync(`git worktree add "${workspacePath}" ${branchName}`, { cwd: sourceDir, stdio: 'ignore' });
      execSync(`git checkout -`, { cwd: sourceDir, stdio: 'ignore' });
      return workspacePath;
    } catch (e) {
      logState(`Git worktree failed: ${e.message}. Falling back to copy...`);
    }
  }
  
  // Replicate Directory
  logState(`Copying codebase ${sourceDir} -> ${workspacePath}...`);
  fs.mkdirSync(workspacePath);
  copyDir(sourceDir, workspacePath);
  return workspacePath;
}

function copyDir(src, dest) {
  const entries = fs.readdirSync(src, { withFileTypes: true });
  for (let entry of entries) {
    if (['.git', '.forge_workspaces', 'node_modules', '__pycache__', '.pytest_cache'].includes(entry.name)) {
      continue;
    }
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      fs.mkdirSync(destPath, { recursive: true });
      copyDir(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

function applyChanges(workspacePath, sourceDir) {
  logState(`Synchronizing workspace changes back to codebase...`);
  copyDir(workspacePath, sourceDir);
}

function cleanWorkspace(taskId, workspacePath, sourceDir) {
  logState(`Cleaning up workspace files...`);
  if (isGitRepo(sourceDir)) {
    try {
      execSync(`git worktree remove --force "${workspacePath}"`, { cwd: sourceDir, stdio: 'ignore' });
      execSync(`git branch -D forge-task-${taskId}`, { cwd: sourceDir, stdio: 'ignore' });
    } catch (e) {}
  }
  fs.rmSync(workspacePath, { recursive: true, force: true });
}

// Diff calculator
function getDiff(workspacePath, sourceDir) {
  let diff = '';
  // Traverse and compare
  function compare(wDir) {
    const entries = fs.readdirSync(wDir, { withFileTypes: true });
    for (let entry of entries) {
      if (['__pycache__', '.pytest_cache', 'node_modules', '.git'].includes(entry.name)) continue;
      const wPath = path.join(wDir, entry.name);
      const relPath = path.relative(workspacePath, wPath);
      const sPath = path.join(sourceDir, relPath);
      
      if (entry.isDirectory()) {
        compare(wPath);
      } else {
        if (!fs.existsSync(sPath)) {
          diff += `\n--- /dev/null\n+++ ${relPath}\n@@ New File @@\n`;
          const content = fs.readFileSync(wPath, 'utf-8');
          diff += content.split('\n').map(l => `+ ${l}`).join('\n') + '\n';
        } else {
          const wContent = fs.readFileSync(wPath, 'utf-8');
          const sContent = fs.readFileSync(sPath, 'utf-8');
          if (wContent !== sContent) {
            diff += `\n--- original/${relPath}\n+++ workspace/${relPath}\n`;
            // Simple line-by-line diff formatting
            const wLines = wContent.split('\n');
            const sLines = sContent.split('\n');
            sLines.forEach((l, idx) => {
              if (wLines[idx] !== l) {
                diff += `- ${l}\n`;
                if (wLines[idx] !== undefined) diff += `+ ${wLines[idx]}\n`;
              }
            });
            if (wLines.length > sLines.length) {
              for (let i = sLines.length; i < wLines.length; i++) {
                diff += `+ ${wLines[i]}\n`;
              }
            }
          }
        }
      }
    }
  }
  compare(workspacePath);
  return diff;
}

// LLM Caller Interface
async function callLLM(prompt, systemInstruction, provider = PROVIDER) {
  if (provider === 'simulation') {
    return runSimulation(prompt, systemInstruction);
  }
  
  if (provider === 'gemini') {
    const { GoogleGenAI } = await import('@google/generative-ai');
    const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });
    const model = ai.getGenerativeModel({ model: 'gemini-1.5-pro' });
    const response = await model.generateContent({
      contents: [{ role: 'user', parts: [{ text: prompt }] }],
      systemInstruction: systemInstruction
    });
    return response.text;
  }
  
  throw new Error(`LLM provider ${provider} not configured in JS Orchestrator.`);
}

let simSteps = { parent: 0, child: 0 };
function runSimulation(prompt, systemInstruction) {
  const sysLower = (systemInstruction || '').toLowerCase();
  
  if (sysLower.includes('parent') || sysLower.includes('architect')) {
    simSteps.parent++;
    return `# Child Instructions: Fix math_utils.py Fibonacci

Objectives:
1. Fix the fibonacci function in math_utils.py.
2. Return first n Fibonacci numbers.
3. Handle base and negative edge cases.
4. Run tests to verify.
`;
  }
  
  if (sysLower.includes('child') || sysLower.includes('maker')) {
    simSteps.child++;
    if (simSteps.child === 1) {
      return `### First Attempt
Let's write a flawed Fibonacci sequence return to show test checker failure:

[FILE: math_utils.py]
\`\`\`python
def fibonacci(n: int) -> list:
    if n == 1:
        return [0]
    sequence = [1, 1]
    while len(sequence) < n:
        sequence.append(sequence[-1] + sequence[-2])
    return sequence
\`\`\`
`;
    } else {
      return `### Correct Attempt
Fixing the edge cases and sequence initialization:

[FILE: math_utils.py]
\`\`\`python
def fibonacci(n: int) -> list:
    if n <= 0:
        return []
    if n == 1:
        return [0]
    if n == 2:
        return [0, 1]
    sequence = [0, 1]
    while len(sequence) < n:
        sequence.append(sequence[-1] + sequence[-2])
    return sequence
\`\`\`
`;
    }
  }
  return 'Simulation complete.';
}

// Test detector
function detectTestCommand(workspacePath) {
  if (fs.existsSync(path.join(workspacePath, 'Cargo.toml'))) return 'cargo test';
  if (fs.existsSync(path.join(workspacePath, 'go.mod'))) return 'go test ./...';
  if (fs.existsSync(path.join(workspacePath, 'package.json'))) return 'npm test';
  if (fs.existsSync(path.join(workspacePath, 'test_math.py'))) return 'python -m pytest test_math.py';
  return 'python -m pytest';
}

// Parse edits from LLM output
function applyEdits(llmResponse, workspacePath) {
  const regex = /\[FILE:\s*([^\]\s]+)\]\s*\n+```(?:[a-zA-Z0-9+#-]+)?\n([\s\S]*?)\n```/g;
  let match;
  let filesModified = [];
  
  while ((match = regex.exec(llmResponse)) !== null) {
    const filename = path.basename(match[1].trim());
    const content = match[2];
    const targetFile = path.join(workspacePath, filename);
    fs.writeFileSync(targetFile, content, 'utf-8');
    logState(`Child Agent: Wrote modifications to ${filename}`);
    filesModified.push(filename);
  }
  return filesModified;
}

// Main Execution
async function runSwarm() {
  const taskDescription = args.task || '';
  if (!taskDescription) {
    console.error('Error: Please provide a task description using node agent-swarm.js "Your task description"');
    process.exit(1);
  }
  
  console.log(`Starting Node.js Swarm against: ${WORKSPACE_DIR}`);
  console.log(`Active LLM Provider: ${PROVIDER.toUpperCase()}`);
  
  const taskId = `task_${Date.now()}`;
  updateState({
    task_id: taskId,
    status: 'parent_running',
    task_description: taskDescription,
    current_attempt: 0,
    max_attempts: MAX_ATTEMPTS,
    logs: []
  });
  
  logState(`Initializing loop run for task: ${taskId}`);
  
  // 1. Setup workspace
  const workspacePath = setupWorkspace(taskId, WORKSPACE_DIR);
  logState(`Workspace isolated at: ${path.basename(workspacePath)}`);
  
  // 2. Parent Architect
  logState(`Parent Architect: Reading guidelines and writing CHILD_INSTRUCTIONS.md...`);
  const parentInstructions = fs.readFileSync(path.join(BASE_DIR, '.agent_skills/maker_instructions.md'), 'utf-8'); // reuse
  const parentPrompt = `Task: ${taskDescription}\nSystem Guidelines:\n${parentInstructions}`;
  
  const childInstructions = await callLLM(parentPrompt, 'You are the Parent Architect. Generate instructions for the child agent.');
  fs.writeFileSync(path.join(workspacePath, 'CHILD_INSTRUCTIONS.md'), childInstructions, 'utf-8');
  logState('Parent Architect: Instructions created in workspace.');
  
  // 3. Child Loop
  updateState({ status: 'child_running' });
  const makerSystemPrompt = fs.readFileSync(path.join(BASE_DIR, '.agent_skills/maker_instructions.md'), 'utf-8');
  const testCmd = TEST_CMD || detectTestCommand(workspacePath);
  
  let attempt = 0;
  let success = false;
  let errorContext = '';
  
  while (attempt < MAX_ATTEMPTS) {
    attempt++;
    updateState({ current_attempt: attempt });
    logState(`Child Agent: Starting execution attempt ${attempt}/${MAX_ATTEMPTS}...`);
    
    // Read current code files for context
    let codebaseContext = '';
    const entries = fs.readdirSync(workspacePath, { withFileTypes: true });
    for (let entry of entries) {
      if (entry.isFile() && entry.name.endsWith('.py') && entry.name !== 'CHILD_INSTRUCTIONS.md') {
        codebaseContext += `\n\n--- File: ${entry.name} ---\n${fs.readFileSync(path.join(workspacePath, entry.name), 'utf-8')}`;
      }
    }
    
    let prompt = `Instructions:\n${childInstructions}\n\nCodebase Context:\n${codebaseContext}`;
    if (errorContext) {
      prompt += `\n\n🚨 PREVIOUS ATTEMPT FAILED WITH ERROR:\n${errorContext}\nFix this error in your next output.`;
    }
    
    logState('Child Agent: Coding changes...');
    const makerResponse = await callLLM(prompt, makerSystemPrompt);
    const modified = applyEdits(makerResponse, workspacePath);
    
    if (modified.length === 0) {
      logState('Child Agent: No modifications written. Retrying...');
      errorContext = 'No files were modified. Output files using [FILE: name] followed by a code block.';
      continue;
    }
    
    // Update Diff
    const diff = getDiff(workspacePath, WORKSPACE_DIR);
    updateState({ diff: diff });
    
    // Run tests
    logState(`Child Agent: Running tests with command: '${testCmd}'...`);
    let testSuccess = false;
    let testLog = '';
    
    try {
      // Execute tests in workspace
      testLog = execSync(testCmd, { cwd: workspacePath, encoding: 'utf-8', stdio: 'pipe' });
      testSuccess = true;
    } catch (e) {
      testLog = `stdout:\n${e.stdout || ''}\n\nstderr:\n${e.stderr || e.message}`;
    }
    
    updateState({ last_test_output: testLog });
    
    if (testSuccess) {
      logState('Child Agent: Tests passed successfully!');
      success = true;
      break;
    } else {
      logState('Child Agent: Test command failed. Capturing log...');
      errorContext = testLog;
    }
  }
  
  if (!success) {
    logState('Child Agent: Failed to pass tests in all attempts.');
    updateState({ status: 'failed' });
    cleanWorkspace(taskId, workspacePath, WORKSPACE_DIR);
    process.exit(1);
  }
  
  // 4. Human Approval (HITL)
  updateState({ status: 'hitl_pending' });
  console.log('\n' + '='.repeat(50));
  console.log('[ALERT] HUMAN REVIEW GATEWAY: Autonomous code modifications complete.');
  console.log('='.repeat(50));
  console.log(`Diff Summary:\n${state.diff}`);
  console.log('='.repeat(50));
  
  const rl = readline.createInterface({ input, output });
  
  while (true) {
    const choice = (await rl.question('\nAction: [A]pprove and merge, [R]eject and revise, [C]ancel: ')).trim().toLowerCase();
    
    if (choice === 'a') {
      applyChanges(workspacePath, WORKSPACE_DIR);
      cleanWorkspace(taskId, workspacePath, WORKSPACE_DIR);
      logState('Human Approved: Sync complete.');
      updateState({ status: 'approved' });
      console.log('[SUCCESS] Code approved and merged successfully!');
      break;
    } else if (choice === 'r') {
      const feedback = await rl.question('Provide revision details for the agent: ');
      logState(`Human Rejected: Revising with feedback: '${feedback}'`);
      
      // Append feedback and run again
      fs.appendFileSync(path.join(workspacePath, 'CHILD_INSTRUCTIONS.md'), `\n\n### 🔴 HUMAN REVIEW FEEDBACK:\n${feedback}\n`, 'utf-8');
      
      // Recursive re-run inside the same workspace
      rl.close();
      return runSwarmReentry(workspacePath, taskId, testCmd);
    } else if (choice === 'c') {
      cleanWorkspace(taskId, workspacePath, WORKSPACE_DIR);
      logState('Run Cancelled: Workspace discarded.');
      updateState({ status: 'idle' });
      console.log('Workspace discarded. Run cancelled.');
      break;
    }
  }
  rl.close();
}

async function runSwarmReentry(workspacePath, taskId, testCmd) {
  updateState({ status: 'child_running' });
  const makerSystemPrompt = fs.readFileSync(path.join(BASE_DIR, '.agent_skills/maker_instructions.md'), 'utf-8');
  const childInstructions = fs.readFileSync(path.join(workspacePath, 'CHILD_INSTRUCTIONS.md'), 'utf-8');
  
  let attempt = 0;
  let success = false;
  let errorContext = '';
  
  while (attempt < MAX_ATTEMPTS) {
    attempt++;
    updateState({ current_attempt: attempt });
    logState(`Child Agent (Revision): Starting execution attempt {attempt}...`);
    
    let codebaseContext = '';
    const entries = fs.readdirSync(workspacePath, { withFileTypes: true });
    for (let entry of entries) {
      if (entry.isFile() && entry.name.endsWith('.py') && entry.name !== 'CHILD_INSTRUCTIONS.md') {
        codebaseContext += `\n\n--- File: ${entry.name} ---\n${fs.readFileSync(path.join(workspacePath, entry.name), 'utf-8')}`;
      }
    }
    
    let prompt = `Instructions:\n${childInstructions}\n\nCodebase Context:\n${codebaseContext}`;
    if (errorContext) prompt += `\n\n🚨 ERROR:\n${errorContext}`;
    
    const makerResponse = await callLLM(prompt, makerSystemPrompt);
    applyEdits(makerResponse, workspacePath);
    
    const diff = getDiff(workspacePath, WORKSPACE_DIR);
    updateState({ diff: diff });
    
    logState(`Child Agent: Running tests with command: '${testCmd}'...`);
    let testSuccess = false;
    let testLog = '';
    
    try {
      testLog = execSync(testCmd, { cwd: workspacePath, encoding: 'utf-8', stdio: 'pipe' });
      testSuccess = true;
    } catch (e) {
      testLog = `stdout:\n${e.stdout || ''}\n\nstderr:\n${e.stderr || e.message}`;
    }
    
    updateState({ last_test_output: testLog });
    
    if (testSuccess) {
      logState('Child Agent: Tests passed successfully!');
      success = true;
      break;
    } else {
      errorContext = testLog;
    }
  }
  
  if (!success) {
    logState('Child Agent: Failed in all attempts.');
    updateState({ status: 'failed' });
    cleanWorkspace(taskId, workspacePath, WORKSPACE_DIR);
    process.exit(1);
  }
  
  // Back to approval
  return runSwarm();
}

runSwarm().catch(err => {
  console.error('Swarm crashed:', err);
  updateState({ status: 'failed' });
});
