# The agent

| File | What it is |
| --- | --- |
| [AGENT.md](AGENT.md) | The rules both agents follow |
| [skill/SKILL.md](skill/SKILL.md) | The skill that points Claude Code or Codex at the shared folder |
| [ANSWERS.example.md](ANSWERS.example.md) | Shape of the saved-answers file, with sample values |
| [LESSONS.md](LESSONS.md) | Problems hit in real use and how to avoid them |
| [tools/boards.py](tools/boards.py) | Screens public Ashby, Greenhouse and Lever boards. Sends nothing |
| [tools/screen.py](tools/screen.py) | Lists required form questions for saved jobs. Sends nothing |

To set it up, make a private folder such as `Documents\Job Agent`, copy `AGENT.md` into it, create `ANSWERS.md` from the example, add empty `NOTES.md` and `LOG.md` files, and put the skill in your agent's skills folder.
