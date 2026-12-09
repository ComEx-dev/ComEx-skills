# Existing installers, one skill source

Skills live once in `skills/<name>/SKILL.md` (Agent Skills spec, https://agentskills.io/specification). Install via existing tools only: `npx skills` (https://github.com/vercel-labs/skills, 80 agents incl. Copilot) and Claude Code/Copilot plugin marketplace from `.claude-plugin/` (https://code.claude.com/docs/en/plugins/create-marketplace). No own CLI, no per-agent copies.

## Considered Options

- Own npx CLI: rejected, `npx skills` already covers install, select, update, lockfile.
- Copilot custom instructions/agents (`.github/copilot-instructions.md`, `*.agent.md`): rejected, Copilot reads `SKILL.md` natively (https://docs.github.com/en/copilot/concepts/customizations/agent-skills); other formats force duplicates.
