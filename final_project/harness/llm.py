"""Model backends. Each one is built once by load(name) and then called with chat(messages).

chat(messages) returns (text, input_tokens, output_tokens).
"""
import json
import os
import random
import re

import config


def load(name):
    spec = config.MODELS[name]
    kind = spec["backend"]
    if kind == "openai":
        return OpenAIModel(spec)
    if kind == "hf":
        return HFModel(spec)
    if kind == "mock":
        return MockModel()
    raise ValueError(f"unknown backend {kind}")


class OpenAIModel:
    """OpenAI API, or a local server with the same API (Ollama). The OpenAI key is read from the
    OPENAI_API_KEY environment variable, never from code; Ollama needs no key."""

    def __init__(self, spec):
        from openai import OpenAI
        if spec.get("base_url"):                  # a local server with the same API, e.g. Ollama
            self.client = OpenAI(base_url=spec["base_url"], api_key="local")
        else:
            if not os.environ.get("OPENAI_API_KEY"):
                raise SystemExit("Set OPENAI_API_KEY first, e.g.  export OPENAI_API_KEY=...  (do not put it in code)")
            self.client = OpenAI()
        self.model_id = spec["model_id"]
        self.use_temperature = True
        self.max_tokens = spec.get("max_tokens", config.MAX_NEW_TOKENS)
        # Ollama's /v1 endpoint supports max_tokens; max_completion_tokens can
        # be silently ignored. Keep the latter for the OpenAI reasoning models.
        self.token_limit_field = "max_tokens" if spec.get("base_url") else "max_completion_tokens"
        self.reasoning_effort = spec.get("reasoning_effort")     # for reasoning models, e.g. "low"

    def chat(self, messages):
        kw = {"model": self.model_id, "messages": messages, self.token_limit_field: self.max_tokens}
        if self.use_temperature:
            kw["temperature"] = config.TEMPERATURE
        if self.reasoning_effort:
            kw["reasoning_effort"] = self.reasoning_effort
        try:
            r = self.client.chat.completions.create(**kw)
        except Exception as e:  # some models do not accept a temperature; fall back to the default once
            if self.use_temperature and "temperature" in str(e).lower():
                print("  note: this model does not accept a temperature; using its default sampling")
                self.use_temperature = False
                return self.chat(messages)
            if self.reasoning_effort and "reasoning" in str(e).lower():
                print("  note: this model does not accept reasoning_effort; leaving it out")
                self.reasoning_effort = None
                return self.chat(messages)
            raise
        if r.choices[0].finish_reason == "length":
            print(f"  note: the answer hit the {self.max_tokens}-token limit and was cut off; "
                  "raise max_tokens for this model in config.py")
        u = r.usage
        return r.choices[0].message.content or "", u.prompt_tokens, u.completion_tokens


def json_complete(text):
    """True once the text holds a complete top-level JSON object."""
    start = text.find("{")
    if start == -1:
        return False
    depth, in_str, esc = 0, False, False
    for ch in text[start:]:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return True
    return False


def fingpt_prompt(messages):
    """FinGPT's flat format, used for FinGPT and for its base model Qwen-7B, so the only difference
    between the two is the LoRA adapter:  Instruction: ...\nInput: ...\nAnswer: ...
    A retry continues the same pattern: the previous answer, then the check problems as a new Input."""
    out = ""
    for m in messages:
        if m["role"] == "system":
            out += f"Instruction: {m['content']}\n"
        elif m["role"] == "user":
            out += f"Input: {m['content']}\nAnswer: "
        else:
            out += f"{m['content']}\n"
    return out


class HFModel:
    """A Hugging Face model on a GPU (Colab or Kaggle T4: 4-bit). Optional LoRA adapter (FinGPT).

    chat_n(messages, n) samples n answers to the same prompt in one batch, which is several times
    faster than n separate calls; run.py uses it for the 5 runs of a case. Generation stops as soon
    as every answer has closed its JSON object, so a base model cannot ramble to the token limit."""

    def __init__(self, spec):
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
        mid = spec["model_id"]
        if torch.cuda.is_available():                       # NVIDIA GPU (Colab, Kaggle): 4-bit
            from transformers import BitsAndBytesConfig
            q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
                                   bnb_4bit_quant_type="nf4") if spec.get("load_4bit") else None
            kw = {"quantization_config": q, "device_map": "auto"}
        elif torch.backends.mps.is_available():             # Mac with an Apple chip: full fp16 on the GPU
            kw = {"device_map": {"": "mps"}}                # 4-bit (bitsandbytes) needs NVIDIA
            self.batch_tokens = config.HF_BATCH_TOKENS_MAC
            print("  Apple GPU (mps): loading in fp16; a 7B model needs about 16 GB of memory")
        else:
            kw = {"device_map": {"": "cpu"}}
            print("  no GPU found: running on the CPU will be very slow")
        self.tok = AutoTokenizer.from_pretrained(mid, trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(mid, trust_remote_code=True,
                                                          torch_dtype=torch.float16, **kw)
        if spec.get("adapter"):
            from peft import PeftModel
            self.model = PeftModel.from_pretrained(self.model, spec["adapter"])
        self.model.eval()
        self.torch = torch
        self.format = spec.get("prompt_format", "chat")
        self.max_context = spec.get("max_context", 32768)
        # Qwen-7B (first generation) has no eos_token; its end-of-text id is eod_id
        self.pad_id = self.tok.eos_token_id if self.tok.eos_token_id is not None else getattr(self.tok, "eod_id", None)
        major, minor = (int(x) for x in transformers.__version__.split(".")[:2])
        self.per_sequence_stop = (major, minor) >= (4, 39)   # newer versions stop each answer separately

    def _prompt(self, messages):
        if self.format == "fingpt":
            return fingpt_prompt(messages)
        kw = {}
        if "qwen3" in self.tok.name_or_path.lower():
            kw["enable_thinking"] = False                   # Qwen3: thinking mode off
        return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, **kw)

    def _stopper(self, n_prompt):
        from transformers import StoppingCriteria, StoppingCriteriaList
        tok, torch, per_seq = self.tok, self.torch, self.per_sequence_stop

        class StopAtJSON(StoppingCriteria):
            def __call__(self, input_ids, scores, **kw):
                done = [json_complete(tok.decode(row[n_prompt:], skip_special_tokens=True)) for row in input_ids]
                if per_seq:
                    return torch.tensor(done, dtype=torch.bool, device=input_ids.device)
                return all(done)

        return StoppingCriteriaList([StopAtJSON()])

    def chat_n(self, messages, n):
        text = self._prompt(messages)
        ids = self.tok(text, return_tensors="pt").to(self.model.device)
        n_prompt = ids["input_ids"].shape[1]
        if n_prompt + config.MAX_NEW_TOKENS > self.max_context:
            msg = f"(input of {n_prompt} tokens is too long for this model's {self.max_context}-token context)"
            return [(msg, n_prompt, 0)] * n
        # keep the batch within the GPU's memory: about HF_BATCH_TOKENS tokens of cache in total
        budget = getattr(self, "batch_tokens", config.HF_BATCH_TOKENS)
        size = max(1, min(n, budget // (n_prompt + config.MAX_NEW_TOKENS)))
        out = []
        while len(out) < n:
            k = min(size, n - len(out))
            with self.torch.no_grad():
                gen = self.model.generate(**ids, max_new_tokens=config.MAX_NEW_TOKENS, do_sample=True,
                                          temperature=config.TEMPERATURE, top_p=0.95,
                                          num_return_sequences=k, pad_token_id=self.pad_id,
                                          stopping_criteria=self._stopper(n_prompt))
            for row in gen:
                new = row[n_prompt:]
                new = new[new != self.pad_id] if self.pad_id is not None else new
                out.append((self.tok.decode(new, skip_special_tokens=True), n_prompt, len(new)))
        return out

    def chat(self, messages):
        return self.chat_n(messages, 1)[0]


class MockModel:
    """No model. Answers by reading the case like a careless investigator, so the whole
    pipeline can be tested offline: sometimes misses a red flag, cites a wrong ID, breaks JSON,
    or closes a case. Used only for testing; never reported as a result."""

    def chat(self, messages):
        user = messages[1]["content"]
        case_id = re.search(r"Case (\S+)", user).group(1)
        ids = re.findall(r"^(T\d{4}) \|", user, flags=re.M)
        retry = len(messages) > 2
        r = random.random()
        if r < 0.08 and not retry:
            return "Sure, here is my analysis: the account looks fine.", len(user) // 4, 20
        flags = []
        for rid in config.RED_FLAGS:
            present = random.random() < (0.9 if rid == "RF2" else 0.2)
            ev = random.sample(ids, min(3, len(ids))) if present else []
            if present and random.random() < 0.05 and not retry:
                ev.append("T9999")
            flags.append({"id": rid, "present": present, "evidence": ev,
                          "explained": (random.random() < 0.5) if present else None})
        decision = "close" if random.random() < 0.4 else "escalate"
        ans = {"case_id": case_id, "decision": decision,
               "risk_level": "low" if decision == "close" else random.choice(["medium", "high"]),
               "typology": "none" if decision == "close" else random.choice(["fan_in", "fan_out", "gather_scatter"]),
               "red_flags": flags}
        return json.dumps(ans), len(user) // 4, 300

    def chat_n(self, messages, n):
        return [self.chat(messages) for _ in range(n)]
