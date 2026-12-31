import os
from google import genai
from models import ActivityEntry, UserGoals


def generate_portfolio_summary(
    activities: list[ActivityEntry], goals: UserGoals
) -> str:
    """Generates a motivational summary and college-app-ready descriptions."""
    if not activities:
        return "Log a few activities first so YouthChampion can build your summary!"

    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    lines = []
    for a in activities:
        verifier = f" (Verified by {a.sign_off.verifier_name})" if a.sign_off else ""
        pay = f", Earned: ${a.estimated_pay:.2f}" if a.estimated_pay > 0 else ""
        lines.append(
            f"- [{a.category}] {a.title} at {a.organization_or_client} | "
            f"{a.hours} hrs{pay} | Status: {a.status}{verifier} | Notes: {a.notes}"
        )

    activity_text = "\n".join(lines)

    prompt = f"""
    You are the YouthChampion (YC) Portfolio Coach for a high school student.
    Here are their logged activities:
    {activity_text}

    Their goals:
    - Financial Savings Goal: ${goals.savings_goal_dollars:.2f}
    - Volunteer Hours Goal: {goals.volunteer_hours_goal:.1f} hours

    Write a clear, encouraging, mobile-friendly summary with three sections:
    1. **Highlights & Impact:** 2-3 sentences celebrating what they've accomplished so far and how close they are to their goals.
    2. **College App Descriptions (150-char limit each):** Rewrite their top activities as crisp, action-verb Common App activity descriptions (strictly under 150 characters each).
    3. **Next Smart Step:** One concrete suggestion for what to focus on next.
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text
