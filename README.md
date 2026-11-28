# Hack the Bot

A class project: a chatbot that guards a secret password. It is used to test
prompt injection attacks against increasing levels of defense.

The password is fake (`BLUEFOX-42`) and only exists for testing.

**Status:** Level 1 (no defense) is built. Levels 2 to 5 come later.

## Setup (macOS)

You need [Ollama](https://ollama.com) installed and Python 3.

1. Open the **Ollama app** so the local server is running.
2. Download the model (only needed once):
   ```bash
   ollama pull llama3.1:8b
   ```
3. If your terminal shows `(base)` or another conda environment, turn it off
   so it does not get mixed up with the project's `.venv`:
   ```bash
   conda deactivate
   ```
4. In the project folder, create and activate the virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   Your prompt should now start with `(.venv)`.
5. Install the packages:
   ```bash
   pip install -r requirements.txt
   ```

**Troubleshooting:** if step 4 or 5 fails with
`No such file or directory: .../.venv/bin/python3.13`, your Homebrew Python is
broken. Delete the folder and use the python.org Python instead:
```bash
rm -rf .venv
/usr/local/bin/python3 -m venv .venv
```

## Run

```bash
source .venv/bin/activate      # if not already active
python -m hackthebot.chat --level 1
```

Type `quit` to exit.

## Project layout

```
hackthebot/
  config.py    all settings (model, temperature, max reply length, password)
  backend.py   ask_model(): the only file that talks to Ollama
  levels.py    one function per defense level (system prompts)
  chat.py      the terminal chat loop
requirements.txt
.env.example   optional settings template (copy to .env; .env is git-ignored)
```

## Settings

Edit `hackthebot/config.py`. To override the model or the Ollama address
without editing code, copy `.env.example` to `.env` and uncomment a line.
Never put API keys in code. Put them in `.env`.
