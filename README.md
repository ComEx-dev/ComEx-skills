# ComEx Skills

ComEx agent skills. One source (`skills/`), installed into any agent by existing tools. Why: [ADR-0001](docs/adr/0001-existing-installers-single-source.md), [ADR-0002](docs/adr/0002-flat-layout-commit-tracked.md). Terms: [GLOSSARY.md](GLOSSARY.md).

Public repo: no GitHub login, SSH key, or `ComEx-dev` access is needed to install.

## Install

```bash
npx skills@latest add ComEx-dev/ComEx-skills -a claude-code
```

Claude Code marketplace route (`.claude-plugin/`): `claude plugin marketplace add ComEx-dev/ComEx-skills`, then `claude plugin install comex-skills@comex`.

Manual route: copy `skills/<name>/` into an agent skills directory.

## Skills

- [`plugin-bootstrap`](skills/plugin-bootstrap/SKILL.md) — create a `CW.Plugin.<Name>` repo: choose task types, generate manifest, entry point, test scaffold, README.
- [`plugin-secrets-templates`](skills/plugin-secrets-templates/SKILL.md) — verify and consume ComEx plugin secrets and query templates (`runtime.secrets.resolve`, `runtime.sql` with `template_id`).
- [`validation`](skills/validation/SKILL.md) — mandatory pre-commit gate: run `validate_config.py` against a plugin root.
- [`wm-plugin-config`](skills/wm-plugin-config/SKILL.md) — author `config.json`/`plugin.json` manifest fields and task types.
- [`wm-secret-authoring`](skills/wm-secret-authoring/SKILL.md) — validate, create, or update Worker Management managed secrets (A17/A19).
- [`wm-template-authoring`](skills/wm-template-authoring/SKILL.md) — validate, create, or update Worker Management query templates (A24/A27).

## Layout

Flat `skills/<name>/` directories; installers ship everything under `skills/`.

- `skills/plugin-bootstrap/SKILL.md` + `skills/plugin-bootstrap/bootstrap.py`
- `skills/plugin-secrets-templates/SKILL.md`
- `skills/validation/SKILL.md` + `skills/validation/validate_config.py` + `skills/validation/test_validate_config.py`
- `skills/wm-plugin-config/SKILL.md`
- `skills/wm-secret-authoring/SKILL.md`
- `skills/wm-template-authoring/SKILL.md`
- `.claude-plugin/plugin.json` (plugin `comex-skills`) and `.claude-plugin/marketplace.json` (marketplace `comex`)
- `docs/skill-template/SKILL.template.md` (template, never installed)

## Validation

- `claude plugin validate .` passes (exit 0) with warnings: `.claude-plugin/plugin.json` has no `version` (expected per [ADR-0002](docs/adr/0002-flat-layout-commit-tracked.md)); plugin-directory checks report `LICENSE` missing and no icon.
- `npx skills@latest add . -l` lists all 6 skills.

## Worker Management token

The Worker Management skills authenticate with the scoped Cloudflare Access service token: `CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET` in the file selected by `WM_ACCESS_ENV` (default `~/.config/cw-plugins/wm-access.env`, mode 600), sent as `CF-Access-Client-Id` / `CF-Access-Client-Secret` to `https://conductor.hecvncomex.com` ([plugin-secrets-templates](skills/plugin-secrets-templates/SKILL.md)).

- **Get a token:** admin-provisioned only — the account admin rotates the service token in Cloudflare (with a grace period) and updates the agent's `WM_ACCESS_ENV` file. Agents must only read their assigned file; never create, rotate, revoke, or delete the token, and never use a Cloudflare account API token.
- **Check it:** the repo defines no token-validation command. An absent credential or WM `401`/`403` response means WM management is blocked; use the local secret/template fallback described in `plugin-secrets-templates`.

## Update

`main` is the release; tags are optional for pinning ([ADR-0002](docs/adr/0002-flat-layout-commit-tracked.md)). Every push to `main` ships.

## Author a skill

1. `cp -r docs/skill-template skills/<name> && mv skills/<name>/SKILL.template.md skills/<name>/SKILL.md`
2. Frontmatter: `name` equals folder name; `description` states what it does, then when to use it.
3. Body: steps with checkable done-conditions, then reference; branch-only material goes to `references/*.md` linked from the body.
4. Check with `claude plugin validate .` (missing-`version` warning expected) and `npx skills@latest add . -l`.
5. Keep layout flat (`skills/<name>/`); never put drafts or templates under `skills/` (installers ship everything there).
