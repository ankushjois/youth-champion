from typing import Literal, Optional
from pydantic import BaseModel
from google import genai
from google.genai import types
from models import ActivityEntry


class ParsedActivity(BaseModel):
    category: Literal["VOLUNTEER", "PAID_JOB", "ACTIVITY"]
    title: str
    organization_or_client: str
    hours: float
    notes: str = ""


SYSTEM_PROMPT = """
You are the router agent for YouthChampion (YC), an app for teens to log volunteering, paid gigs, and school/extracurricular activities.
Classify the user's input (text or audio) into one of three categories:
- VOLUNTEER: unpaid community service (e.g., food shelf, PROP, library)
- PAID_JOB: paid work (e.g., babysitting, tutoring, lawn care)
- ACTIVITY: school clubs, sports, competitions, debate, music, etc.

Extract a short title, the organization or client name, the number of hours (default to 1.0 if not mentioned), and any extra details (like number of kids, topic, or if they asked for a wage recommendation) into notes.
"""


def parse_user_input(
    text: Optional[str] = None,
    audio_bytes: Optional[bytes] = None,
) -> ActivityEntry:
    client = genai.Client()

    contents = []
    if text:
        contents.append(text)
    if audio_bytes:
        contents.append(
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
        )

    if not contents:
        raise ValueError("Provide either text or audio input.")

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=ParsedActivity,
        ),
    )

    parsed = ParsedActivity.model_validate_json(response.text)
    status = (
        "PENDING_SIGNOFF"
        if parsed.category in ("VOLUNTEER", "PAID_JOB")
        else "LOGGED"
    )

    return ActivityEntry(
        category=parsed.category,
        title=parsed.title,
        organization_or_client=parsed.organization_or_client,
        hours=parsed.hours,
        notes=parsed.notes,
        status=status,
    )


def transcribe_voice_signoff(audio_bytes: bytes) -> str:
    """Transcribes an adult's short voice confirmation."""
    client = genai.Client()
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            "Transcribe this short verbal confirmation accurately in one or two sentences.",
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
        ],
    )
    return response.text.strip()
