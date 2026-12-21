# Git Branching Strategy

## 1. Branching Strategy

`develop` is the stable source of truth where all completed work is integrated. **Epic branches** group related work. **Task branches** are where individual development happens.

### Branch Hierarchy

```
main                                              ← customer releases only (tagged)
 └── develop                                      ← stable integration branch
      └── epic/PROJ-200-device-management         ← one per EPIC
           ├── task/PROJ-197-add-devices-ui        ← independent task
           ├── task/PROJ-198-device-setup-screen   ← independent task
           └── task/PROJ-199-button-effect-edit    ← depends on PROJ-198
                                                      ↑ branches from PROJ-198, not epic
```

### Branch Naming

```
<type>/<TICKET-ID>-<short-kebab-description>
```

| Type | When to use | Branch from | PR target |
|------|------------|-------------|-----------|
| `epic/` | Groups an EPIC's work | `develop` | `develop` (when all tasks done) |
| `task/` | Any work under an EPIC | epic branch (or dependency branch) | epic branch (or dependency branch) |
| `bugfix/` | Bug fixes (including critical/urgent) | `develop` | `develop` |

**Rules:**

- Every branch **must** have a ticket ID. No branch without a ticket.
- Lowercase kebab-case, 3–5 words max.
- Never commit directly to `main`, `develop`, or epic branches — all changes via PR.
- **Only `bugfix/` targets `develop` directly.** Everything else flows through an epic branch.
- `main` is only updated by merging `develop` at release time.

### Epic Branches

Every EPIC gets an epic branch — no exceptions. When you pick up a story, check if the epic branch exists. If not, **you create it from `develop`**, then branch your `task/` from it.

- No direct commits — all work enters via squash-merged PRs from task branches.
- Sync with `develop` weekly by merging `develop` into the epic (not rebase — other devs have branches based on it).
- When all tasks are complete, merge epic → `develop` via **regular merge** (not squash) to preserve task-level history.

### Dependent Branches

When a task depends on another task's in-progress work:

```
epic/PROJ-200-device-management
 └── task/PROJ-198-device-setup-screen       ← upstream task
      └── task/PROJ-199-button-effect-edit   ← dependent task (branches from upstream)
```

1. The **dependent task** branches from the **upstream task's branch**.
2. The **upstream task** PRs into the epic branch. The **dependent task** PRs into the upstream task's branch.
3. The upstream PR merges first. The dependent task then **retargets** their PR to the epic branch and rebases.
4. While the upstream task is still in progress, the dependent task rebases onto it **daily**.

### Branch Lifecycle

| Branch type | Max lifetime | Merge strategy |
|-------------|-------------|----------------|
| `task/`, `bugfix/` | 3–5 days | Squash merge |
| `epic/` | Duration of the EPIC | Regular merge into `develop` |

---

## 2. Commit Messages

[Conventional Commits](https://www.conventionalcommits.org/) format:

```
<type>: <imperative summary, max 72 chars> (TICKET-XXX)
```

| Prefix | Use for |
|--------|---------|
| `feat:` | New feature or capability |
| `fix:` | Bug fix |
| `refactor:` | Code restructuring, no behaviour change |
| `test:` | Adding or updating tests |
| `chore:` | Build, CI, tooling, dependency updates |
| `docs:` | Documentation only |

Examples:

```
feat: implement button effect parameter editing (PROJ-199)
fix: prevent spurious triggers outside home screen (PROJ-245)
chore: regenerate code after config tool changes (PROJ-310)
```

Avoid vague messages like `Fixed bugs` or `Updated code`. Use the body for *why*, not *what*.

---

## 3. Pull Request Standards

### PR Title

Same format as commit messages — becomes the squash-merge commit message:

```
<type>: <short summary> (TICKET-XXX)
```

### PR Description Template

```markdown
## Summary
<!-- 1–3 sentences: What changed and WHY. -->
Fixes TICKET-XXX

## What Changed
- ...

## How to Test
1. Step one.
2. Step two.
3. Verify expected behaviour.

## Test Results
- [ ] Unit tests pass
- [ ] Manual testing completed
- [ ] No new compiler warnings

## Risks / Side Effects
<!-- "None" is acceptable. -->
```

### PR Size

Keep PRs under 500 lines. Over 1000 lines must be split unless it's generated code or formatting/refactoring-only changes — isolate these in a **single, separate commit** and call it out in the PR description.

---

## 4. Code Review

- **1 approval** minimum. **2 approvals** for shared/critical subsystems.
- Review response time: bugfix same-day, task 1 business day.
- Author merges after approval.

### Review Checklist

**Correctness:** edge cases, null pointers, buffer bounds, off-by-one errors, race conditions.

**Tests:** new code paths covered, existing tests still valid.

**Style:** consistent with project conventions, no commented-out code, no `TODO` without a ticket.

Use `nit:` (nitpicky) or `suggestion:` for non-blocking feedback. Be specific.

---

## 5. Testing Requirements

### Before Opening a PR

| Check | Required |
|-------|----------|
| Unit tests pass | Always |
| No new warnings | Always |
| Functional sanity test | Always |

---

## 6. Handling Conflicts

**Task branches** — rebase onto parent:

```sh
git fetch origin
git rebase origin/epic/PROJ-200-device-management   # or origin/task/PROJ-198-...
```

**Epic branches** — merge from develop (never rebase):

```sh
git fetch origin && git merge origin/develop
```

**Generated files** — regenerate from the authoritative tool; never resolve manually.

**After a dependency merges into epic** — the dependent task rebases onto the updated epic branch, resolves conflicts, and retargets their PR.

---

## 7. Repository Settings

### Branch Permissions (`main` and `develop`)

- [ ] No direct pushes — all changes via PR
- [ ] Minimum 1 approval required
- [ ] No merge with unresolved tasks/comments
- [ ] All builds must pass (when CI is configured)

### Merge Settings

- [ ] Squash as default strategy
- [ ] Disable fast-forward
- [ ] Auto-delete merged branches
- [ ] Set up default reviewer group
