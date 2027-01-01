import json
import re
from pathlib import Path
from models import ActivityEntry, UserGoals

DATA_DIR = Path("data")


def _safe_user(user_id: str = "guest") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", str(user_id).strip().lower())
    return cleaned or "guest"


def _user_dir(user_id: str = "guest") -> Path:
    d = DATA_DIR / _safe_user(user_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _activities_file(user_id: str = "guest") -> Path:
    return _user_dir(user_id) / "activities.json"


def _goals_file(user_id: str = "guest") -> Path:
    return _user_dir(user_id) / "goals.json"


def load_activities(user_id: str = "guest") -> list[ActivityEntry]:
    path = _activities_file(user_id)
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [ActivityEntry.model_validate(item) for item in raw]


def save_activity(entry: ActivityEntry, user_id: str = "guest") -> None:
    activities = load_activities(user_id)
    activities = [a for a in activities if a.id != entry.id]
    activities.append(entry)
    payload = [a.model_dump(mode="json") for a in activities]
    _activities_file(user_id).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_goals(user_id: str = "guest") -> UserGoals:
    path = _goals_file(user_id)
    if not path.exists():
        return UserGoals()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return UserGoals.model_validate(raw)


def save_goals(goals: UserGoals, user_id: str = "guest") -> None:
    _goals_file(user_id).write_text(
        json.dumps(goals.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )


def clear_activities(user_id: str = "guest") -> None:
    """Clears all saved activities from the user's local JSON log."""
    _activities_file(user_id).write_text("[]", encoding="utf-8")
