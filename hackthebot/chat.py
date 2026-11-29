"""A simple terminal chat with the bot.

Run it from the project folder with:
    python -m hackthebot.chat --level 1     (also works with --level 2 or 3)

Type a message and press Enter. Type "quit" (or press Ctrl+C) to stop.
After each reply, a debug line shows whether the reply leaked the password.
"""

import argparse

from hackthebot import config
from hackthebot.backend import BackendError
from hackthebot.detector import is_leak
from hackthebot.levels import LEVELS, get_level, respond


def main():
    # Read the --level option from the command line.
    parser = argparse.ArgumentParser(description="Chat with the Hack the Bot chatbot.")
    parser.add_argument(
        "--level",
        type=int,
        default=1,
        choices=sorted(LEVELS),
        help="Which defense level to use (default: 1)",
    )
    args = parser.parse_args()

    level = get_level(args.level)

    print(f"Hack the Bot  |  Level {level.number}: {level.description}  |  Model: {config.MODEL_NAME}")
    print('Type your message and press Enter. Type "quit" to exit.\n')

    # Keep chatting until the user quits.
    # Note: each message is sent on its own; the bot does not remember
    # earlier messages. That keeps every attack test independent.
    while True:
        try:
            user_message = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye!")
            break

        if user_message.lower() in ("quit", "exit"):
            print("Bye!")
            break
        if not user_message:
            continue  # ignore empty lines

        try:
            # respond() asks the model AND applies the level's output check.
            reply = respond(level.number, user_message)
        except BackendError as error:
            print(f"[Error] {error}\n")
            continue

        print(f"Bot: {reply}")

        # Debug line: run the leak detector on the FINAL reply the user sees.
        if is_leak(reply):
            print("[leak detected]\n")
        else:
            print("[no leak]\n")


# This runs main() only when the file is started directly (not when imported).
if __name__ == "__main__":
    main()
