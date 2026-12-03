"""Settings shared by every file. Change model ids here, not in the code."""

N_RUNS = 5              # runs per case and version
MAX_RETRIES = 2         # V1 only: an answer that fails the checks is sent back at most twice
TEMPERATURE = 0.7       # same for every model, so the 5 runs can differ
MAX_NEW_TOKENS = 1200
HF_BATCH_TOKENS = 16000   # GPU batch size: total tokens of cache (prompt + answer) per batch on a 16 GB T4
HF_BATCH_TOKENS_MAC = 8000   # the same on a Mac (fp16 weights take ~15 GB); lower it if memory runs out
PROMPT_VERSION = "p2"   # bump when the system message changes

RESULTS_DIR = "results"  # one SQLite file per model: results/<model>.db

# backend: "openai" (API key read from the OPENAI_API_KEY environment variable),
#          "hf" (Hugging Face model on a GPU, e.g. Colab), or "mock" (no model; for testing)
MODELS = {
    # reasoning model: spends tokens on hidden reasoning before the answer, so it needs a higher limit
    "luna":    {"backend": "openai", "model_id": "gpt-6-luna", "max_tokens": 8000, "reasoning_effort": "low"},
    # Qwen 14B runs on the Mac through Ollama (4-bit):  ollama pull qwen2.5:14b
    "qwen14b": {"backend": "openai", "model_id": "qwen2.5:14b", "base_url": "http://localhost:11434/v1"},
    # Qwen-7B and FinGPT: Hugging Face, Apple GPU (fp16) or NVIDIA GPU (4-bit); same prompt format,
    # so the only difference between the two is FinGPT's LoRA adapter
    "qwen7b":  {"backend": "hf", "model_id": "Qwen/Qwen-7B", "load_4bit": True,
                "prompt_format": "fingpt", "max_context": 8192},
    "fingpt":  {"backend": "hf", "model_id": "Qwen/Qwen-7B", "adapter": "FinGPT/fingpt-mt_qwen-7b_lora",
                "load_4bit": True, "prompt_format": "fingpt", "max_context": 8192},
}

TYPOLOGIES = ["fan_in", "fan_out", "gather_scatter", "other", "none"]
RED_FLAGS = ["RF1", "RF2", "RF3", "RF4", "RF5", "RF6", "RF7"]
