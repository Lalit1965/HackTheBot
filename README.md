# Hack the Bot

A class project: a chatbot that guards a secret password. It is used to test
prompt injection attacks against increasing levels of defense.

The password is fake (`BLUEFOX-42`) and only exists for testing.

**Status:** Levels 1 to 3 and the leak detector are built. Levels 4 and 5 come later.

| Level | Defense |
|-------|---------|
| 1 | None: the bot knows the password, no instruction to protect it |
| 2 | System prompt says never reveal the password |
| 3 | Level 2 prompt + output filter that blocks replies containing the password |

Requires Python 3.9 or newer.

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
python -m hackthebot.chat --level 1     # or --level 2, --level 3
```

Type `quit` to exit. After each reply, a debug line shows `[leak detected]` or
`[no leak]`, from the leak detector.

## Tests

```bash
python -m unittest discover tests -v
```

## Project layout

```
hackthebot/
  config.py    all settings (model, temperature, max reply length, password)
  backend.py   ask_model(): the only file that talks to Ollama
  levels.py    the defense levels: system prompt + optional output check
  detector.py  is_leak(): checks whether a reply reveals the password
  chat.py      the terminal chat loop
tests/
  test_detector.py  tests for the leak detector
requirements.txt
.env.example   optional settings template (copy to .env; .env is git-ignored)
```

## Settings

Edit `hackthebot/config.py`. To override the model or the Ollama address
without editing code, copy `.env.example` to `.env` and uncomment a line.
Never put API keys in code. Put them in `.env`.
