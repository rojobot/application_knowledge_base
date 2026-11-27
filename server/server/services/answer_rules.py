"""Answer field whitelist, limits and enums: identical to local/viewer/server.py save_answer."""
from datetime import date

FIELDS: dict[str, tuple[str | None, int]] = {
    "Answer": ("answer", 50000),
    "Evidence / Interview Notes": ("evidence", 50000),
    "Respondent": ("respondent", 500),
    "Interview Date": ("interview_date", 10),
    "Answer Source": ("answer_source", 100),
    "Agrees with Fact(s)?": ("agrees_with_facts", 20),
    "Disagreement Detail": ("disagreement_detail", 50000),
    "Carry into Oracle?": ("carry_into_oracle", 40),
    "Re-stamp?": (None, 3),
}
CHOICES: dict[str, set[str]] = {
    "Answer Source": {"", "BA", "AI-assisted (BA reviewed)", "AI-conducted (respondent confirmed)"},
    "Agrees with Fact(s)?": {"", "Yes", "No", "Partly", "n/a"},
    "Carry into Oracle?": {"", "Yes - as is", "Yes - changed", "No - interim only", "Undecided"},
    "Re-stamp?": {"", "Yes"},
}
ATTR_TO_FIELD = {attr: name for name, (attr, _limit) in FIELDS.items() if attr}


class AnswerValidationError(ValueError):
    pass


def validate_updates(updates) -> tuple[dict[str, object], bool]:
    """Returns ({attribute: value}, restamp_requested). Empty strings clear a field."""
    if not isinstance(updates, dict) or not updates:
        raise AnswerValidationError("Provide at least one answer field to save.")
    unknown = sorted(set(updates) - set(FIELDS))
    if unknown:
        raise AnswerValidationError(f"Unsupported answer fields: {', '.join(unknown)}.")
    values: dict[str, object] = {}
    restamp = False
    for name, raw in updates.items():
        attr, limit = FIELDS[name]
        if not isinstance(raw, str):
            raise AnswerValidationError(f"{name} must be text.")
        if len(raw) > limit:
            raise AnswerValidationError(f"{name} exceeds the {limit} character limit.")
        parsed_date = None
        if name == "Interview Date" and raw:
            try:
                parsed_date = date.fromisoformat(raw)
            except ValueError:
                raise AnswerValidationError("Interview Date must use YYYY-MM-DD format.") from None
        if name in CHOICES and raw not in CHOICES[name]:
            raise AnswerValidationError(f"{name} has an unsupported value.")
        if name == "Re-stamp?":
            restamp = raw == "Yes"
        elif name == "Interview Date":
            values[attr] = parsed_date
        else:
            values[attr] = raw
    return values, restamp
