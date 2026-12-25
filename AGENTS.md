# Project context

- The user is building a resume project: a small Firecrawl-inspired documentation crawler with AI knowledge search and cited answers.
- Selected technologies: Python/FastAPI backend and Next.js frontend. The lightweight MVP uses one API process and SQLite/FTS5.
- The user prefers short explanations and wants to control agent and token overhead.
- Installing workflow skills does not authorize deploying services, spending money, or implementing every proposed feature.

# Planning and context

- Product planning is saved in `docs/PROJECT_PLAN.md`; the dependency-ordered build backlog is `docs/IMPLEMENTATION_BACKLOG.md`. Read the relevant sections before implementation.
- Project name: **DocWeft**. Start with FastAPI background tasks, Gemini, and no cache. Consider an in-process cache only if measurements justify it.
- Planning-task ID: `2026-12-23-documentation-crawler-project-plan`. Its completion means the plan was delivered, not that the application was built. Create or select an implementation task when implementation is requested; keep the saved product plan as the specification.

- Use `planning-with-files` for substantial multi-step project work and handoffs. Simple questions and small edits do not need a planning workflow.
- Preserve accepted decisions, scope, acceptance checks, progress, and the next action in project planning files. Store concise factual summaries, never private reasoning, credentials, or raw chat transcripts.
- Read the relevant existing plan before replanning; update it when the user changes direction.
- Load supporting skill references only when needed. Keep model/provider pricing and quota assumptions explicit.

# Agent and token policy

- Default to one agent. Handle tightly related work together.
- Use `dispatching-parallel-agents` only for substantial independent tasks with a clear benefit. The user's orchestration request permits selective delegation for this project, subject to host instructions and limits.
- Prefer at most two delegated workers at a time. Give each worker exclusive file ownership or a read-only task. Agree on interfaces before parallel implementation.
- Delegate using a short, self-contained brief: objective, relevant files, constraints, acceptance checks, and expected result. Avoid forwarding the full conversation.
- Workers should report results, changed files, checks run, and blockers concisely. They should return to the coordinator for further delegation.
- Reuse an existing worker for follow-up fixes. Avoid duplicate research, unnecessary review chains, and agents for trivial tasks.
- Keep the active model unless the user explicitly requests a different one. Skills do not themselves provide access to cheaper models or billing controls.
- Run checks relevant to the change. Expand testing when failures, integration risk, or project requirements justify it.
- Treat parallelism as a possible latency improvement, not a guaranteed token saving. Report actual token usage only when trusted usage data is available; label estimates clearly.
- If the user supplies a hard token/spend limit and the tools cannot enforce it, state that limitation before promising compliance.

# Installed skills and provenance

The four Superpowers role references below are installed at commit `522986dabe61efd8bee711a6ffe30df679cf6195`. Use the relevant skill on demand and follow the project's existing lightweight workflow and delegation limits.

| Role | Installed skill | Use in DocWeft |
|---|---|---|
| Tester | `test-driven-development` | Define observable behavior and verify meaningful regressions. |
| Reviewer | `requesting-code-review` | Supply the reviewer template and prioritize findings from the actual changes. |
| Developer | `executing-plans` | Work a scoped build milestone and record the checks that ran. |
| Manager | `writing-plans` | Break an approved milestone into tasks with acceptance checks. Continue to track state in Planning with Files. |

These skills are workflow instructions. Launch a separate agent only for assigned work.

- Planning with Files: `/Users/prathamsoni/.codex/skills/planning-with-files/SKILL.md`
  - Source: https://github.com/OthmanAdi/planning-with-files/tree/c4f7d19c38c5459c7e37c4ac66399a403963338a/.agents/skills/planning-with-files
- Dispatching Parallel Agents: `/Users/prathamsoni/.codex/skills/dispatching-parallel-agents/SKILL.md`
  - Source: https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195/skills/dispatching-parallel-agents
- These are selected standalone skills. No broader plugin workflow or optional autonomous mode was configured by this setup.
