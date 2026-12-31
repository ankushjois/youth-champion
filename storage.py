import json
from pathlib import Path
from models import ActivityEntry, UserGoals

DATA_DIR = Path("data")
ACTIVITIES_FILE = DATA_DIR / "activities.json"
GOALS_FILE = DATA_DIR / "goals.json"


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(exist_ok=True)


def load_activities() -> list[ActivityEntry]:
    if not ACTIVITIES_FILE.exists():
        return []
    raw = json.loads(ACTIVITIES_FILE.read_text(encoding="utf-8"))
    return [ActivityEntry.model_validate(item) for item in raw]


def save_activity(entry: ActivityEntry) -> None:
    _ensure_data_dir()
    activities = load_activities()
    # Update if ID exists, otherwise append
    activities = [a for a in activities if a.id != entry.id]
    activities.append(entry)
    payload = [a.model_dump(mode="json") for a in activities]
    ACTIVITIES_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_goals() -> UserGoals:
    if not GOALS_FILE.exists():
        return UserGoals()
    raw = json.loads(GOALS_FILE.read_text(encoding="utf-8"))
    return UserGoals.model_validate(raw)


def save_goals(goals: UserGoals) -> None:
    _ensure_data_dir()
    GOALS_FILE.write_text(
        json.dumps(goals.model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    # Quick standalone test for Phase 1
    sample = ActivityEntry(
        category="VOLUNTEER",
        title="Food shelf shift",
        organization_or_client="PROP",
        hours=2.0,
        status="PENDING_SIGNOFF",
    )
    save_activity(sample)
    loaded = load_activities()
    print(f"Saved and loaded {len(loaded)} activity:")
    print(loaded[-1].model_dump_json(indent=2))


def clear_activities() -> None:
    if ACTIVITIES_FILE.exists():
        ACTIVITIES_FILE.unlink()


def clear_activities() -> None:
    """Clears all saved activities from the local JSON log."""
    _ensure_data_dir()
    ACTIVITIES_FILE.write_text("[]", encoding="utf-8")


def clear_activities() -> None:
    """Clears all saved activities from the local JSON log."""
    _ensure_data_dir()
    ACTIVITIES_FILE.write_text("[]", encoding="utf-8")


def clear_activities() -> None:
    """Clears all saved activities from the local JSON log."""
    _ensure_data_dir()
    ACTIVITIES_FILE.write_text("[]", encoding="utf-8")
