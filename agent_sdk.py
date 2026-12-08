"""The same assistant on an off-the-shelf harness: the Claude Agent SDK.

    pip install claude-agent-sdk      (Python 3.10 or newer)
    python agent_sdk.py "a question"
    python agent_sdk.py --test
"""

import asyncio
import json
import sys

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKError, ResultMessage,
                              ToolUseBlock, create_sdk_mcp_server, query, tool)
from dotenv import load_dotenv

import toolbox
from agent import MAX_STEPS, MODEL, SYSTEM, TEST_QUESTIONS

load_dotenv()  # the Agent SDK reads ANTHROPIC_API_KEY from the environment


def ok(data):
    return {"content": [{"type": "text", "text": json.dumps(data)}]}


def error(e):
    return {"content": [{"type": "text", "text": f"Error: {e}"}], "is_error": True}


@tool("get_weather", "Live weather for one city: right now, and each of the next 7 days. "
      "Never guess the weather. The city is a name only, like Atlanta or Hyderabad.", {"city": str})
async def get_weather(args):
    try:
        return ok(toolbox.get_weather(args["city"]))
    except (LookupError, ConnectionError) as e:
        return error(e)


@tool("get_my_trips", "The user's upcoming trips (city, dates, why) and today's date. "
      "Call this first when the user mentions a trip without a city or dates.", {})
async def get_my_trips(args):
    return ok(toolbox.get_my_trips())


@tool("add_reminder", "Save a reminder for one day (YYYY-MM-DD, from today up to 30 days ahead). "
      "Only when the user asked for one.", {"text": str, "date": str})
async def add_reminder(args):
    try:
        return ok(toolbox.add_reminder(args["text"], args["date"]))
    except ValueError as e:
        return error(e)


toolbox_server = create_sdk_mcp_server(name="toolbox", tools=[get_weather, get_my_trips, add_reminder])

options = ClaudeAgentOptions(
    model=MODEL,
    system_prompt=SYSTEM,                    # your prompt, instead of Claude Code's own
    tools=[],                                # switch off Claude Code's built-in tools (files, commands, web)
    mcp_servers={"toolbox": toolbox_server},  # your three tools
    allowed_tools=["mcp__toolbox__get_weather", "mcp__toolbox__get_my_trips", "mcp__toolbox__add_reminder"],
    max_turns=MAX_STEPS,                     # the step limit
)


async def ask(question):
    answer = ""
    try:
        async for message in query(prompt=question, options=options):
            if isinstance(message, AssistantMessage):          # a reply from the model
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        print(f"  -> {block.name}({json.dumps(block.input)})")
            elif isinstance(message, ResultMessage):           # the harness is done
                answer = message.result
    except ClaudeSDKError:                                      # e.g. it hit max_turns
        return f"Sorry, I couldn't finish that within {MAX_STEPS} steps."
    return answer


def main():
    questions = TEST_QUESTIONS if sys.argv[1:] == ["--test"] else [" ".join(sys.argv[1:])]
    for question in questions:
        print(f"You: {question}")
        print(f"Assistant: {asyncio.run(ask(question))}\n")


if __name__ == "__main__":
    main()
