# How to work with this repo (AI Knowledge Copilot)

## Setup on any machine
1. Install Git and Docker (required). Then EITHER open in VS Code -> "Reopen in Container" (zero install),
   OR install the toolchain listed in README.md.
2. Copy `.env.example` to `.env` (Next.js project 01: `.env.local`).
3. Run `scripts/build.ps1` (Windows) or `scripts/build.sh` (Linux/macOS/WSL). `make build` also works.
4. Run tests: `scripts/test.ps1` or `scripts/test.sh`.

## Daily workflow (human + coding agent)
1. Open `PROGRESS.md` and find the current task id (for example P2-T3).
2. Open `prompts/tasks.md` and paste that task's prompt after `prompts/00-system-prompt.md` into the agent.
3. Agent writes the test first, implements, runs the test script, shows the output.
4. You review the diff. If tests fail twice, use `prompts/debug-prompt.md`.
5. Agent ticks the task in `PROGRESS.md`. Commit.
6. Tasks marked [HIGH-MODEL] in the plan should use a stronger model. After each phase, run `prompts/review-prompt.md` once with a strong model.

## Rules
- Branch names: `feat/<task-id>-short-name`, `fix/...`, `docs/...`.
- Commit style: Conventional Commits (`feat: add booking endpoint`).
- One task = one commit = at most about 150 lines of change.
- Never commit secrets. Only `.env.example` is committed.
- Definition of done: build passes, lint passes, tests pass, docs updated, PROGRESS.md ticked.

## Adding a new component
Create it under the folder named in docs/ARCHITECTURE.md, add a unit test, add it to docker-compose.yml, add a line to the architecture doc.