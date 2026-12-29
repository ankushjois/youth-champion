import re
from google import genai
from models import ActivityEntry, UserGoals


def calculate_fair_wage(entry: ActivityEntry, goals: UserGoals) -> dict:
    """Deterministic Python math for fair teen gig pricing."""
    text = f"{entry.title} {entry.notes}".lower()

    # 1. Base rate by service type
    if "tutor" in text:
        base_rate = 22.0
    elif any(w in text for w in ("lawn", "mow", "yard", "snow")):
        base_rate = 20.0
    elif any(w in text for w in ("babysit", "kid", "child")):
        base_rate = 16.0
    elif any(w in text for w in ("pet", "dog", "cat")):
        base_rate = 15.0
    else:
        base_rate = 16.0

    # 2. Extra workload adjustment (e.g., multiple kids)
    kid_match = re.search(r"(\d+)\s*(?:kid|kids|child|children)", text)
    num_kids = int(kid_match.group(1)) if kid_match else 1
    extra_kid_pay = max(0, num_kids - 1) * 2.50 if "babysit" in text or kid_match else 0.0

    # 3. Simple regional cost-of-living multiplier by ZIP prefix
    zip_prefix = goals.zip_code[:2]
    if zip_prefix in ("10", "94", "90", "02", "98"):  # High-cost coastal metros
        geo_mult = 1.25
    elif zip_prefix in ("55", "60", "75", "30"):      # Mid-to-large metro areas
        geo_mult = 1.05
    else:
        geo_mult = 1.00

    hourly_rate = round((base_rate + extra_kid_pay) * geo_mult, 2)
    total_pay = round(hourly_rate * entry.hours, 2)
    goal_pct = (
        round((total_pay / goals.savings_goal_dollars) * 100, 1)
        if goals.savings_goal_dollars > 0
        else 0.0
    )

    return {
        "hourly_rate": hourly_rate,
        "total_pay": total_pay,
        "num_kids": num_kids,
        "goal_pct": goal_pct,
    }


def get_negotiation_tips(entry: ActivityEntry, wage_info: dict, goals: UserGoals) -> str:
    """Uses Gemini to turn Python-calculated rates into polite talking points."""
    client = genai.Client()
    prompt = f"""
    A teenager is doing this paid job: {entry.title} for {entry.organization_or_client} ({entry.hours} hours).
    Details: {entry.notes}
    Recommended fair rate (already calculated): ${wage_info['hourly_rate']}/hr (${wage_info['total_pay']} total).
    This single job covers {wage_info['goal_pct']}% of their ${goals.savings_goal_dollars:.0f} savings goal.

    Give 3 short, friendly, respectful talking points the teen can use if they need to quote or negotiate this rate with the adult client. Keep it concise and mobile-friendly.
    """
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text
