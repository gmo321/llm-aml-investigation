"""Settings shared by every file. Change model ids here, not in the code."""
import os

N_RUNS = 5              # runs per case and version
MAX_RETRIES = 2         # V1 only: an answer that fails the checks is sent back at most twice
TEMPERATURE = 0.7       # same for every model, so the 5 runs can differ
MAX_NEW_TOKENS = 1200
PROMPT_VERSION = "p4"   # December 3: RF1, RF5, RF6 dropped; RF8 (one-off counterparties) added
HARNESS_VERSION = "h2"  # frozen on December 3 (h2: V1 also checks P1, P2, P4)

# Optional local result directory; preserve the team's default location.
RESULTS_DIR = os.environ.get("CMPT983_RESULTS_DIR", "results")

# backend: "openai" = the OpenAI API, or Ollama on this computer through base_url (no key needed).
#          The OpenAI key is read from the OPENAI_API_KEY environment variable, never written here.
MODELS = {
    # Main model: Qwen 2.5 7B Instruct through Ollama (4-bit):  ollama pull qwen2.5:7b
    # Baseline uses this one.
    "qwen2.5-7b":     {"backend": "openai", "model_id": "qwen2.5:7b", "base_url": "http://localhost:11434/v1"},
    # The same model with an explicit 16,384-token context (create qwen2.5-7b-16k first; see the README).
    # Use this for all new runs: Ollama's default context can be 4,096, which cuts long prompts without an error.
    "qwen2.5-7b-16k": {"backend": "openai", "model_id": "qwen2.5-7b-16k", "base_url": "http://localhost:11434/v1", "max_tokens": 4096},
    # The same model with our AML LoRA, loaded into Ollama as qwen2.5-7b-aml (see the README)
    "qwen2.5-7b-aml": {"backend": "openai", "model_id": "qwen2.5-7b-aml", "base_url": "http://localhost:11434/v1", "max_tokens": 4096},
    # Qwen 2.5 14B through Ollama (4-bit):  ollama pull qwen2.5:14b
    "qwen2.5-14b":    {"backend": "openai", "model_id": "qwen2.5:14b", "base_url": "http://localhost:11434/v1"},
    # reasoning model: spends tokens on hidden reasoning before the answer, so it needs a higher limit
    "gpt-6-luna":     {"backend": "openai", "model_id": "gpt-6-luna", "max_tokens": 8000, "reasoning_effort": "low"},
}

TYPOLOGIES = ["fan_in", "fan_out", "gather_scatter", "other", "none"]
RED_FLAGS = ["RF2", "RF3", "RF4", "RF7", "RF8"]   # p4; p3 used RF1-RF7
