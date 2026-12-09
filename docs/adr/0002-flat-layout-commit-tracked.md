# Flat layout, commit-tracked versions

One monorepo, flat `skills/<name>/`, so Claude's default plugin scan finds every skill with no path list (https://code.claude.com/docs/en/plugins/manifest-reference). `plugin.json` omits `version`: updates follow commit SHA; a fixed `version` blocks pushes until bumped.

## Consequences

- `main` is the release; tags optional for pinning. Add changesets/semver when consumers need stable releases.
- `claude plugin validate` warns on missing `version`: expected.
- Past ~20 skills, revisit categories (`skills/<cat>/<name>`) and list paths in `plugin.json`.
- Template file is `SKILL.template.md`: `npx skills` searches recursively when standard dirs hold no skills, so any `SKILL.md` outside `skills/` would ship.
