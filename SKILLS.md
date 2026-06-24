# Project Skill: Autonomous Agent Swarm Delegation

When the user requests a feature implementation, code repair, or refactoring task, DO NOT write all the code changes directly in this session. Instead, delegate the implementation to the local Maker-Checker swarm orchestrator.

This isolates execution in a temporary git worktree/sandbox, runs recursive test correction loops, and protects the primary workspace branch.

## Usage Protocol
1.  Verify if the target codebase has unit tests or verification scripts.
2.  Launch the swarm orchestrator script from the shell:
    ```bash
    node agent-swarm.js --task "Detailed description of the task to perform"
    ```
3.  Optional arguments:
    *   `--provider <gemini|simulation>`: Choose active model provider (default is `simulation`).
    *   `--workspace <path>`: Target workspace directory (default is `./sample_project`).
    *   `--test-cmd <command>`: Custom shell command to check code correctness.
4.  Once the swarm completes, review the git diff in the console and input `a` (approve) to merge it, or `r` (reject) to trigger self-healing revisions.
