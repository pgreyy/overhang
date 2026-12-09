"""EmptyState: what is missing and one next action."""
from .fmt import E, icon


def EmptyState(text, href=None, action=None):
    act = f' <a class="btn" href="{E(href)}">{E(action)}</a>' if href and action else ""
    return f'<div class="panel empty">{icon("fa-circle-info")}<p>{E(text)}</p>{act}</div>'
