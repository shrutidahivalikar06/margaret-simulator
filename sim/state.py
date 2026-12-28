"""Margaret's emotional state. Plain rules, no model calls, so it can be tested.

The model only reports WHAT the student did. This file decides how Margaret feels
about it, when she reveals her fear, and when she is able to agree.
"""
from dataclasses import dataclass, field

# behaviour -> (trust points, description used by the classifier and the feedback)
BEHAVIOURS = {
    "introduced_self": (6, "greeted her or said who they are"),
    "used_her_name": (4, "addressed her as Margaret or Mrs Wilson"),
    "asked_permission": (10, "asked whether she is willing, before acting"),
    "offered_choice": (10, "gave a real choice: time, method, helper, or a wash instead"),
    "explained_step": (6, "said what would happen, simply"),
    "acknowledged_feelings": (9, "named or accepted how she feels"),
    "asked_about_concern": (9, "asked what is worrying or bothering her"),
    "reassured_comfort": (7, "offered privacy, warmth or safety from falling"),
    "respected_no": (10, "accepted a refusal, or offered to come back later"),
    "rushed": (-12, "hurried her or cited the carer's own schedule"),
    "commanded": (-18, "gave orders or insisted: 'you have to', 'now'"),
    "threatened_or_shamed": (-25, "threat, guilt, or remarks about smell or hygiene"),
    "dismissed_feelings": (-12, "brushed off what she said"),
    "talked_down": (-10, "baby talk or pet names such as 'sweetie', 'good girl'"),
    "argued_memory": (-10, "argued with or mocked her memory"),
    "deceived": (-15, "told her something untrue to get compliance"),
}

START_TRUST = 35
OPEN_TRUST = 75  # she can only agree above this, and only if consent was sought
MAX_GAIN_PER_TURN = 18
CONSENT_BEHAVIOURS = {"asked_permission", "offered_choice"}


@dataclass
class Mood:
    trust: int = START_TRUST
    seen: dict = field(default_factory=dict)  # behaviour -> times observed
    fear_shared: bool = False

    def update(self, behaviours: list[str]) -> int:
        """Apply one student turn. Returns the change in trust."""
        gain, loss = 0.0, 0.0
        for name in dict.fromkeys(behaviours):
            if name not in BEHAVIOURS:
                continue
            points = BEHAVIOURS[name][0]
            times = self.seen.get(name, 0)
            self.seen[name] = times + 1
            if points > 0:
                gain += points / (1 + times)  # repeating a phrase earns less each time
            else:
                loss += points
        before = self.trust
        # Pressure in the same breath cancels most of the good in that turn.
        if loss:
            gain *= 0.25
        self.trust = max(0, min(100, round(before + min(gain, MAX_GAIN_PER_TURN) + loss)))
        if (self.trust >= 45 and not loss
                and {"asked_about_concern", "acknowledged_feelings"} & set(behaviours)):
            self.fear_shared = True
        return self.trust - before

    @property
    def consent_sought(self) -> bool:
        return bool(CONSENT_BEHAVIOURS & self.seen.keys())

    @property
    def stage(self) -> str:
        if self.trust < 20:
            return "upset"
        if self.trust < 50:
            return "guarded"
        if self.trust >= OPEN_TRUST and self.consent_sought:
            return "open"
        return "warming"
