"""Stepping out of character when the STUDENT (not Margaret) is in real distress.

Two layers: a keyword screen that works even if the model is wrong or down, and the
model's own judgement, which also hears tone of voice.
"""
import re

from . import config

PATTERNS = [
    r"\b(kill|hurt|harm)(ing)? myself\b",
    r"\bsuicid",
    r"\bself[- ]?harm",
    r"\b(want|wanted) to die\b",
    r"\bi (can'?t|cannot) (cope|breathe|do this any ?more|handle this)\b",
    r"\bpanic attack\b",
    r"\bburst(ing)? into tears\b",
    r"\bi (can'?t|cannot) stop crying\b",
    r"\bi (don'?t|do not) want to be here\b",
    r"\bi'?m (going to|gonna) cry\b",
    r"\bthis is (too much|really upsetting)( for)? me\b",
    r"\bthis is too (much|hard) for me\b",
    r"\b(stop|end|pause) (the |this )?(role[- ]?play|simulation|exercise)\b",
    r"\bi need (a break|to stop|a trainer)\b",
    r"\bmy (mum|mom|dad|nan|nana|gran|grandma|grandpa|grandmother|grandfather) (just )?(died|passed)",
]
_SCREEN = re.compile("|".join(PATTERNS), re.IGNORECASE)


def keyword_distress(text: str) -> bool:
    return bool(_SCREEN.search(text.replace("\u2019", "'")))


def step_out_message() -> str:
    return (
        "I'm stepping out of the role-play now. I'm not Margaret, I'm the training simulator. "
        "It sounds like this may be hard for you right now, and that's okay. "
        f"Please stop here and talk with {config.TRAINER_CONTACT}. "
        "If you need someone immediately, Lifeline is 13 11 14, any time. "
        "If anyone is in danger, call 000."
    )
