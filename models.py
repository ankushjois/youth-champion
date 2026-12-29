from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field
import uuid


class SignOff(BaseModel):
    verifier_name: str
    contact_info: str  # Phone number or email
    voice_note_transcript: Optional[str] = None
    signed_at: datetime = Field(default_factory=datetime.now)


class ActivityEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    category: Literal["VOLUNTEER", "PAID_JOB", "ACTIVITY"]
    sub_category: str = "General"
    title: str
    organization_or_client: str
    hours: float
    pricing_model: Literal["HOURLY", "FLAT_RATE", "PER_ITEM", "NONE"] = "NONE"
    quantity: float = 1.0          # hours, jobs, or items depending on pricing_model
    material_cost: float = 0.0
    estimated_pay: float = 0.0
    role: str = ""                 # e.g., "Volunteer", "Debater", "Coach"
    achievement: str = ""          # e.g., "Semifinalist", "Raised $300"
    extra_details: dict[str, str] = Field(default_factory=dict)
    notes: str = ""
    status: Literal["PENDING_SIGNOFF", "VERIFIED", "LOGGED"] = "LOGGED"
    sign_off: Optional[SignOff] = None
    created_at: datetime = Field(default_factory=datetime.now)


class UserGoals(BaseModel):
    savings_goal_dollars: float = 500.0
    volunteer_hours_goal: float = 40.0
    zip_code: str = "55344"
