# HCL Hackathon

Workspace for our two-developer team at the HCL Hackathon (HR Tech track).

Right now the repository holds no application code. It contains the **Claude Code setup** we use to take a problem statement from analysis to a tested app: a team of specialist agents and the skills they use. The app gets built here once the problem statement is released.

## How we work

Every new problem statement follows the same steps, run by the `lead-orchestrator` agent:

1. **Analyse.** `problem-analyst` turns the statement into requirements (MUST / SHOULD / COULD), edge cases and acceptance criteria.
2. **Design.** `system-architect` writes the architecture, API contracts, database schema and diagrams.
3. **Approve.** The lead combines both, presents the design and waits for our approval before major implementation.
4. **Build.** `backend-ai-engineer` and `frontend-engineer` work in parallel on separate files.
5. **Test and report.** `qa-security-reporter` tests every flow, reviews security and keeps `docs/REPORT.md` up to date for the evaluators.
6. **Verify.** The app must run end to end before we call it done.

## Agents

| Agent | Role |
|---|---|
| `lead-orchestrator` | Plans the work, hands tasks to the specialists, reviews their output and approves integration. |
| `problem-analyst` | Writes requirements, priorities, edge cases and acceptance criteria. Writes no code. |
| `system-architect` | Writes the architecture, API contracts, database schema, security approach and diagrams. |
| `backend-ai-engineer` | Builds APIs, database access, auth and validation, plus AI/LLM features where the design justifies them. |
| `frontend-engineer` | Builds a clean, responsive UI connected to the agreed APIs. |
| `qa-security-reporter` | Tests the app, finds bugs, reviews security and maintains the final technical report. |

The agent definitions are in [`.claude/agents/`](.claude/agents/).

## Skills

| Skill | Used for |
|---|---|
| [`archify`](.claude/skills/archify/) | Architecture, sequence, data-flow and ER diagrams as interactive HTML. |
| [`frontend-design`](.claude/skills/frontend-design/) | Choosing a deliberate visual design that doesn't look like a default template. |
| [`security-audit`](.claude/skills/security-audit/) | Security review and vulnerability checks of the code and APIs. |

## Engineering principles

- **Keep it simple:** a modular monolith with minimal dependencies. No Kafka, Kubernetes, Redis or vector databases unless the problem really needs them.
- **Use AI only where it helps.** Every AI feature must be justified and keep working gracefully if the AI API is down.
- **Keep `main` working:** use feature branches and pull requests, and never overwrite someone's uncommitted work.
- **Keep secrets out of git:** use environment variables and commit only `.env.example`, never `.env`. The [`.gitignore`](.gitignore) already excludes these.
- **When time is short, cut optional features first.** The app must always run.

## Getting started

1. Clone the repository:

   ```bash
   git clone https://github.com/CrazAzartto/hcl-hackthon.git
   cd hcl-hackthon
   ```

2. Open the folder in [Claude Code](https://claude.com/claude-code). The agents and skills in `.claude/` load automatically.
3. Give the problem statement to the `lead-orchestrator` agent to start the workflow.

## Deliverables

- A working application (frontend, backend, database)
- `docs/REPORT.md`: the technical report covering requirements, architecture, API docs, data flow, technology choices, security, testing results, known limitations and evaluator Q&A
