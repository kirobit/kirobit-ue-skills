# AGENTS.md

Guidance for coding agents (Claude Code, Codex, Gemini CLI, Copilot, ...) working **in this repo**.

## What this repo is

Agent skills for Unreal Engine 5 C++ work. Each skill is a folder under `skills/` with a `SKILL.md`
(frontmatter `name` + `description`, then instructions), optional `references/` loaded on demand,
and optional `scripts/`.

## Conventions

- `<skills-dir>` in a skill means the folder your agent installed the skills into
  (e.g. `.claude/skills`, `.agents/skills`). Scripts are always at `<skills-dir>/<skill>/scripts/`.
- Per-project settings (engine path, build target, `run_tests`) live in the user's project, in the
  `## UE Build Cache` block of its `AGENTS.md` (or `CLAUDE.md`). Never hardcode a machine path in a skill.
- Skills that a later release adds are referenced as optional: "if the `X` skill is installed, ...".
  Every skill must work with only the skills in this repo installed.
- Keep `SKILL.md` short; move detail into `references/`.
- Scripts are Python 3 standard library only, and must work on git and Perforce projects.

## Before you change a skill

- Check every path you add is relative or a placeholder (`<ProjectRoot>`, `<skills-dir>`).
- Run a script you changed against a real UE project before opening a PR.
