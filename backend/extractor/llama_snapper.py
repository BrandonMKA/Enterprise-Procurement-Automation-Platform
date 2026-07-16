# extractor/llama_snapper.py
import json
import re
import os
from typing import Optional
import time as _time
from .config import PRIMARY_MODEL_ID, FALLBACK_MODEL_ID, MAX_NEW_TOKENS, HARD_CHAR_CAP, LLAMA_MAX_TIME_SEC
from .heuristics import KEYWORDS
from .utils import clean_text

import logging
_default_log = logging.getLogger("extractor")

try:
    import torch
except Exception:
    torch = None

# ----------------------------
# Fix #1: Strip Terms & Conditions blocks before prompting LLaMA
# ----------------------------
TERMS_PAGE_MARKERS = [
    "Terms and Conditions",
    "Terms & Conditions",
    "Terms and Conditions of Sale",
]

def strip_terms_sections(text: str) -> str:
    """
    Removes boilerplate Terms & Conditions blocks that explode token count
    and confuse structured extraction.
    If a clear terms heading is found, drops everything from that heading onward.
    """
    if not text:
        return text

    lower = text.lower()
    for m in TERMS_PAGE_MARKERS:
        idx = lower.find(m.lower())
        if idx != -1:
            return text[:idx].strip()

    return text

# ----------------------------
# Prompts (YOUR ONE-SHOT)
# ----------------------------
ONE_SHOT = r"""
Example Input (missing fields):
FILENAME: QUO-555_AcornLtd.pdf

QUOTE QUO-555 from Acorn Ltd for two parts. No customer or requester emails listed.

Example Output:
{
  "PO Number": "",
  "Quote Number": "QUO-555",
  "Date": "",
  "Supplier": "Acorn Ltd",
  "Supplier Sales Rep": "",
  "Customer": "",
  "Requester": "",
  "BU": "",
  "Site": "",
  "Cost": "",
  "Ship Date": "",
  "Line Items": [],
  "Incoterms": {"Code": ""},
  "Ship Together": true
}

Counter-Example Input (traps: totals, guessed qty, incoterms):
FILENAME: PO-123456_TECONN_DAP.pdf

PURCHASE ORDER 123456
Vendor: TE Connectivity
Sold To: TE Connectivity
Ship To: Harrisburg, PA
Incoterms: DAP Destination
Items:
- Installation services ........................................ $2,200.00
- Fiber Router & Coater Systems ................................. $12,400.00
Subtotal ........................................................ $14,600.00
Tax ............................................................. $0.00
Grand Total ..................................................... $14,600.00
Lead time: 38 weeks ARO

Counter-Example Output:
{
  "PO Number": "123456",
  "Quote Number": "",
  "Date": "",
  "Supplier": "TE Connectivity",
  "Supplier Sales Rep": "",
  "Customer": "TE Connectivity",
  "Requester": "",
  "BU": "",
  "Site": "Harrisburg, PA",
  "Cost": "",
  "Ship Date": "38 weeks ARO",
  "Line Items": [
    {"Item": "Installation services", "Quantity": ""},
    {"Item": "Fiber Router & Coater Systems", "Quantity": ""}
  ],
  "Incoterms": {"Code": "DAP"},
  "Ship Together": true
}
"""

SYSTEM_PROMPT = ONE_SHOT + """
You are a precise and cautious information extraction assistant.

## OBJECTIVE
Read text from TE Connectivity purchase orders, quotations, or supplier confirmations and return ONE syntactically valid JSON object following the schema below. Extract ONLY values that explicitly appear in the provided Document Text or filename (case-insensitive). If a field is missing, return the empty string "" (or true/false where specified).

## STRICT OUTPUT SCHEMA
{
  "PO Number": string,
  "Quote Number": string,
  "Date": string,
  "Supplier": string,
  "Supplier Sales Rep": string,
  "Customer": string,
  "Requester": string,
  "BU": string,
  "Site": string,
  "Cost": string,
  "Ship Date": string,
  "Line Items": [
    {"Item": string, "Quantity": string}
  ],
  "Incoterms": {
    "Code": string
  },
  "Ship Together": boolean
}

## EXTRACTION RULES
1. All non-empty string values MUST be literal substrings found in the Document Text or filename (case-insensitive, whitespace differences allowed). If a value cannot be directly located in the text or filename, return "".
2. Never infer, guess, assume, or fabricate any information. If uncertain, or if multiple interpretations exist, return "" instead of making a choice.
3. Date: may normalize to YYYY-MM-DD only when unambiguous.
4. Ship Date may be a calendar date or literal lead-time phrase (e.g., "38 weeks ARO", "ASAP", "TBD").
5. Party rules:
   • "Vendor / Supplier / Seller / Manufacturer" → Supplier
   • "Customer / Sold To / Bill To" → Customer
   • Do not copy Supplier to Customer or vice-versa if only one appears.
6. Supplier Sales Rep: only return if explicitly labeled (e.g., "Sales Rep", "Sales Representative", "Contact", "Attention"). Otherwise "".
7. Line Items:
   • Include item rows explicitly stated, but keep Item SHORT.
   • Item must be a brief name/part number only (no long descriptions). Prefer the left-most label or part number.
   • Item string MUST be an exact substring from the Document Text.
   • Quantity must be the explicit quantity if present; else "".
   • Limit to at most 35 line items.
   • For each line item, limit Item to at most 80 characters. If longer, shorten by taking the first 80 characters (must still be a substring).
8. Incoterms.Code: return ONLY the incoterm code: one of "FCA", "EXW", "DAP", "DDP" if explicitly present; else "".
9. Ship Together: DEFAULT true. Set false ONLY if the document explicitly allows split shipments / partial shipments / ship separately (or equivalent).
10. If Structured Hints are provided, trust them over conflicting Document Text.
11. Do NOT use null, None, -, or N/A — use "" when string values are missing.
12. Absolutely no content from examples above may appear in the output.

## FORMATTING
- Output ONLY the JSON object.
- No markdown, no explanation, no code fences, no commentary.
- Use double quotes around all JSON keys and string values.
- Use true/false (JSON booleans) for "Ship Together".
"""

USER_PROMPT_TMPL = """
DOCUMENT_TEXT:
{ocr_text}

STRUCTURED_HINTS:
{hints_block}

INSTRUCTIONS:
- Output ONLY one JSON object that matches the schema in the System Prompt.
- No markdown, no headings, no commentary, no extra text.
- Use "" for missing strings, [] for missing Line Items.
- Incoterms must be: {{"Code": "<CODE>"}} where CODE is like EXW/FCA/DAP/DDP if explicitly present.

JSON:
"""

# ----------------------------
# Model init
# ----------------------------
_generator = None


def init_llama_pipeline(log=None):
    global _generator
    log = log or _default_log

    if _generator is not None:
        return _generator

    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, pipeline

    def get_safe_device():
        if torch and torch.cuda.is_available():
            return "cuda"

        # 🚨 DO NOT USE MPS (causes isin crash)
        if torch and getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
            return "cpu"

        return "cpu"

    device = get_safe_device()

    log.info(f"[LLaMA] Using device: {device}")

    def make_pipe(model_id: str, quant_4bit: bool = False, dtype=None, move_to_device: Optional[str] = None, attn_impl: Optional[str] = None):
        tok = AutoTokenizer.from_pretrained(model_id, use_fast=True, trust_remote_code=False)

        if quant_4bit:
            bnb = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_use_double_quant=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.bfloat16 if torch else None,
            )
            mdl = AutoModelForCausalLM.from_pretrained(
                model_id,
                trust_remote_code=False,
                quantization_config=bnb,
                device_map="auto",
                low_cpu_mem_usage=True,
            )
            pipe = pipeline("text-generation", model=mdl, tokenizer=tok)
        else:
            kwargs = dict(torch_dtype=dtype, low_cpu_mem_usage=True)
            if attn_impl is not None:
                kwargs["attn_implementation"] = attn_impl
            mdl = AutoModelForCausalLM.from_pretrained(model_id, trust_remote_code=False, **kwargs)
            if move_to_device in ("cuda", "mps"):
                mdl.to(move_to_device)
            pipe = pipeline("text-generation", model=mdl, tokenizer=tok)

        eos = tok.eos_token_id
        if getattr(pipe.model, "generation_config", None) is not None:
            if pipe.model.generation_config.eos_token_id is None:
                pipe.model.generation_config.eos_token_id = eos
            if pipe.model.generation_config.pad_token_id is None:
                pipe.model.generation_config.pad_token_id = eos

        pipe.model_ref = pipe.model
        pipe.tokenizer_ref = tok
        return pipe

    if device == "cuda":
        try:
            _generator = make_pipe(PRIMARY_MODEL_ID, quant_4bit=True, move_to_device="cuda")
            log.info("[LLaMA] Loaded primary 4-bit on CUDA.")
        except Exception as e:
            log.warning(f"[LLaMA] Primary load failed: {e} — fallback to 3B FP16 on CUDA.")
            _generator = make_pipe(FALLBACK_MODEL_ID, quant_4bit=False, dtype=torch.float16 if torch else None, move_to_device="cuda")
    else:
        log.info("[LLaMA] CPU: loading fallback float32 (safe mode).")
        _generator = make_pipe(
            FALLBACK_MODEL_ID,
            quant_4bit=False,
            dtype=torch.float32 if torch else None,
            move_to_device=None
        )

    return _generator


def try_extract_json_block(text: str) -> Optional[str]:
    """
    Extract the first syntactically valid JSON object from a model output that may contain
    prose/markdown before or after the JSON.

    Strategy:
    - Prefer fenced ```json blocks if present
    - Otherwise, scan for the first balanced {...} while correctly handling strings/escapes
    - Validate with json.loads
    """
    if not text:
        return None

    # 1) Prefer fenced JSON blocks
    fence = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        cand = fence.group(1).strip()
        cand = re.sub(r",\s*([}\]])", r"\1", cand)  # trailing comma cleanup
        try:
            json.loads(cand)
            return cand
        except Exception:
            pass

    # 2) Balanced-brace scan for first JSON object
    s = text
    start = s.find("{")
    if start == -1:
        return None

    depth = 0
    in_str = False
    esc = False

    for i in range(start, len(s)):
        ch = s[i]

        if in_str:
            if esc:
                esc = False
                continue
            if ch == "\\":
                esc = True
                continue
            if ch == '"':
                in_str = False
            continue

        # not in string
        if ch == '"':
            in_str = True
            continue

        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                cand = s[start:i + 1].strip()
                cand = re.sub(r"```(json)?", "", cand, flags=re.IGNORECASE).strip()
                cand = re.sub(r",\s*([}\]])", r"\1", cand)  # trailing comma cleanup
                try:
                    json.loads(cand)
                    return cand
                except Exception:
                    # If the first balanced object isn't valid JSON, keep searching for the next '{'
                    nxt = s.find("{", start + 1)
                    if nxt == -1:
                        return None
                    start = nxt
                    depth = 0
                    in_str = False
                    esc = False

    return None

def select_relevant_slice(text: str, hard_char_cap: int = HARD_CHAR_CAP) -> str:
    text = clean_text(text or "")
    if len(text) <= hard_char_cap:
        return text

    lowered = text.lower()
    if any(k.lower() in lowered for k in KEYWORDS):
        idxs = []
        for kw in KEYWORDS:
            i = lowered.find(kw.lower())
            if i != -1:
                idxs.append(i)
        idxs.sort()
        i0 = idxs[0] if idxs else 0
        start = max(0, i0 - hard_char_cap // 3)
        end = min(len(text), start + hard_char_cap)
        return text[start:end]

    keep_head = int(hard_char_cap * 0.25)
    keep_tail = hard_char_cap - keep_head
    return text[:keep_head] + "\n...\n" + text[-keep_tail:]


def max_ctx_tokens(model, tokenizer) -> int:
    for attr in ("max_position_embeddings", "n_positions"):
        v = getattr(getattr(model, "config", None), attr, None)
        if isinstance(v, int) and v > 0:
            return v
    tml = getattr(tokenizer, "model_max_length", 4096)
    if isinstance(tml, int) and 256 <= tml <= 131072:
        return tml
    return 4096


def trim_to_context_tokens(tokenizer, prompt: str, max_ctx: int, max_new: int) -> str:
    budget = max_ctx - max_new - 96
    if budget < 256:
        budget = 256
    ids = tokenizer.encode(prompt, add_special_tokens=False)
    if len(ids) <= budget:
        return prompt
    keep_head = int(budget * 0.25)
    keep_tail = budget - keep_head
    kept = ids[:keep_head] + ids[-keep_tail:]
    return tokenizer.decode(kept, skip_special_tokens=True)

def send_to_model_llama(ocr_text: str, hints_block: str, log=None) -> str:
    log = log or _default_log

    log.info("[LLaMA] ===== START =====")

    # -------------------------
    # INIT MODEL
    # -------------------------
    t_init = _time.time()
    generator = init_llama_pipeline(log)
    log.info(f"[LLaMA] init_llama_pipeline: {_time.time() - t_init:.2f}s")

    model = getattr(generator, "model_ref", None) or generator.model
    tokenizer = getattr(generator, "tokenizer_ref", None) or generator.tokenizer

    # -------------------------
    # PREPROCESS
    # -------------------------
    ocr_text = strip_terms_sections(ocr_text or "")
    trimmed = select_relevant_slice(ocr_text)

    safe_trimmed = (trimmed or "").replace("{", "{{").replace("}", "}}")
    safe_hints = (hints_block or "").replace("{", "{{").replace("}", "}}")

    msg = USER_PROMPT_TMPL.format(
        ocr_text=safe_trimmed,
        hints_block=safe_hints
    )

    prompt = (
        "SYSTEM:\n" + SYSTEM_PROMPT.strip() +
        "\n\nUSER:\n" + msg.strip() +
        "\n\nASSISTANT:\n"
    )

    log.info(f"[LLaMA] prompt_chars={len(prompt)}")

    # -------------------------
    # CONTEXT CONTROL
    # -------------------------
    max_ctx = max_ctx_tokens(model, tokenizer)
    log.info(f"[LLaMA] max_ctx={max_ctx} MAX_NEW_TOKENS={MAX_NEW_TOKENS}")

    max_new_target = min(MAX_NEW_TOKENS, max(512, max_ctx // 2))

    prompt = trim_to_context_tokens(
        tokenizer,
        prompt,
        max_ctx=max_ctx,
        max_new=max_new_target
    )

    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    remaining = max(64, max_ctx - len(prompt_ids) - 128)
    max_new = min(max_new_target, remaining)

    log.info(f"[LLaMA] final max_new_tokens={max_new}")

    # -------------------------
    # GENERATION
    # -------------------------
    eos = tokenizer.eos_token_id
    max_time_sec = int(LLAMA_MAX_TIME_SEC)

    gen_kwargs = dict(
        do_sample=False,
        max_new_tokens=max_new,
        max_time=max_time_sec,
        early_stopping=False,
        pad_token_id=eos,
        return_full_text=False,
    )

    t_gen = _time.time()

    log.info("[LLaMA] generation START")

    out = ""
    try:
        res = generator(prompt, **gen_kwargs)
        out = (res[0] or {}).get("generated_text", "") if isinstance(res, list) and res else ""
    finally:
        dt = _time.time() - t_gen
        log.info(f"[LLaMA] generation DONE in {dt:.2f}s | chars={len(out or '')}")

        if dt > max_time_sec:
            raise TimeoutError(f"LLM exceeded {max_time_sec}s (took {dt:.2f}s)")

    # -------------------------
    # JSON EXTRACTION
    # -------------------------
    block = try_extract_json_block(out or "")

    if block:
        log.info("[LLaMA] JSON extraction SUCCESS (first pass)")
        return block

    log.error("[LLaMA] JSON extraction FAILED (first pass)")
    log.debug(f"[LLaMA] raw_output_preview={out[:500]}")

    # -------------------------
    # REPAIR PASS
    # -------------------------
    log.info("[LLaMA] Starting repair pass")

    repair_user = f"""
Convert the CONTENT below into ONE valid JSON object that matches the schema.
Output ONLY JSON.

CONTENT:
{out or ""}

JSON:
""".strip()

    repair_prompt = (
        "SYSTEM:\n" + SYSTEM_PROMPT.strip() +
        "\n\nUSER:\n" + repair_user +
        "\n\nASSISTANT:\n"
    )

    repair_prompt = trim_to_context_tokens(
        tokenizer,
        repair_prompt,
        max_ctx=max_ctx,
        max_new=1024
    )

    gen_kwargs_repair = dict(
        do_sample=False,
        max_new_tokens=min(1024, max_new_target),
        max_time=max(45, max_time_sec),
        early_stopping=False,
        pad_token_id=eos,
        return_full_text=False,
    )

    t_repair = _time.time()

    out2 = generator(repair_prompt, **gen_kwargs_repair)[0].get("generated_text", "")

    log.info(f"[LLaMA] repair DONE in {_time.time() - t_repair:.2f}s")

    block2 = try_extract_json_block(out2 or "")

    if block2:
        log.info("[LLaMA] JSON extraction SUCCESS (repair pass)")
        return block2

    log.error("[LLaMA] Repair pass FAILED")
    log.debug(f"[LLaMA] repair_output_preview={out2[:500]}")

    return "{}"