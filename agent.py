"""A small personal assistant agent that answers questions by calling tools."""

import argparse
import datetime
import json
import pathlib

from anthropic import Anthropic, beta_tool
from anthropic.lib.tools import ToolError
from dotenv import load_dotenv

import toolbox

# Read ANTHROPIC_API_KEY from .env so the Anthropic client can find it.
load_dotenv()
client = Anthropic()
MODEL = "claude-haiku-5-5"
# The most model calls one question may take, so a confused agent can't loop forever.
MAX_STEPS = 8


# The system prompt. It includes today's date because the model doesn't know what day it is.
SYSTEM = f"""You are a friendly personal assistant. You help with three things only:
the weather, the user's upcoming trips, and reminders. Today is {datetime.date.today()}.

- Always use the tools. Never guess the weather, a trip or a date.
- If the user mentions a trip without saying where or when, call get_my_trips first.
- Only add a reminder when the user asks for one. If the day isn't clear, ask them.
- If a tool returns an error, explain it in plain words and don't retry the same call.
- Never state the weather, a trip or a reminder that a tool didn't actually return.
- If a question has nothing to do with weather, trips or reminders, say politely
  that you can only help with those.
- Keep answers short and friendly."""


# The tools the model can ask for. Each one is a plain dict: a name, a description
# that tells the model when to use it, and a JSON Schema for its inputs.
TOOLS = [
    {
        "name": "get_weather",
        "description": (
            "Gets the live weather for one city: the weather right now and a forecast "
            "for each of the next 7 days (sky, high, low, chance of rain). "
            "Use it whenever the user asks about the weather somewhere."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "The city name only, like Atlanta or Hyderabad.",
                },
            },
            "required": ["city"],
        },
    },
    {
        "name": "get_my_trips",
        "description": (
            "Gets the user's upcoming trips: for each one the city, the day they leave, "
            "the day they return and why they're going. Also returns today's date. "
            "Call this first when the user mentions a trip without a city or dates."
        ),
        # No inputs, so the properties object is empty.
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_reminder",
        "description": (
            "Saves a reminder for the user on a given day and returns the saved reminder. "
            "This changes the user's reminders, so only use it when the user asked for a reminder. "
            "The date must be from today up to 30 days ahead; it fails for a date in the past."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "What to remind the user about.",
                },
                "date": {
                    "type": "string",
                    "description": "The day of the reminder, as YYYY-MM-DD.",
                },
            },
            "required": ["text", "date"],
        },
    },
]


# Questions for --test: each one checks a different behaviour of the agent.
TEST_QUESTIONS = [
    "Is it warmer in Chicago or Hyderabad right now?",
    "Do I need an umbrella on my next trip?",
    "Remind me to pack a warm coat the day before my Chicago trip.",
    "Remind me to renew my passport on 1 January 2020.",
    "Can you book me a flight to Chicago?",
]


def run_tool(name, tool_input):
    """Run the toolbox function the model asked for and return its result as a JSON string."""
    if name == "get_weather":
        result = toolbox.get_weather(tool_input["city"])
    elif name == "get_my_trips":
        result = toolbox.get_my_trips()
    elif name == "add_reminder":
        result = toolbox.add_reminder(tool_input["text"], tool_input["date"])
    else:
        raise ValueError(f"Unknown tool: {name}")
    return json.dumps(result)


# The harness: everything around the model. Its five jobs: keep the conversation,
# call the model, run the tools, turn errors into results, decide when to stop.
def ask(question, messages=None):
    """Answer a question with the agent loop: ask the model, run the tools it wants, repeat.

    Pass messages to continue an earlier conversation; the list is updated in place.
    """
    # Harness job: keep the conversation. Start a new one, or carry on with the old one,
    # and add the user's question to it.
    if messages is None:
        messages = []
    messages.append({"role": "user", "content": question})

    # Harness job: decide when to stop. Never more than MAX_STEPS model calls.
    for _ in range(MAX_STEPS):
        # Harness job: call the model, with the whole conversation so far.
        response = client.messages.create(
            model=MODEL,
            max_tokens=8000,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
        )
        # How much the model had to read this time. It grows as the conversation grows.
        print(f"  [context: {response.usage.input_tokens} tokens]")
        # Harness job: keep the conversation. Keep the whole reply (text and tool calls)
        # so the model sees what it asked for. model_dump turns each block into a plain
        # dict, so the list can be saved as JSON.
        messages.append({
            "role": "assistant",
            "content": [b.model_dump(exclude_none=True) for b in response.content],
        })

        # Harness job: decide when to stop. No tool wanted: the model is done, so return its text.
        if response.stop_reason != "tool_use":
            return "".join(block.text for block in response.content if block.type == "text")

        # Harness job: run the tools. Run every tool the model asked for and collect the results.
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  -> {block.name}({json.dumps(block.input)})")
                # Harness job: turn errors into results. A tool can fail (unknown city,
                # past date, no internet). Instead of crashing, tell the model what went
                # wrong so it can explain it.
                try:
                    output = run_tool(block.name, block.input)
                    is_error = False
                except (LookupError, ValueError, ConnectionError) as e:
                    output = f"Error: {e}"
                    is_error = True
                print(f"  <- {output}")
                # Harness job: run the tools. tool_use_id tells the model which call
                # this result answers.
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                    "is_error": is_error,
                })

        # Harness job: keep the conversation. Send all the results back in one user
        # message, then go round again.
        messages.append({"role": "user", "content": results})

    # Harness job: decide when to stop. The loop ran out of steps without a final answer.
    return f"Sorry, I couldn't finish that within {MAX_STEPS} steps. Could you ask it a different way?"


# Harness job: keep the conversation. Each user's conversation is saved in
# conversations/<user>.json, so it is still there the next time they chat.
HISTORY = pathlib.Path("conversations")


def load_history(user):
    """Return the saved conversation for this user, or [] if there is none."""
    path = HISTORY / f"{user}.json"
    if path.exists():
        return json.loads(path.read_text())
    return []


def save_history(user, messages):
    """Save this user's conversation as indented JSON."""
    HISTORY.mkdir(exist_ok=True)
    (HISTORY / f"{user}.json").write_text(json.dumps(messages, indent=2))


def chat(user):
    """Chat in the terminal, one question at a time, remembering the whole conversation."""
    # Harness job: keep the conversation. Pick up where this user left off.
    messages = load_history(user)
    print(f"Chatting as {user}, {len(messages)} messages so far. Type quit to stop.")
    while True:
        question = input("You: ").strip()
        if question in ("", "quit"):
            break
        answer = ask(question, messages)
        # Harness job: keep the conversation. Save after every answer, so nothing is lost.
        save_history(user, messages)
        print(f"Assistant: {answer}")


# The same three tools for the Tool Runner. @beta_tool builds the tool definition
# from the function: its name, its docstring (description and Args) and its type hints.
@beta_tool
def get_weather(city: str) -> str:
    """Gets the live weather for one city.

    Returns the weather right now and a forecast for each of the next 7 days (sky, high,
    low, chance of rain). Use it whenever the user asks about the weather somewhere.

    Args:
        city: The city name only, like Atlanta or Hyderabad.
    """
    try:
        return json.dumps(toolbox.get_weather(city))
    except (LookupError, ValueError, ConnectionError) as e:
        # ToolError sends the message back to the model as an error result.
        raise ToolError(str(e))


@beta_tool
def get_my_trips() -> str:
    """Gets the user's upcoming trips.

    Returns today's date and, for each trip, the city, the day they leave, the day they
    return and why they're going. Call this first when the user mentions a trip without
    a city or dates. It takes no inputs.
    """
    try:
        return json.dumps(toolbox.get_my_trips())
    except (LookupError, ValueError, ConnectionError) as e:
        raise ToolError(str(e))


@beta_tool
def add_reminder(text: str, date: str) -> str:
    """Saves a reminder for the user on a given day.

    Returns the saved reminder. This changes the user's reminders, so only use it when the
    user asked for a reminder. The date must be from today up to 30 days ahead; it fails
    for a date in the past.

    Args:
        text: What to remind the user about.
        date: The day of the reminder, as YYYY-MM-DD.
    """
    try:
        return json.dumps(toolbox.add_reminder(text, date))
    except (LookupError, ValueError, ConnectionError) as e:
        raise ToolError(str(e))


# The Tool Runner does all five harness jobs for us: it keeps the conversation, calls the
# model, runs the tools, turns errors (our ToolError) into results, and stops when the
# model is done or max_iterations is reached. We only choose the step limit and word the
# answer when it runs out.
def ask_with_runner(question):
    """Answer a question with the SDK's Tool Runner, which runs the agent loop for us."""
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=8000,
        system=SYSTEM,
        tools=[get_weather, get_my_trips, add_reminder],
        messages=[{"role": "user", "content": question}],
        max_iterations=MAX_STEPS,
    )
    # The runner gives us each reply from the model; it runs the tools between replies.
    for message in runner:
        for block in message.content:
            if block.type == "tool_use":
                print(f"  -> {block.name}({json.dumps(block.input)})")
    # If the runner hit max_iterations, the last reply still wants a tool and has no answer.
    if message.stop_reason == "tool_use":
        return f"Sorry, I couldn't finish that within {MAX_STEPS} steps. Could you ask it a different way?"
    # The last reply holds the answer.
    return "".join(block.text for block in message.content if block.type == "text")


def main():
    parser = argparse.ArgumentParser(description="A small personal assistant agent.")
    parser.add_argument("question", nargs="?", help="the question to ask the assistant")
    parser.add_argument("--try-tools", action="store_true", help="call two tools directly, without the model")
    parser.add_argument("--test", action="store_true", help="ask each of the TEST_QUESTIONS in turn")
    parser.add_argument("--runner", action="store_true", help="use the SDK's Tool Runner instead of ask()")
    parser.add_argument("--chat", action="store_true", help="chat in the terminal and remember the conversation")
    parser.add_argument("--user", default="me", help="whose conversation to load and save with --chat (default: me)")
    args = parser.parse_args()

    # Pick which agent loop answers: our own ask(), or the Tool Runner.
    answer = ask_with_runner if args.runner else ask

    if args.chat:
        chat(args.user)
    elif args.try_tools:
        print(run_tool("get_weather", {"city": "Atlanta"}))
        print(run_tool("get_my_trips", {}))
    elif args.test:
        for question in TEST_QUESTIONS:
            print(f"You: {question}")
            print(f"Assistant: {answer(question)}")
            print()
    elif args.question:
        print(f"You: {args.question}")
        print(f"Assistant: {answer(args.question)}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
