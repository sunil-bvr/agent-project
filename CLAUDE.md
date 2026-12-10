# Personal assistant agent: project plan

A learning project, built one step at a time. Reread this at the start of every session.

## Agents Part 3: memory and MCP
- `memory.py`: keeps short notes about the user in `notes.json` (ignored by git).
- `chat.py`: a chat with `remember` and `forget` tools that puts the notes into the system
  prompt of every request. `--notes` lists the notes, `--forget N` deletes note N.
- `memory_server.py`: an MCP server with `recall` and `remember`, on top of `memory.py`.
- `mcp_check.py`: a tiny MCP client that tests `memory_server.py`.
- Claude Code has `memory_server.py` registered as the MCP server `memory`.

## Agents Part 2
Part 1 (below) is done. Part 2 builds the same assistant three ways, as three harnesses:
- `agent.py`: the hand-built harness (`ask()` and its agent loop). It must keep working;
  change it only when asked. It also has `--chat --user NAME`, which remembers each
  user's conversation in `conversations/<user>.json` (ignored by git).
- `runner.py`: the same assistant on the SDK's Tool Runner.
- `agent_sdk.py`: the same assistant on the Claude Agent SDK.

All three share `toolbox.py`, and import `SYSTEM`, `MODEL`, `MAX_STEPS` and
`TEST_QUESTIONS` from `agent.py`. Change those in `agent.py` only.

The harness is everything around the model. Its five jobs: keep the conversation, call
the model, run the tools, turn errors into results, decide when to stop.

## Goal
`agent.py` is an assistant that answers a question by calling tools:
- `get_weather`: live weather
- `get_my_trips`: my upcoming trips
- `add_reminder`: adds a reminder

## Rules
- `toolbox.py` is given and must **never** be edited. `agent.py` imports it and calls
  `toolbox.get_weather`, `toolbox.get_my_trips` and `toolbox.add_reminder`.
- Python 3.10 or newer. Run from this folder using the virtual environment in `.venv`.
- Libraries (in `requirements.txt`): `anthropic`, `python-dotenv`, `requests`,
  `claude-agent-sdk` and `mcp`. Model: `claude-haiku-5-5`.
- The API key is `ANTHROPIC_API_KEY` in `.env`. Never print it, never show it to the user,
  never write it into code.
- Keep the code simple and well commented for a beginner. No classes, no agent frameworks
  (except the Claude Agent SDK in `agent_sdk.py`).
- Only build the step the user asks for. After each change, give the exact command to test it.

## agent.py structure (one file, built step by step)
1. `SYSTEM`: the system prompt.
2. `TOOLS`: tool definitions as plain dicts.
3. `run_tool(name, tool_input)`: dispatches a tool call to the matching `toolbox` function.
4. `ask(question)`: the agent loop on the Messages API.
5. `ask_with_runner(question)`: the same, using the SDK's Tool Runner.
6. `main()`: command line entry point with `argparse`.
