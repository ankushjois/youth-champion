import os
import json
import re
from pathlib import Path
from typing import Literal
from pydantic import BaseModel
from google import genai
from google.genai import types
from models import ActivityEntry, UserGoals

CUSTOM_RATES_FILE = Path("data/custom_rates.json")

# Tier 2: Built-in base rates for common teen gigs
BUILTIN_RATES: dict[str, tuple[float, str]] = {
    "babysit": (16.0, "HOURLY"),
    "tutor": (22.0, "HOURLY"),
    "lawn": (35.0, "FLAT_RATE"),
    "mow": (35.0, "FLAT_RATE"),
    "snow": (30.0, "FLAT_RATE"),
    "pet": (15.0, "HOURLY"),
    "dog": (15.0, "HOURLY"),
    "referee": (25.0, "FLAT_RATE"),
    "tech": (20.0, "HOURLY"),
    "music": (25.0, "HOURLY"),
    "piano": (25.0, "HOURLY"),
    "photo": (40.0, "FLAT_RATE"),
    "car wash": (20.0, "FLAT_RATE"),
    "bak": (3.0, "PER_ITEM"),
    "craft": (8.0, "PER_ITEM"),
}


class RateBenchmark(BaseModel):
    base_rate: float
    complexity_mult: float = 1.0
    pricing_model: Literal["HOURLY", "FLAT_RATE", "PER_ITEM"] = "HOURLY"


def load_custom_rates() -> dict[str, dict]:
    if not CUSTOM_RATES_FILE.exists():
        return {}
    return json.loads(CUSTOM_RATES_FILE.read_text(encoding="utf-8"))


def save_custom_rate(sub_category: str, rate: float, pricing_model: str) -> None:
    CUSTOM_RATES_FILE.parent.mkdir(exist_ok=True)
    rates = load_custom_rates()
    rates[sub_category.lower().strip()] = {
        "rate": rate,
        "pricing_model": pricing_model,
    }
    CUSTOM_RATES_FILE.write_text(json.dumps(rates, indent=2), encoding="utf-8")


def _ai_benchmark_rate(entry: ActivityEntry) -> RateBenchmark:
    """Tier 3 fallback: Ask Gemini for a fair market base rate for unusual jobs."""
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    prompt = f"""
    Estimate a reasonable US market base rate for a teen doing this job:
    Title: {entry.title} ({entry.sub_category})
    Pricing model: {entry.pricing_model} | Hours: {entry.hours} | Quantity: {entry.quantity}
    Notes: {entry.notes} | Details: {entry.extra_details}
    Return base_rate (in USD per unit), complexity_mult (1.0 to 1.5), and pricing_model.
    """
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=RateBenchmark,
        ),
    )
    return RateBenchmark.model_validate_json(response.text)


def calculate_fair_wage(entry: ActivityEntry, goals: UserGoals) -> dict:
    """3-Tier rate lookup + 100% deterministic Python profit math."""
    text = f"{entry.sub_category} {entry.title} {entry.notes}".lower()
    sub_key = entry.sub_category.lower().strip()

    custom_rates = load_custom_rates()
    tier_used = ""
    complexity_mult = 1.0
    pricing_model = entry.pricing_model if entry.pricing_model != "NONE" else "HOURLY"

    # Tier 1: User's saved custom rate
    if sub_key in custom_rates:
        base_rate = float(custom_rates[sub_key]["rate"])
        pricing_model = custom_rates[sub_key]["pricing_model"]
        tier_used = "Your Saved Rate"
    else:
        # Tier 2: Built-in rate table
        matched = None
        for keyword, (rate, model) in BUILTIN_RATES.items():
            if keyword in text:
                matched = (rate, model)
                break

        if matched:
            base_rate, default_model = matched
            if entry.pricing_model == "NONE":
                pricing_model = default_model
            tier_used = "Standard Teen Rate Table"
        else:
            # Tier 3: AI market benchmark fallback
            bench = _ai_benchmark_rate(entry)
            base_rate = bench.base_rate
            complexity_mult = bench.complexity_mult
            pricing_model = bench.pricing_model
            tier_used = "AI Market Benchmark"

    # Extra-kid adjustment for babysitting
    num_kids = int(entry.extra_details.get("num_kids", 1)) if str(entry.extra_details.get("num_kids", "")).isdigit() else 1
    if num_kids == 1:
        kid_match = re.search(r"(\d+)\s*(?:kid|kids|child|children)", text)
        if kid_match:
            num_kids = int(kid_match.group(1))
    if ("babysit" in text or "kid" in text) and pricing_model == "HOURLY" and num_kids > 1:
        base_rate += (num_kids - 1) * 2.50

    # Regional cost-of-living multiplier by ZIP prefix
    zip_prefix = goals.zip_code[:2]
    if zip_prefix in ("10", "94", "90", "02", "98"):
        geo_mult = 1.25
    elif zip_prefix in ("55", "60", "75", "30"):
        geo_mult = 1.05
    else:
        geo_mult = 1.00

    # Deterministic Python math
    qty = entry.hours if pricing_model == "HOURLY" else max(1.0, entry.quantity)
    unit_rate = round(base_rate * complexity_mult * geo_mult, 2)
    gross_pay = round(unit_rate * qty, 2)
    net_profit = round(gross_pay - entry.material_cost, 2)
    true_hourly = round(net_profit / entry.hours, 2) if entry.hours > 0 else 0.0
    goal_pct = (
        round((net_profit / goals.savings_goal_dollars) * 100, 1)
        if goals.savings_goal_dollars > 0
        else 0.0
    )

    return {
        "unit_rate": unit_rate,
        "pricing_model": pricing_model,
        "gross_pay": gross_pay,
        "material_cost": entry.material_cost,
        "net_profit": net_profit,
        "true_hourly_rate": true_hourly,
        "goal_pct": goal_pct,
        "tier_used": tier_used,
    }


def get_negotiation_tips(entry: ActivityEntry, wage_info: dict, goals: UserGoals) -> str:
    """Uses Gemini to turn Python-calculated rates into polite talking points."""
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    unit_label = {"HOURLY": "/hr", "FLAT_RATE": "/job", "PER_ITEM": "/item"}.get(
        wage_info["pricing_model"], ""
    )
    prompt = f"""
    A teenager is doing this paid job: {entry.title} ({entry.sub_category}) for {entry.organization_or_client}.
    Hours: {entry.hours} | Supplies/Materials: ${wage_info['material_cost']:.2f}
    Recommended fair rate (already calculated): ${wage_info['unit_rate']:.2f}{unit_label} (${wage_info['gross_pay']:.2f} total, ${wage_info['net_profit']:.2f} net profit, true hourly rate ${wage_info['true_hourly_rate']:.2f}/hr).
    This job covers {wage_info['goal_pct']}% of their ${goals.savings_goal_dollars:.0f} savings goal.

    Give 3 short, friendly, respectful talking points the teen can use to quote or negotiate this rate. Keep it concise and mobile-friendly.
    """
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text
