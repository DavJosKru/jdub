"""jdub measure: the idle-memory table. JDUB has to stay light on a small laptop, so what it uses is measured and written down, not guessed."""
from __future__ import annotations

from typing import Any, Dict, List

from jdub import JdubError
from jdub.lifecycle import Context, others_note
from jdub.profile import typed

MIB = 1024 * 1024
ORDER = {"server": 0, "agent": 1, "registry": 2, "object-store": 3, "dns": 4}


def collect(ctx: Context, settle: bool = False) -> Dict[str, Any]:
    """Read what each running machine of the cluster uses, and compare the total with the budget.

    Inputs:
        ctx: the context.
        settle: True waits JDUB_SETTLE_SECONDS first, so that the figures are idle use and not the peak of starting up.
    Returns:
        cluster, rows (name, role, mib; servers first), total_mib, budget_mib (the whole platform's budget, JDUB_MEMORY_TARGET_MB), left_mib,
        within (the total is inside the budget) and settled.
    Calls:
        JdubError
        typed
        others_note
        ORDER.get
    """
    if settle:
        ctx.emit(f"waiting {ctx.cfg.get('JDUB_SETTLE_SECONDS')} seconds so that the cluster is idle")
        ctx.sleep(ctx.cfg.as_int("JDUB_SETTLE_SECONDS", 0, 3600))
    used = ctx.nodes.usage(ctx.name)
    if not used:
        raise JdubError(f"no machine of {ctx.name} is running, so there is nothing to measure: start it with '{typed(ctx.name, 'up')}'" + others_note(ctx))
    roles = {m.name: m.role for m in ctx.nodes.machines(ctx.name)}
    rows: List[Dict[str, Any]] = sorted(({"name": n, "role": roles.get(n, "?"), "mib": round(b / MIB, 1)} for n, b in used.items()),
                                        key=lambda row: (ORDER.get(row["role"], 9), row["name"]))
    total = round(sum(row["mib"] for row in rows), 1)
    budget = ctx.cfg.as_int("JDUB_MEMORY_TARGET_MB", 1)
    return {"cluster": ctx.name, "rows": rows, "total_mib": total, "budget_mib": budget, "left_mib": round(budget - total, 1),
            "within": total <= budget, "settled": settle}


def render(data: Dict[str, Any]) -> str:
    """Write the table as text.

    Inputs:
        data: what collect gave.
    Returns:
        The table, without a final newline.
    Calls:
        None.
    """
    width = max(len(row["name"]) for row in data["rows"]) + 2
    lines = [f"memory in use by {data['cluster']}" + (" (idle)" if data["settled"] else " (right now; 'jdub measure --settle' waits for idle)")]
    lines += [f"  {row['name']:<{width}}{row['role']:<14}{row['mib']:>8.1f} MiB" for row in data["rows"]]
    lines.append(f"  {'total':<{width}}{'':<14}{data['total_mib']:>8.1f} MiB")
    lines.append(f"  {'budget for the whole platform':<{width + 14}}{data['budget_mib']:>8d} MiB")
    lines.append(f"  {'left for what arrives with M2 to M5':<{width + 14}}{data['left_mib']:>8.1f} MiB" + ("" if data["within"] else "   (over the budget)"))
    return "\n".join(lines)
