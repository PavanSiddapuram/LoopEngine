document.addEventListener("DOMContentLoaded", () => {
    const taskForm = document.getElementById("task-form");
    const taskInput = document.getElementById("task-input");
    const submitBtn = document.getElementById("submit-btn");
    const testOutputBox = document.getElementById("test-output-box");
    const consoleLogsList = document.getElementById("console-logs-list");
    
    // Status elements
    const globalStateBadge = document.getElementById("global-state-badge");
    const globalStateText = document.getElementById("global-state-text");
    
    const stepParent = document.getElementById("step-parent");
    const stepChild = document.getElementById("step-child");
    const stepChecker = document.getElementById("step-checker");
    const stepHitl = document.getElementById("step-hitl");
    
    // Diff details
    const diffViewerBox = document.getElementById("diff-viewer-box");
    const diffFileBadge = document.getElementById("diff-file-badge");
    
    // HITL Panel
    const hitlPanel = document.getElementById("hitl-panel");
    const feedbackInput = document.getElementById("feedback-input");
    const approveBtn = document.getElementById("approve-btn");
    const rejectBtn = document.getElementById("reject-btn");
    
    // Toast
    const toast = document.getElementById("toast");

    let eventSource = null;

    // 1. Setup EventSource for real-time SSE stream updates
    function connectStream() {
        if (eventSource) {
            eventSource.close();
        }

        eventSource = new EventSource("/api/stream");
        
        eventSource.onmessage = (event) => {
            const state = JSON.parse(event.data);
            updateUI(state);
        };

        eventSource.onerror = (err) => {
            console.error("SSE stream error, retrying in 3s...", err);
            setTimeout(connectStream, 3000);
        };
    }

    // 2. Main UI Update router
    function updateUI(state) {
        // A. Update global state badge
        globalStateBadge.className = "state-indicator"; // Reset
        let statusText = state.status.replace("_", " ");
        globalStateText.textContent = statusText;

        if (state.status === "parent_running" || state.status === "child_running") {
            globalStateBadge.classList.add("running");
            submitBtn.disabled = true;
            submitBtn.querySelector("span").textContent = "Autonomous Execution Running...";
        } else if (state.status === "hitl_pending") {
            globalStateBadge.classList.add("hitl");
            submitBtn.disabled = true;
        } else if (state.status === "approved") {
            globalStateBadge.classList.add("done");
            submitBtn.disabled = false;
            submitBtn.querySelector("span").textContent = "Execute Autonomous Loop";
        } else if (state.status === "failed") {
            globalStateBadge.classList.add("failed");
            submitBtn.disabled = false;
            submitBtn.querySelector("span").textContent = "Execute Autonomous Loop";
        } else {
            submitBtn.disabled = false;
            submitBtn.querySelector("span").textContent = "Execute Autonomous Loop";
        }

        // B. Update Stepper Classes
        resetStepper();
        if (state.status === "parent_running") {
            stepParent.classList.add("active");
        } else if (state.status === "child_running") {
            stepParent.classList.add("completed");
            stepChild.classList.add("active");
            stepChecker.classList.add("active");
        } else if (state.status === "hitl_pending") {
            stepParent.classList.add("completed");
            stepChild.classList.add("completed");
            stepChecker.classList.add("completed");
            stepHitl.classList.add("active");
        } else if (state.status === "approved") {
            stepParent.classList.add("completed");
            stepChild.classList.add("completed");
            stepChecker.classList.add("completed");
            stepHitl.classList.add("completed");
        } else if (state.status === "failed" || state.status === "rejected") {
            // Leave inactive or mark failed
        }

        // C. Update logs
        consoleLogsList.innerHTML = "";
        if (state.logs && state.logs.length > 0) {
            state.logs.forEach(log => {
                const div = document.createElement("div");
                div.className = "log-row";
                div.textContent = log;
                consoleLogsList.appendChild(div);
            });
            consoleLogsList.scrollTop = consoleLogsList.scrollHeight;
        } else {
            consoleLogsList.innerHTML = `<div class="log-row italic">System idle... Ready.</div>`;
        }

        // D. Update test results
        if (state.last_test_output) {
            testOutputBox.textContent = state.last_test_output;
        } else {
            testOutputBox.textContent = "_No tests executed in this run yet._";
        }

        // E. Update diff
        if (state.diff) {
            diffFileBadge.textContent = "Modified Files";
            diffViewerBox.innerHTML = formatDiff(state.diff);
        } else {
            diffFileBadge.textContent = "No changes";
            diffViewerBox.textContent = "_No modifications generated yet._";
        }

        // F. Show/Hide HITL actions panel
        if (state.status === "hitl_pending") {
            hitlPanel.classList.remove("hidden");
        } else {
            hitlPanel.classList.add("hidden");
        }
    }

    function resetStepper() {
        stepParent.className = "step";
        stepChild.className = "step";
        stepChecker.className = "step";
        stepHitl.className = "step";
    }

    // 3. Helper to format git diff into visual red/green lines safely
    function formatDiff(diffText) {
        const lines = diffText.split("\n");
        return lines.map(line => {
            // Escape HTML
            const escaped = line
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;");
                
            if (line.startsWith("+") && !line.startsWith("+++")) {
                return `<span class="diff-added">${escaped}</span>`;
            } else if (line.startsWith("-") && !line.startsWith("---")) {
                return `<span class="diff-removed">${escaped}</span>`;
            } else if (line.startsWith("@@") || line.startsWith("---") || line.startsWith("+++")) {
                return `<span class="diff-meta">${escaped}</span>`;
            }
            return escaped;
        }).join("\n");
    }

    // 4. Form Submit - trigger task loop
    taskForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const taskText = taskInput.value.strip ? taskInput.value.strip() : taskInput.value.trim();
        if (!taskText) return;

        showToast("Triggering loop execution...");
        
        try {
            const res = await fetch("/api/run", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ task: taskText })
            });

            if (!res.ok) {
                const data = await res.json();
                showToast(`Error: ${data.detail || "Could not launch task."}`);
            } else {
                showToast("Task started! Watching execution progress...");
            }
        } catch (err) {
            showToast("Server communication failed.");
        }
    });

    // 5. HITL Action - Approve
    approveBtn.addEventListener("click", async () => {
        showToast("Approving changes...");
        try {
            const res = await fetch("/api/approve", { method: "POST" });
            if (res.ok) {
                showToast("Changes successfully merged to codebase!");
            } else {
                showToast("Error approving changes.");
            }
        } catch (err) {
            showToast("Failed to communicate approval.");
        }
    });

    // 6. HITL Action - Reject & Revise
    rejectBtn.addEventListener("click", async () => {
        const feedbackText = feedbackInput.value.trim();
        if (!feedbackText) {
            alert("Please supply revision feedback to reject the code change.");
            return;
        }

        showToast("Rejecting modifications...");
        try {
            const res = await fetch("/api/reject", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ feedback: feedbackText })
            });
            if (res.ok) {
                feedbackInput.value = "";
                showToast("Feedback submitted. Re-running loop...");
            } else {
                showToast("Error submitting rejection.");
            }
        } catch (err) {
            showToast("Failed to communicate rejection.");
        }
    });

    // Toast notifications
    function showToast(message) {
        toast.textContent = message;
        toast.classList.remove("hidden");
        setTimeout(() => {
            toast.classList.add("hidden");
        }, 3000);
    }

    // Connect real-time stream on launch
    connectStream();
    
    // Initial data fetch
    fetch("/api/state").then(res => res.json()).then(state => updateUI(state));
});
