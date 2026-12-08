"""The same personal assistant, on the SDK's Tool Runner instead of a hand-built loop.

Of the five harness jobs, the Tool Runner does four for us: it keeps the conversation,
calls the model, runs the tools, and decides when to stop (when the model is done or
after max_iterations). We still do one: we turn the toolbox's errors into ToolError, so
the runner sends them back to the model as error results. We also choose the step limit
and word the answer when it runs out.
"""

import json
import sys

from anthropic import Anthropic, beta_tool
from anthropic.lib.tools import ToolError
from dotenv import load_dotenv

import toolbox
from agent import MAX_STEPS, MODEL, SYSTEM, TEST_QUESTIONS

# Read ANTHROPIC_API_KEY from .env so the Anthropic client can find it.
load_dotenv()
client = Anthropic()


# @beta_tool builds each tool definition from the function: its name, its type hints and
# its docstring. The first line becomes the start of the description, so it is one whole sentence.
@beta_tool
def get_weather(city: str) -> str:
    """Gets the live weather for one city: the weather right now and a forecast for each of the next 7 days (sky, high, low, chance of rain).

    Use it whenever the user asks about the weather somewhere.

    Args:
        city: The city name only, like Atlanta or Hyderabad.
    """
    try:
        return json.dumps(toolbox.get_weather(city))
    except (LookupError, ConnectionError) as e:
        # ToolError sends the message back to the model as an error result.
        raise ToolError(str(e))


@beta_tool
def get_my_trips() -> str:
    """Gets the user's upcoming trips: for each one the city, the day they leave, the day they return and why they're going.

    Also returns today's date. Call this first when the user mentions a trip without a
    city or dates.
    """
    return json.dumps(toolbox.get_my_trips())


@beta_tool
def add_reminder(text: str, date: str) -> str:
    """Saves a reminder for the user on a given day and returns the saved reminder.

    This changes the user's reminders, so only use it when the user asked for a reminder.
    The date must be from today up to 30 days ahead; it fails for a date in the past.

    Args:
        text: What to remind the user about.
        date: The day of the reminder, as YYYY-MM-DD.
    """
    try:
        return json.dumps(toolbox.add_reminder(text, date))
    except ValueError as e:
        raise ToolError(str(e))


def ask(question):
    """Answer a question with the Tool Runner, which runs the agent loop for us."""
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=8000,
        system=SYSTEM,
        tools=[get_weather, get_my_trips, add_reminder],
        messages=[{"role": "user", "content": question}],
        max_iterations=MAX_STEPS,
    )
    # The runner gives us each reply from the model and runs the tools between replies.
    for message in runner:
        for block in message.content:
            if block.type == "tool_use":
                print(f"  -> {block.name}({json.dumps(block.input)})")

    # The last reply holds the answer. No text means the runner hit max_iterations.
    text = "".join(block.text for block in message.content if block.type == "text")
    return text or f"Sorry, I couldn't finish that within {MAX_STEPS} steps."


def main():
    # python runner.py --test asks every test question; otherwise the first word after
    # the file name is the question.
    if sys.argv[1:] == ["--test"]:
        questions = TEST_QUESTIONS
    elif len(sys.argv) == 2:
        questions = [sys.argv[1]]
    else:
        print('Usage: python runner.py "a question"   or   python runner.py --test')
        return

    for question in questions:
        print(f"You: {question}")
        print(f"Assistant: {ask(question)}")
        print()


if __name__ == "__main__":
    main()
