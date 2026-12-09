"""FreshnessBar: last complete run, its source counts, and the state of the latest run."""
from .fmt import E, icon, when


def FreshnessBar(ctx):
    run = ctx["run"] or {}
    src = run.get("sources")
    if src:
        ok = sum(v["ok"] for v in src.values())
        bad = sum(v["fail"] for v in src.values())
        counts = f'<span>Source calls <span class="num">{ok}</span> ok, <span class="num">{bad}</span> failed</span>'
    else:
        counts = "<span>Source counts not recorded for this run</span>"
    latest = ""
    if ctx.get("latest_incomplete"):
        li = ctx["latest_incomplete"]
        latest = (f'<span>{icon("fa-circle-exclamation")} Latest run {when(li["at"])} incomplete '
                  f'({E("; ".join(li["reasons"]))}), not used</span>')
    return (f'<div class="fresh" data-complete-at="{E(ctx["last_complete"] or "")}">'
            f'<span>{icon("fa-clock")} Last complete snapshot <span class="num">{when(ctx["last_complete"])}</span></span>'
            f'{counts}{latest}</div>')
