# Contributing

Thank you for trying the skills. Feedback from other Unreal developers is how they get better.

## Report a problem or give feedback

- Open a [bug report](https://github.com/kirobit/kirobit-ue-skills/issues/new?template=bug_report.yml) when a skill does the wrong thing or a script fails.
- Open a [skill feedback](https://github.com/kirobit/kirobit-ue-skills/issues/new?template=skill_feedback.yml) issue for a mistake the agent still makes, or a rule to add or drop.
- Use [Discussions](https://github.com/kirobit/kirobit-ue-skills/discussions) for questions, ideas and what you built.

Include the agent, the model and your Unreal Engine version. Remove project names, paths and anything private from logs before you paste them.

## Change a skill

I write the skills in my own project and export them to this repo with a script. The next export overwrites any direct change to `skills/`, so I don't merge pull requests into `skills/` as they are.

To propose a change:

1. Open an issue that describes the change and the mistake it fixes.
2. A pull request with the exact wording is welcome as part of that issue.
3. I copy the change into my source skill, export again, and close the issue with a link to the commit. You are credited in the commit message.

Pull requests that change only `README.md`, `README.zh-CN.md`, `CONTRIBUTING.md` or `.github/` merge directly.

## Writing style

The skills hold only what a model doesn't already know. A good change names a mistake the agent makes and the rule that prevents it. A table of facts the model already knows is not a good change.
