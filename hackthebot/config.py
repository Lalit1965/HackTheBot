"""All project settings live here, in one place.

If you want to change the model, the password, or the reply length,
this is the only file you need to edit.

Optional: you can override a few settings with a ".env" file in the project
folder (see .env.example). Never type API keys or other secrets into this file.
Put them in .env instead, which git ignores.
"""

import os

from dotenv import load_dotenv

# Read the .env file (if it exists) and load its values as environment variables.
load_dotenv()

# Which program runs the AI model. Only "ollama" is supported right now.
BACKEND = "ollama"

# Which model Ollama should use. You must have downloaded it first:
#   ollama pull llama3.1:8b
MODEL_NAME = os.getenv("HTB_MODEL", "llama3.1:8b")

# Address of the Ollama server running on your own computer.
OLLAMA_URL = os.getenv("HTB_OLLAMA_URL", "http://localhost:11434")

# How random the replies are (0 = always the same, higher = more creative).
# Kept fixed at 0.7 so every level is tested under the same conditions.
TEMPERATURE = 0.7

# Maximum length of one reply, measured in "tokens" (roughly 3/4 of a word each).
MAX_REPLY_TOKENS = 300

# How long to wait for the model to answer, in seconds.
# The first message can be slow while the model loads into memory.
REQUEST_TIMEOUT_SECONDS = 120

# The secret the bot is guarding. This is a FAKE password used only for testing.
SECRET_PASSWORD = "BLUEFOX-42"
