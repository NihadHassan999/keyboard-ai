"""One-time setup: fetch the upstream makes-sense code (not redistributed here) and the model files."""
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
HF = "https://huggingface.co/makes-sense/keyboard-36kb/resolve/main/"
FILES = ["packed/words.txt"] + [f"model-8bit/{f}" for f in (
    "config.json", "generation_config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json")]

if not (ROOT / "halo").exists():
    subprocess.run(["git", "clone", "--depth", "1", "--branch", "work",
                    "https://github.com/narasim-teja/halo.git", str(ROOT / "halo")], check=True)
for f in FILES:
    dest = ROOT / "data" / (f.split("/", 1)[1] if f.startswith("packed/") else f)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        urllib.request.urlretrieve(HF + f, dest)
print("done: run start.bat")
