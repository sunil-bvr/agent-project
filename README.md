# Personal assistant agent

A small learning project: `agent.py` is an assistant that answers questions about the
weather, your upcoming trips and your reminders. It sends your question to Claude
(`claude-haiku-5-5`), which decides which tools to call. The program runs those tools and
sends the results back, round after round, until Claude has an answer.

It has two versions of the same agent loop:

- `ask()` is the loop written by hand on the Messages API.
- `ask_with_runner()` uses the Anthropic SDK's Tool Runner, which runs the loop for you.

Both stop after at most 8 model calls (`MAX_STEPS`). When a tool fails, the error message
goes back to Claude so it can explain what went wrong.

## The tools

The tools are functions in `toolbox.py`:

| Tool | What it does |
|---|---|
| `get_weather(city)` | Live weather for a city: now and the next 7 days. The data comes from [Open-Meteo](https://open-meteo.com), a free weather service that needs no key. |
| `get_my_trips()` | Your upcoming trips, from a pretend calendar that moves with today's date. |
| `add_reminder(text, date)` | Saves a reminder for a day from today up to 30 days ahead. Reminders are pretend too and start empty every run. |

## Install

You need Python 3.10 or newer and an Anthropic API key.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then create a file called `.env` in this folder that contains this line, with your own key:

```
ANTHROPIC_API_KEY=your-key-here
```

`.gitignore` keeps `.env` out of git, so your key is never committed.

## Run

Run these from this folder, with the virtual environment active:

```
python agent.py 'Do I need an umbrella on my next trip?'
python agent.py --test               # ask five test questions in turn
python agent.py --runner 'Is it warmer in Chicago or Hyderabad?'
python agent.py --test --runner      # the five test questions, with the Tool Runner
python agent.py --try-tools          # call two tools directly, without Claude
python agent.py --chat               # chat and remember it, in conversations/me.json
python agent.py --chat --user sam    # a separate conversation for another user
python runner.py --test              # the test questions on the Tool Runner
python agent_sdk.py --test           # the test questions on the Claude Agent SDK
```

Use single quotes around a question that has a `!` in it, because bash and zsh treat `!`
inside double quotes as a history command.

## Three harnesses, one assistant

The harness is everything around the model. It has five jobs: keep the conversation,
call the model, run the tools, turn errors into results, and decide when to stop. All
three versions share `toolbox.py` and the same system prompt, model, step limit and test
questions from `agent.py`.

| Harness | File | Lines I wrote | Jobs it did for me |
|---|---|---|---|
| Hand-built loop on the Messages API | `agent.py`: `ask()` and `run_tool()` | 52 | None. I wrote all five. |
| SDK's Tool Runner | `runner.py`: `ask()` and the three `@beta_tool` tools | 47 | Keep the conversation, call the model, run the tools, decide when to stop (`max_iterations`). For errors, I raise `ToolError` and it sends the message back to the model. |
| Claude Agent SDK | `agent_sdk.py`: the tools with `ok()` and `error()`, `options` and `ask()` | 44 | Keep the conversation, call the model, run the tools, decide when to stop (`max_turns`). I still turn errors into results myself, with `error()`. |

Lines counted without blank lines and comments. Docstrings count, because in `runner.py`
they are the tool descriptions. The counts cover the `ask()` in each file only, not
`agent.py`'s `--chat` history code.

What I'd use for a new assistant, and why:
I would use Tool Runner as it is short and handles loop, step limit and tools stay in python functions

One thing that surprised me:
the Agent SDK version was only 8 lines shorter than hand built loop. Framework dint save much code.


## What I saw

