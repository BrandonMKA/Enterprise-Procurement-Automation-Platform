from pathlib import Path
from dotenv import load_dotenv
import sys
import os
import uvicorn


def load_env():
    possible_paths = []

    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        possible_paths.append(exe_dir / ".env")

        if hasattr(sys, "_MEIPASS"):
            possible_paths.append(Path(sys._MEIPASS) / ".env")
    else:
        possible_paths.append(Path(__file__).resolve().parent / ".env")

    for env_path in possible_paths:
        if env_path.exists():
            print(f"[ENV] Loading .env from {env_path}")
            load_dotenv(env_path, override=True)
            return

    print("[ENV] No .env file found. Checked:")
    for p in possible_paths:
        print(f"  - {p}")


load_env()

print("DATABASE_URL loaded:", bool(os.getenv("DATABASE_URL")))
print("SUPABASE_URL loaded:", bool(os.getenv("SUPABASE_URL")))

if __name__ == "__main__":
    uvicorn.run(
        "api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        workers=1,
    )