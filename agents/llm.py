import os
import time
import json
from config import (
    GEMINI_API_KEY,
    OPENAI_API_KEY,
    ANTHROPIC_API_KEY,
    DEFAULT_PROVIDER
)

# Initialize standard clients dynamically if keys are present
_gemini_client = None
if GEMINI_API_KEY:
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    _gemini_client = genai

_openai_client = None
if OPENAI_API_KEY:
    from openai import OpenAI
    _openai_client = OpenAI(api_key=OPENAI_API_KEY)

_anthropic_client = None
if ANTHROPIC_API_KEY:
    from anthropic import Anthropic
    _anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY)


def call_llm(prompt: str, system_instruction: str = None, provider: str = None) -> str:
    """
    Unified LLM call router supporting Gemini, OpenAI, Anthropic, and Simulation mode.
    """
    if not provider:
        provider = DEFAULT_PROVIDER

    # Determine fallback if keys are missing
    if provider == "gemini" and not GEMINI_API_KEY:
        print("[LLM] WARNING: Gemini API Key missing. Falling back to Simulation Mode.")
        provider = "simulation"
    elif provider == "openai" and not OPENAI_API_KEY:
        print("[LLM] WARNING: OpenAI API Key missing. Falling back to Simulation Mode.")
        provider = "simulation"
    elif provider == "anthropic" and not ANTHROPIC_API_KEY:
        print("[LLM] WARNING: Anthropic API Key missing. Falling back to Simulation Mode.")
        provider = "simulation"

    if provider == "simulation":
        return _call_simulation(prompt, system_instruction)
    elif provider == "gemini":
        return _call_gemini(prompt, system_instruction)
    elif provider == "openai":
        return _call_openai(prompt, system_instruction)
    elif provider == "anthropic":
        return _call_anthropic(prompt, system_instruction)
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


def _call_gemini(prompt: str, system_instruction: str = None) -> str:
    if not _gemini_client:
        raise RuntimeError("Gemini client not initialized")
    
    # Using gemini-1.5-pro or gemini-2.0-flash-exp (or standard gemini-1.5-flash)
    # Let's use gemini-1.5-pro for high reasoning capability
    model_name = "gemini-1.5-pro"
    
    config = {}
    if system_instruction:
        model = _gemini_client.GenerativeModel(
            model_name=model_name,
            system_instruction=system_instruction
        )
    else:
        model = _gemini_client.GenerativeModel(model_name=model_name)
        
    response = model.generate_content(prompt)
    return response.text


def _call_openai(prompt: str, system_instruction: str = None) -> str:
    if not _openai_client:
        raise RuntimeError("OpenAI client not initialized")
    
    messages = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": prompt})
    
    response = _openai_client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        temperature=0.2
    )
    return response.choices[0].message.content


def _call_anthropic(prompt: str, system_instruction: str = None) -> str:
    if not _anthropic_client:
        raise RuntimeError("Anthropic client not initialized")
    
    system_arg = system_instruction if system_instruction else ""
    response = _anthropic_client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=4000,
        system=system_arg,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2
    )
    return response.content[0].text


# Static counter for tracking simulation steps
_sim_steps = {"parent": 0, "child": 0}

def _call_simulation(prompt: str, system_instruction: str = None) -> str:
    """
    A simulated LLM provider to demonstrate the parent-child maker-checker loop
    without requiring API keys. Handles the sample project task.
    """
    time.sleep(1.5)  # Simulate API latency
    
    prompt_lower = prompt.lower()
    system_lower = (system_instruction or "").lower()
    
    # 1. Check if Parent Agent instruction request
    if "parent" in system_lower or "architect" in system_lower:
        _sim_steps["parent"] += 1
        return """# Child Instructions: Fix math_utils.py Fibonacci Function

We need to fix the broken `fibonacci` function inside `math_utils.py` and ensure all tests in `test_math.py` pass.

### Objectives:
1. Review the existing implementation of `fibonacci` in `math_utils.py`.
2. Fix the function logic. It should return a list of the first `n` Fibonacci numbers.
3. Handle edge cases:
   - For `n <= 0`, it should return an empty list `[]`.
   - For `n = 1`, it should return `[0]`.
   - For `n = 2`, it should return `[0, 1]`.
4. Run tests using `pytest` to verify.

### Constraints:
- Keep the modifications local to `math_utils.py`.
- Ensure type hints are preserved.
"""

    # 2. Check if Child Agent (Maker) request
    if "child" in system_lower or "maker" in system_lower:
        _sim_steps["child"] += 1
        
        # Scenario: First attempt (fail mock test to show recursive correction)
        if _sim_steps["child"] == 1:
            return """### Analysis of Task:
The task is to fix the `fibonacci` function in `math_utils.py`. Let's look at the implementation. The current implementation has a bug in base cases.
Let me write a new implementation, but I will make an intentional off-by-one error or ignore `n <= 0` base case to trigger a test failure so we can demonstrate self-correction!

Here is the code replacement:

[FILE: math_utils.py]
```python
def fibonacci(n: int) -> list:
    # Simulating a slightly flawed fix for Attempt 1
    if n == 1:
        return [0]
    # Bug: Forgot n <= 0 check! If n is 0 or negative, it will run into infinite loop or error out
    # Also, let's return a list but make it start from 1 instead of 0 to fail tests
    sequence = [1, 1]
    while len(sequence) < n:
        sequence.append(sequence[-1] + sequence[-2])
    return sequence
```
"""
        
        # Scenario: Second attempt (correct fix after receiving test failure feedback)
        else:
            return """### Analysis of Failure:
Looking at the test output, my first attempt failed because:
1. It returned sequence starting with `[1, 1]` instead of `[0, 1]`.
2. It failed to check for `n <= 0` base cases.
3. The expected output for `n = 1` is `[0]`, but the base cases were not fully robust.

Let's write the fully correct, optimized implementation:

[FILE: math_utils.py]
```python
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
```
"""

    return "Simulation response default. Task processed."
