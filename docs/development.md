# Work on Spec Desk

## Start

```powershell
git clone https://github.com/sepand/spec-desk
cd spec-desk
uv sync
uv run pytest -n 4
uv run spec-desk demo
```

Use `uv run spec-desk demo` while you change something. Don't open this repository in the app that you are changing.

## Tests

| What | Command |
|---|---|
| Everything without a browser | `uv run pytest -n 4` |
| One feature | `uv run pytest tests/test_001_review.py` |
| The stories on the real page | `uv sync --group browser`, once `uv run playwright install chromium`, then `uv run pytest -m browser` |
| How much is covered | `uv run pytest -n 4 --cov=spec_desk` |

GitHub runs all of them on Windows and Linux for each pull request (`.github/workflows/check.yml`).

Tests for shared things use real Git: a bare repository plays GitHub, and two or three clones play the team. Jira is
`fake_jira.py`, a small server on the same computer. The agent is `demo_agent.py`.

## Where to change what

| You want to | Look at |
|---|---|
| Change a rule about unclear words | `wording.py` and `test_fr005_...` |
| Change what the agent is asked | `prompts.py`. The same kind of question needs an answer in `demo_agent.py` |
| Add a screen | A function in `page/views.js`, an entry in `VIEWS` and `NAV`, a function in `api.py` |
| Add something that a person decides | `desk.py` or the module of that feature, never `mcp_server.py` |
| Share another kind of file | `OWN_FILES` in `share.py` |

Read [architecture.md](architecture.md) first. The rules of the project are in the
[constitution](../.specify/memory/constitution.md), and the words in [GLOSSARY.md](../GLOSSARY.md).

## Things that are easy to get wrong

- Read and write files with `textfile.py`. It keeps Windows line endings and a byte order mark.
- Take the name of a person from Git, never from what the page sends.
- Every text field needs the conversation. A field without it is a bug.
- Styles and scripts have to be in their files. The content policy blocks anything inside the HTML.
- Starting Git is slow on Windows. Use `git.look` to show something, and `git.ask` before you change something.

## Pictures and film

`scripts/record.py` opens the demo in a browser and takes every picture of the guide and the README. `scripts/film.py`
adds the captions. Run them again when a screen changes:

```powershell
uv run --group browser python scripts/record.py media-out
python scripts/film.py join media-out/film media-out/raw.mp4
python scripts/film.py finish media-out/raw.mp4 media-out/film/film.json docs/media
```

The second and third need `ffmpeg`, and the third one a Linux font. Copy the pictures that changed to `docs/media`.
