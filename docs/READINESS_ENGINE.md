# Project Readiness Engine Documentation

Mentiova has transitioned from a percentage-tracking model to a priority-based **Readiness Engine** designed to act as a Decision Support System. This document defines the task priorities, readiness rules, and evaluation workflow.

## Priority Definitions

Task priorities dictate their impact on the project launch:

* **Critical**: Required before GO.
  * Any unfinished or blocked Critical task blocks the entire project launch.
  * All dependencies of Critical tasks must be fully resolved (status is `Completed`).
* **High**: Important but not GO-blocking.
  * These tasks should be completed, but their status does not prevent the project from launching.
* **Medium**: Normal work.
  * General project tasks with standard operational priority. Non-blocking.
* **Low**: Optional work.
  * Refactoring, minor tweaks, or nice-to-have features. Non-blocking.

---

## Readiness Rules & Decision Logic

The Readiness Engine evaluates the project state and outputs a final decision status: **GO** or **NO GO**.

The final status is determined by evaluating two criteria: **Task Readiness** and **Executive Approval**. Both must pass for the project to be declared **GO**.

### 1. Task Readiness
Evaluated automatically by the system based on the active tasks in the project. For Task Readiness to be `READY`:
* **No unfinished Critical tasks**: All tasks with `priority="Critical"` must have `status="Completed"`.
* **No blocked Critical tasks**: No tasks with `priority="Critical"` can have `status="Blocked"`.
* **All Critical dependencies resolved**: For every task with `priority="Critical"`, if the task has a dependency (`blocked_by` is not null), the blocking task's status must be `Completed`.

### 2. Executive Approval
Requires manual checklist sign-off and final confirmation from the CEO:
* **CEO Checklist Completed**: All checklist items on the CEO dashboard (e.g. development complete, testing complete, etc.) must be marked `True`.
* **CEO Confirmation Recorded**: The project must be explicitly confirmed as ready by the CEO.

### Final Decision Grid

| Task Readiness | CEO Checklist | CEO Confirmation | FINAL STATUS |
| :--- | :--- | :--- | :--- |
| **READY** | **COMPLETE** | **APPROVED** | **GO** |
| *ANY OTHER STATE* | *ANY OTHER STATE* | *ANY OTHER STATE* | **NO GO** |

---

## Readiness Engine Data Schema

The `ReadinessService.evaluate_project_readiness()` method evaluates the project and returns the following schema:

```python
{
    "task_readiness": bool,          # True if task readiness conditions pass
    "ceo_confirmation": bool,        # True if CEO confirmed project readiness
    "checklist_complete": bool,      # True if all CEO checklist items are done
    "critical_completion": int,      # Completion % of Critical tasks
    "high_completion": int,          # Completion % of High tasks
    "medium_completion": int,        # Completion % of Medium tasks
    "low_completion": int,           # Completion % of Low tasks
    "go_signal": bool                # True if both Task Readiness and Executive Approval are met
}
```
