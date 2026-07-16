import os
import json
from datetime import datetime

# Project root = one level above /backend
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEBUG_OUTPUT_DIR = os.path.join(BASE_DIR, "debug_outputs")
DEBUG_SAVE_OUTPUT = True


def _safe_name(name: str) -> str:
    return (
        name.replace("/", "_")
        .replace("\\", "_")
        .replace(".pdf", "")
        .replace(" ", "_")
    )


def dump_extraction_debug(
    filename: str,
    raw_data: dict,
    clean_data: dict,
    text: str = "",
    body_only: str = "",
    meta_hints: str = "",
):
    if not DEBUG_SAVE_OUTPUT:
        return

    base = os.path.join(DEBUG_OUTPUT_DIR, _safe_name(filename))
    os.makedirs(base, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def write_file(name, content):
        path = os.path.join(base, f"{timestamp}_{name}")
        with open(path, "w", encoding="utf-8") as f:
            if isinstance(content, dict):
                json.dump(content, f, indent=2, ensure_ascii=False, default=str)
            else:
                f.write(content or "")

    write_file("raw_pipeline.json", raw_data)
    write_file("extracted.json", clean_data)
    write_file("text.txt", text)
    write_file("body_only.txt", body_only)
    write_file("meta_hints.txt", meta_hints)

    print(f"[DEBUG_DUMP] Saved debug files to: {base}")