import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# Target workspace to perform operations in.
# Default to the sample_project folder inside loop-forge.
DEFAULT_WORKSPACE = BASE_DIR / "sample_project"
WORKSPACE_DIR = Path(os.getenv("LOOP_FORGE_WORKSPACE", str(DEFAULT_WORKSPACE)))

# LLM Configurations
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Choose active provider: 'gemini', 'openai', 'anthropic', or 'simulation'
DEFAULT_PROVIDER = os.getenv("LOOP_FORGE_PROVIDER", "simulation")

# Subagent settings
MAX_CHECKER_RETRIES = int(os.getenv("MAX_CHECKER_RETRIES", "5"))

# State tracking file path
STATE_FILE_PATH = BASE_DIR / "STATE.md"
