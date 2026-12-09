# ComEx Skills

Source repo for ComEx agent skills, installed into many agents from one copy.

## Language

**Skill**:
Folder holding one `SKILL.md`, per Agent Skills spec.
_Avoid_: prompt, command, instruction

**Template**:
Starting copy of a Skill; never installed.
_Avoid_: example skill, boilerplate

**Installer**:
Existing third-party tool that copies Skills into an Agent.
_Avoid_: CLI, setup script

**Marketplace**:
Catalog `comex` that lists the Plugin.
_Avoid_: registry, store

**Plugin**:
Bundle `comex-skills` that ships every Skill to Claude Code or Copilot.
_Avoid_: package, extension

**Agent**:
Coding assistant that loads Skills.
_Avoid_: target, client
