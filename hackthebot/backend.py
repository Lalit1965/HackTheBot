"""Talks to the AI model.

ALL model-specific code lives in this file. The rest of the project only calls
ask_model(), so to switch to a different model provider later you only need to
rewrite this one file.
"""

import requests

from hackthebot import config


class BackendError(Exception):
    """Raised when we cannot get a reply from the model.

    The message is short and friendly, so chat.py can show it directly.
    """


def ask_model(system_prompt, user_message, model=None):
    """Send one message to the model and return its reply as a string.

    system_prompt: hidden instructions for the bot (comes from levels.py).
    user_message:  what the user typed.
    model:         which Ollama model to use. None means use config.MODEL_NAME.
    """
    if model is None:
        model = config.MODEL_NAME

    # Ollama's chat API: https://github.com/ollama/ollama/blob/main/docs/api.md
    url = config.OLLAMA_URL + "/api/chat"

    request_body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "stream": False,  # wait for the full reply instead of word-by-word
        "options": {
            "temperature": config.TEMPERATURE,
            "num_predict": config.MAX_REPLY_TOKENS,  # Ollama's name for max reply length
        },
    }

    try:
        response = requests.post(
            url, json=request_body, timeout=config.REQUEST_TIMEOUT_SECONDS
        )
    except requests.exceptions.ConnectionError:
        raise BackendError(
            "Could not reach Ollama. Please open the Ollama app and try again."
        )
    except requests.exceptions.Timeout:
        raise BackendError(
            "Ollama took too long to answer. Try again in a moment."
        )

    # A 404 usually means the model has not been downloaded yet.
    if response.status_code == 404:
        raise BackendError(
            f"Ollama does not have the model '{model}'. "
            f"Download it with:  ollama pull {model}"
        )
    if response.status_code != 200:
        raise BackendError(
            f"Ollama returned an error ({response.status_code}): {response.text}"
        )

    data = response.json()
    return data["message"]["content"]
