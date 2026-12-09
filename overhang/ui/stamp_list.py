"""StampList: level changes for a token, with observed, calculated and confirmed times."""
from ..levels import event_kind
from .empty_state import EmptyState
from .fmt import E, icon, ratio_txt, when
from .level_chip import LevelChip

KIND_LABEL = {"warning": "Warning", "re-entry": "Re-entry, site only", "recovery": "Recovery, site only",
              "not stamped": "Not stamped, incomplete data"}


def stamp_link(w):
    if w.get("signature"):
        return (f'<span class="chip">{icon("fa-link")}devnet</span> <a href="https://explorer.solana.com/tx/'
                f'{E(w["signature"])}?cluster=devnet" rel="noopener">{E(w["signature"][:12])}...</a>')
    if event_kind(w) == "warning":
        return "Not yet recorded on devnet"
    return E(w.get("note", ""))


def StampList(events):
    if not events:
        return EmptyState("No level changes for this token yet.", "/scorecard.html", "See all warnings")
    rows = []
    for w in sorted(events, key=lambda w: w["taken_at"], reverse=True):
        kind = event_kind(w)
        ratio = ratio_txt(w["ratio"]) if w.get("ratio") else "n/a"
        rows.append(
            f'<tr><td data-label="Change">{E(KIND_LABEL.get(kind, kind))}</td><td data-label="Level">{LevelChip(w["level"])}</td>'
            f'<td data-label="Ratio" class="num">{ratio}</td><td data-label="Observed">{when(w.get("observed_at") or w["taken_at"])}</td>'
            f'<td data-label="Calculated">{when(w.get("calculated_at"))}</td>'
            f'<td data-label="Confirmed">{when(w.get("confirmed_at")) if w.get("signature") else "not on chain"}</td>'
            f'<td data-label="Record">{stamp_link(w)}</td></tr>')
    return ('<table class="tbl"><thead><tr><th>Change</th><th>Level</th><th class="num">Ratio</th><th>Observed</th>'
            '<th>Calculated</th><th>Confirmed (block time)</th><th>Record</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")
