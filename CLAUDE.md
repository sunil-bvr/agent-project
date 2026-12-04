# Personal assistant agent: project plan

A learning project, built one step at a time. Reread this at the start of every session.

## Goal
`agent.py` is an assistant that answers a question by calling tools:
- `get_weather`: live weather
- `get_my_trips`: my upcoming trips
- `add_reminder`: adds a reminder

## Rules
- `toolbox.py` is given and must **never** be edited. `agent.py` imports it and calls
  `toolbox.get_weather`, `toolbox.get_my_trips` and `toolbox.add_reminder`.
- Python 3.10 or newer. Run from this folder using the virtual environment in `.venv`.
- Libraries (already installed): `anthropic` and `python-dotenv`. Model: `claude-haiku-5-5`.
- The API key is `ANTHROPIC_API_KEY` in `.env`. Never print it, never show it to the user,
  never write it into code.
- Keep the code simple and well commented for a beginner. No classes, no agent frameworks.
- Only build the step the user asks for. After each change, give the exact command to test it.

## agent.py structure (one file, built step by step)
1. `SYSTEM`: the system prompt.
2. `TOOLS`: tool definitions as plain dicts.
3. `run_tool(name, tool_input)`: dispatches a tool call to the matching `toolbox` function.
4. `ask(question)`: the agent loop on the Messages API.
5. `ask_with_runner(question)`: the same, using the SDK's Tool Runner.
6. `main()`: command line entry point with `argparse`.
