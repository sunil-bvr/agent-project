"""A friendly chat helper that remembers lasting facts about you between chats."""

import argparse
import json

from anthropic import Anthropic
from dotenv import load_dotenv

import memory

# Read ANTHROPIC_API_KEY from .env so the Anthropic client can find it.
load_dotenv()
client = Anthropic()
MODEL = "claude-haiku-5-5"
# The most model calls one reply may take.
MAX_STEPS = 5

# Two tools: save a note to long-term memory, and delete one.
TOOLS = [
    {
        "name": "remember",
        "description": (
            "Save one short, lasting fact the user told you about themselves, "
            "like 'Vegetarian' or 'Lives in Pune'; not one-off requests; "
            "never passwords or card numbers. Only what the user said, never a guess."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "note": {"type": "string", "description": "The fact to remember, in a few words."},
            },
            "required": ["note"],
        },
    },
    {
        "name": "forget",
        "description": (
            "Delete one note by its id, when the user asks or when a fact has changed "
            "(then save the new fact with remember)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "note_id": {"type": "integer", "description": "The id of the note, the number in [ ]."},
            },
            "required": ["note_id"],
        },
    },
]


def run_tool(name, tool_input):
    """Run the memory function the model asked for and return its message."""
    if name == "remember":
        return memory.remember(tool_input["note"])
    if name == "forget":
        return memory.forget(tool_input["note_id"])
    raise ValueError(f"Unknown tool: {name}")


def system_prompt():
    """The system prompt, with the notes saved so far."""
    return (
        "You are a friendly helper. Keep answers short.\n\n"
        "Notes about the user from earlier chats:\n"
        + memory.as_text(memory.load_notes())
    )


def reply(messages):
    """Run the agent loop on this chat's messages and return the answer."""
    for _ in range(MAX_STEPS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=8000,
            # Built fresh every call, so a note saved a moment ago is already in it.
            system=system_prompt(),
            tools=TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        # No tool wanted: the model is done.
        if response.stop_reason != "tool_use":
            return "".join(block.text for block in response.content if block.type == "text")

        # Run every tool the model asked for and send the results back.
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  -> {block.name}({json.dumps(block.input)})")
                output = run_tool(block.name, block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
        messages.append({"role": "user", "content": results})

    return f"Sorry, I couldn't finish that within {MAX_STEPS} steps."


def main():
    parser = argparse.ArgumentParser(description="A friendly chat helper with long-term memory.")
    parser.add_argument("--notes", action="store_true", help="print the saved notes and exit")
    parser.add_argument("--forget", type=int, metavar="ID", help="delete the note with this id and exit")
    args = parser.parse_args()

    if args.notes:
        print(memory.as_text(memory.load_notes()))
        return
    if args.forget is not None:
        print(memory.forget(args.forget))
        return

    # This chat's conversation only. Lasting facts live in notes.json instead.
    messages = []
    while True:
        question = input("You: ").strip()
        if question in ("", "quit"):
            break
        messages.append({"role": "user", "content": question})
        print(f"Assistant: {reply(messages)}")


if __name__ == "__main__":
    main()
