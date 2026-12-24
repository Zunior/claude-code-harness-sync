# Harness Toolkit

A Claude Code plugin that improves your existing harnesses: the user level (`~/.claude`), the Claude Desktop
config, and the CLAUDE.md, rules, skills, agents, hooks, settings and memory of the projects you pick. It checks
them against the current official Claude Code docs and a shared library of practices, publishes a proposal
report, and changes nothing until you have checked the report and confirmed.

![A sample report with made-up projects: a summary of the proposed changes, what needs your own hands, and a High security finding with its tick box and note](docs/screenshot.png)

A community plugin for Claude Code, not made or endorsed by Anthropic.

Status: in testing, used by one team first.

## What it does

- **Asks first.** It reads only the projects you tick; your user level and the Claude Desktop config are always
  included.
- **Current docs.** It reads the Claude Code changelog since its last run and checks the docs pages behind each
  proposal.
- **Security check.** Secrets written into harness files (65 known formats; a value is never printed), permission
  rules and modes that let Claude act without asking, risky MCP servers and hooks, installed plugins, instructions
  that invite prompt injection, and projects where Claude may read text others write, reach private data and send
  data out, all without asking (Meta's Agents Rule of Two). Findings carry OWASP Top 10 and CWE names.
- **A report you check first.** A plain-language report with a tick box and a note per proposed change. Nothing
  changes until you confirm.
- **A practice library.** Proposals come from a library of practices, each checked against the docs. Good
  practices found in your own harnesses are noted for it.

## Try it

You need Claude Code, git, and Python 3 on your PATH as `python` or `python3` (the scripts use only the standard
library).

- **Install it** from this repository's plugin catalog, in Claude Code:

  ```
  /plugin marketplace add Zunior/claude-code-harness-sync
  /plugin install harness-toolkit@claude-code-harness-sync
  ```

  Updates: `claude plugin marketplace update claude-code-harness-sync`, then
  `claude plugin update harness-toolkit@claude-code-harness-sync`. A new build arrives when `version` in
  `.claude-plugin/plugin.json` changes.

- **Or load it for one session** from a clone, without installing:

  ```
  git clone https://github.com/Zunior/claude-code-harness-sync.git
  claude --plugin-dir ./claude-code-harness-sync
  ```

Then run `/harness-toolkit:scan-and-repair`. It first asks which projects it may scan.

Every run syncs the practice library from this repository's `main` with git, keeping files you changed
yourself; without git access it uses the library the plugin ships with.

## Skills

| Skill                                       | Does                                                                        |
|---------------------------------------------|-----------------------------------------------------------------------------|
| `/harness-toolkit:scan-and-repair`          | asks which projects to scan; review with a security check, a plain-language report, confirmation, apply, record; proposes a shared skill where one does a job better than yours; notes good practices for the library |
| `/harness-toolkit:scan-and-repair-advanced` | the same run with its advanced suggestions too: part 2 of the report proposes techniques for people who use Claude Code a lot (a plain `/harness-toolkit:scan-and-repair` only counts them) and maps, per place, your instructions and the checks behind them; Claude never starts it on its own |
| `/harness-toolkit:library-update`           | **experimental:** asks which of those projects may give their practices to the library and writes them; keeps a card for each useful skill in the marketplaces you tick as your team's, so colleagues with a similar skill hear about it; re-verifies the library against new Claude Code releases; writes only the library. Run `/harness-toolkit:scan-and-repair` first |

## Layout

| Path                      | Contents                                                                   |
|---------------------------|----------------------------------------------------------------------------|
| `.claude-plugin/`         | plugin manifest (`plugin.json`) and a one-plugin catalog (`marketplace.json`) to install it from this repository |
| `skills/`                 | the three skills (one of them only starts scan-and-repair with `--advanced`), with their scripts (`inventory.py`, `changelog.py`, `library.py`, `security.py`, `checks.py`), `library-source.json` (where the shared library is) |
| `hooks/`, `types/`        | the checklist panel the skills ask with, and its state contract            |
| `tests/`                  | the panel's tests (`claude plugin test .`) and, in `tests/python/`, the scripts' tests (`python -m unittest discover -s tests/python`) |
| `library/`                | the shareable practice library: one file per practice, `bundles/`, generated `INDEX.md` |
| `docs/`                   | how the skills work today, the security check's patterns and sources, and ideas and open decisions for later; `screenshot.png`, the picture above (a sample report) |
| `CHANGELOG.md`, `LICENSE` | what changed in each release; the MIT license                             |
| `.claude/`                | for working on this repository, not part of the plugin: `CLAUDE.md` (instructions), `settings.json` (a Stop hook that runs `hooks/repo_check.py`, the check of those instructions, and a prompt before the version changes) |

Personal data never goes into this repository: each user's config, state, decisions, log, reports and library
copy stay in `~/.claude/harness-sync/`.

See [docs/CURRENT_SKILL.md](docs/CURRENT_SKILL.md) for how a run works,
[docs/FUTURE_SUGGESTIONS.md](docs/FUTURE_SUGGESTIONS.md) for what comes next and [CHANGELOG.md](CHANGELOG.md) for what
changed in each release.

## License

MIT, see [LICENSE](LICENSE).
