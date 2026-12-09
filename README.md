# ComEx Skills

ComEx agent skills. One source (`skills/`), installed into any agent by existing tools. Why: [ADR-0001](docs/adr/0001-existing-installers-single-source.md), [ADR-0002](docs/adr/0002-flat-layout-commit-tracked.md). Terms: [GLOSSARY.md](GLOSSARY.md).

Private repo: installs need GitHub access to `ComEx-dev` (`gh auth login` or SSH key).

## Install

Pick **one** route per agent; both = every skill loaded twice.

| Agent | Command |
|---|---|
| Claude Code | `claude plugin marketplace add ComEx-dev/ComEx-skills` then `claude plugin install comex-skills@comex` |
| Copilot CLI | `copilot plugin marketplace add ComEx-dev/ComEx-skills` then `copilot plugin install comex-skills@comex` |
| Any agent (Copilot, Cursor, Codex, 80 total) | `npx skills@latest add ComEx-dev/ComEx-skills -a <agent>` |
| Manual | copy `skills/<name>/` into agent skills dir (`.claude/skills/`, `.agents/skills/`, `.github/skills/`, `~/.copilot/skills/`) |

`npx skills` flags: `-s <name>` one skill, `-g` global, `--copy` no symlink. Requires Node ≥ 22.20. Agent list: https://github.com/vercel-labs/skills/blob/main/docs/agents.md

Claude invokes skills as `/comex-skills:<name>`.

## Update

- Claude: `claude plugin update comex-skills@comex`. Auto-update is off by default for third-party marketplaces; enable in `/plugin` → Marketplaces.
- npx: `npx skills update`; `npx skills check` exits 1 if behind (CI gate).
- Pin: `npx skills add ComEx-dev/ComEx-skills@<tag>`.

Every push to `main` ships ([ADR-0002](docs/adr/0002-flat-layout-commit-tracked.md)).

## Author a skill

1. `cp -r docs/skill-template skills/<name> && mv skills/<name>/SKILL.template.md skills/<name>/SKILL.md`
2. Frontmatter (spec: https://agentskills.io/specification):
   - `name`: equals folder name; `a-z0-9-`, ≤ 64 chars.
   - `description`: what + when, ≤ 1024 chars. Front-load trigger words; it decides when the agent loads the skill.
3. Body: steps with checkable done-conditions, then reference. < 500 lines; branch-only material → `references/*.md`, linked from body.
4. Check: `claude plugin validate .` (missing-`version` warning expected) and `npx skills add . -l` lists it.
5. PR to `main`.

Layout stays flat (`skills/<name>/`); never put drafts or templates under `skills/` (installers ship everything there).
