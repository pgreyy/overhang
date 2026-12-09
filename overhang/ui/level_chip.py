"""LevelChip: the level as a word plus icon. Never colour alone."""
from .fmt import icon

CHIPS = {
    "severe": ("severe", "fa-triangle-exclamation", "Severe"),
    "watch": ("watch", "fa-eye", "Watch"),
    "no depth": ("none", "fa-circle-minus", "No depth"),
    "none": ("none", "fa-minus", "Below Watch"),
    "incomplete": ("none", "fa-circle-exclamation", "Incomplete"),
}


def LevelChip(lv):
    data, ic, word = CHIPS.get(lv, CHIPS["none"])
    return f'<span class="chip" data-level="{data}">{icon(ic)}{word}</span>'
