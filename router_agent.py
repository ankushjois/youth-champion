import os
from typing import Literal, Optional
from pydantic import BaseModel
from google import genai
from google.genai import types
from models import ActivityEntry


class DetailItem(BaseModel):
    key: str
    value: str


class ParsedActivity(BaseModel):
    category: Literal["VOLUNTEER", "PAID_JOB", "ACTIVITY"]
    sub_category: str = "General"
    title: str
    organization_or_client: str
    hours: float = 1.0
    pricing_model: Literal["HOURLY", "FLAT_RATE", "PER_ITEM", "NONE"] = "NONE"
    quantity: float = 1.0
    material_cost: float = 0.0
    role: str = ""
    achievement: str = ""
    extra_details: list[DetailItem] = []
    notes: str = ""


SYSTEM_PROMPT = """
You are the router agent for YouthChampion (YC), an app for teens to log volunteering, paid gigs, and school/extracurricular activities.
Classify the user's input (text or audio) into one of three categories:
- VOLUNTEER: unpaid community service (e.g., food shelf, PROP, library, park cleanup)
- PAID_JOB: paid work (e.g., babysitting, tutoring, lawn care, baking/crafts, refereeing, video editing)
- ACTIVITY: school clubs, sports, competitions, debate, robotics, orchestra, etc.

Extract:
- sub_category: short 1-3 word tag (e.g., "Hunger Relief", "Babysitting", "STEM Tutoring", "Debate", "Baking", "Video Editing")
- title: short activity title
- organization_or_client: who it's for
- hours: total hours spent (default 1.0 if unmentioned)
- pricing_model: for PAID_JOB, choose HOURLY, FLAT_RATE, or PER_ITEM. For VOLUNTEER/ACTIVITY, use NONE.
- quantity: if HOURLY use hours; if FLAT_RATE use number of jobs/games; if PER_ITEM use number of items sold.
- material_cost: any mentioned cost of supplies/ingredients/gas in dollars (default 0.0)
- role: e.g., "Volunteer", "Team Captain", "Tutor", "Debater"
- achievement: any award, placement, or milestone mentioned (e.g., "Quarterfinalist", "Raised $200")
- extra_details: key-value pairs for specific facts (e.g., key="num_kids", value="2" or key="subject", value="Algebra")
- notes: any remaining context
"""


def parse_user_input(
    text: Optional[str] = None,
    audio_bytes: Optional[bytes] = None,
) -> ActivityEntry:
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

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
    details_dict = {item.key: item.value for item in parsed.extra_details}

    return ActivityEntry(
        category=parsed.category,
        sub_category=parsed.sub_category,
        title=parsed.title,
        organization_or_client=parsed.organization_or_client,
        hours=parsed.hours,
        pricing_model=parsed.pricing_model,
        quantity=parsed.quantity if parsed.pricing_model != "HOURLY" else parsed.hours,
        material_cost=parsed.material_cost,
        role=parsed.role,
        achievement=parsed.achievement,
        extra_details=details_dict,
        notes=parsed.notes,
        status=status,
    )


def transcribe_voice_signoff(audio_bytes: bytes) -> str:
    """Transcribes an adult's short voice confirmation."""
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            "Transcribe this short verbal confirmation accurately in one or two sentences.",
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
        ],
    )
    return response.text.strip()
