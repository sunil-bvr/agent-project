"""A small personal assistant agent that answers questions by calling tools."""

import argparse
import datetime
import json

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


def ask(question):
    """Answer a question with the agent loop: ask the model, run the tools it wants, repeat."""
    # The conversation so far. It starts with the user's question.
    messages = [{"role": "user", "content": question}]

    for _ in range(MAX_STEPS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=8000,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
        )
        # Keep the whole reply (text and tool calls) so the model sees what it asked for.
        messages.append({"role": "assistant", "content": response.content})

        # No tool wanted: the model is done, so return its text.
        if response.stop_reason != "tool_use":
            return "".join(block.text for block in response.content if block.type == "text")

        # Run every tool the model asked for and collect the results.
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  -> {block.name}({json.dumps(block.input)})")
                # A tool can fail (unknown city, past date, no internet). Instead of
                # crashing, tell the model what went wrong so it can explain it.
                try:
                    output = run_tool(block.name, block.input)
                    is_error = False
                except (LookupError, ValueError, ConnectionError) as e:
                    output = f"Error: {e}"
                    is_error = True
                print(f"  <- {output}")
                # tool_use_id tells the model which call this result answers.
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                    "is_error": is_error,
                })

        # Send all the results back in one user message, then go round again.
        messages.append({"role": "user", "content": results})

    # The loop ran out of steps without a final answer.
    return f"Sorry, I couldn't finish that within {MAX_STEPS} steps. Could you ask it a different way?"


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
    args = parser.parse_args()

    # Pick which agent loop answers: our own ask(), or the Tool Runner.
    answer = ask_with_runner if args.runner else ask

    if args.try_tools:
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
