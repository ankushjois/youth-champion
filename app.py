import re
import os
import csv
import io
import streamlit as st
from models import SignOff, UserGoals
from router_agent import parse_user_input, transcribe_voice_signoff
from pricing_engine import calculate_fair_wage, get_negotiation_tips, save_custom_rate
from summary_agent import generate_portfolio_summary
from storage import (
    load_activities,
    save_activity,
    clear_activities,
    load_goals,
    save_goals,
)

st.set_page_config(page_title="YouthChampion (YC)", layout="centered")

# Mobile polish: tighten top padding so the app feels native on phones
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("YouthChampion (YC)")
_raw_user = st.query_params.get("user", "guest")
current_user = re.sub(r"[^a-zA-Z0-9_-]", "", str(_raw_user).strip().lower()) or "guest"
st.caption(f"👤 Active profile: **{current_user}**")



goals = load_goals(current_user)
activities = list(reversed(load_activities(current_user)))

tab_home, tab_log, tab_goals, tab_summary = st.tabs(
    ["🏠 Home", "📋 Log", "🎯 Goals", "✨ Summary"]
)

# ---------------- TAB 1: HOME ----------------
with tab_home:
    st.caption("Speak or type what you're doing—volunteering, paid gigs, or activities.")

    user_text = st.text_input(
        "What are you up to?",
        placeholder="e.g., Baking 24 cupcakes for a neighbor, spent $12, took 3 hours",
    )
    audio_clip = st.audio_input("Or record a quick voice note")

    if st.button("Log Activity", type="primary", use_container_width=True):
        if not user_text and not audio_clip:
            st.warning("Type something or record a voice note first.")
        else:
            with st.spinner("Working on it..."):
                try:
                    audio_bytes = audio_clip.read() if audio_clip else None
                    entry = parse_user_input(text=user_text or None, audio_bytes=audio_bytes)

                    if entry.category == "PAID_JOB":
                        wage_info = calculate_fair_wage(entry, goals)
                        entry.estimated_pay = wage_info["net_profit"]
                        tips = get_negotiation_tips(entry, wage_info, goals)
                        st.session_state["last_wage_card"] = {
                            "title": entry.title,
                            "sub_category": entry.sub_category,
                            "wage_info": wage_info,
                            "tips": tips,
                        }
                    else:
                        st.session_state.pop("last_wage_card", None)

                    save_activity(entry, current_user)
                    st.success(f"Logged **{entry.title}** ({entry.sub_category}) — {entry.hours} hrs")
                    st.rerun()
                except Exception as e:
                    st.error(f"Something went wrong: {e}")

    if "last_wage_card" in st.session_state:
        card = st.session_state["last_wage_card"]
        w = card["wage_info"]
        unit_label = {"HOURLY": "/hr", "FLAT_RATE": "/job", "PER_ITEM": "/item"}.get(
            w["pricing_model"], ""
        )
        with st.container(border=True):
            st.subheader(f"💰 Fair Rate for {card['title']}")
            st.caption(f"Source: {w['tier_used']} | Model: {w['pricing_model']}")
            col1, col2 = st.columns(2)
            col1.metric("Suggested Rate", f"${w['unit_rate']:.2f}{unit_label}")
            col2.metric("Net Profit", f"${w['net_profit']:.2f}", f"{w['goal_pct']}% of goal")
            st.caption(
                f"True Hourly Rate: **${w['true_hourly_rate']:.2f}/hr**"
                + (
                    f" (Gross ${w['gross_pay']:.2f} minus ${w['material_cost']:.2f} supplies)"
                    if w["material_cost"] > 0
                    else ""
                )
            )

            st.markdown("**Negotiation Talking Points:**")
            st.markdown(card["tips"])

            with st.expander("⚙️ Adjust & Remember My Rate"):
                custom_r = st.number_input(
                    f"My preferred rate for {card['sub_category']} (${unit_label})",
                    min_value=1.0,
                    value=float(w["unit_rate"]),
                    step=1.0,
                )
                if st.button("Save as My Default Rate", use_container_width=True):
                    save_custom_rate(card["sub_category"], custom_r, w["pricing_model"])
                    st.success(f"Saved ${custom_r:.2f}{unit_label} for {card['sub_category']}!")

    pending = [a for a in activities if a.status == "PENDING_SIGNOFF"]
    if pending:
        st.divider()
        st.subheader(f"🟡 Pending Adult Sign-Off ({len(pending)})")
        for item in pending:
            with st.container(border=True):
                st.markdown(f"**{item.title}** ({item.sub_category}) — {item.organization_or_client} ({item.hours} hrs)")
                with st.expander("✍️ Hand to Adult for Sign-Off"):
                    st.caption(f"Please confirm {item.hours} hours for **{item.title}**.")
                    v_name = st.text_input("Adult's Full Name", key=f"name_{item.id}")
                    v_contact = st.text_input("Phone Number or Email", key=f"contact_{item.id}")
                    v_audio = st.audio_input("Or record a 5-second voice sign-off", key=f"voice_{item.id}")

                    if st.button("Confirm & Verify", key=f"verify_{item.id}", type="primary", use_container_width=True):
                        if not v_name and not v_audio:
                            st.warning("Enter your name + contact info, or record a quick voice confirmation.")
                        else:
                            transcript = None
                            if v_audio:
                                with st.spinner("Transcribing voice sign-off..."):
                                    transcript = transcribe_voice_signoff(v_audio.read())

                            item.sign_off = SignOff(
                                verifier_name=v_name or "Verified by Voice",
                                contact_info=v_contact or "Voice Confirmation",
                                voice_note_transcript=transcript,
                            )
                            item.status = "VERIFIED"
                            save_activity(item, current_user)
                            st.rerun()

    if activities:
        st.divider()
        with st.expander("🗑️ Clear Activity Log"):
            st.warning("This will permanently delete all logged activities.")
            if st.button("Confirm Clear All Entries", use_container_width=True):
                clear_activities(current_user)
                st.session_state.pop("last_wage_card", None)
                st.session_state.pop("yc_summary", None)
                st.rerun()

# ---------------- TAB 2: ACTIVITY LOG ----------------
with tab_log:
    st.subheader("Your Activity & Service Record")

    total_hrs = sum(a.hours for a in activities)
    total_pay = sum(a.estimated_pay for a in activities)
    verified_cnt = sum(1 for a in activities if a.status == "VERIFIED")

    c1, c2 = st.columns(2)
    c1.metric("Total Hours", f"{total_hrs:.1f}", f"{verified_cnt} verified")
    c2.metric("Net Earned", f"${total_pay:.2f}")

    category_filter = st.selectbox(
        "Filter by category",
        ["ALL", "VOLUNTEER", "PAID_JOB", "ACTIVITY"],
    )
    filtered = (
        activities
        if category_filter == "ALL"
        else [a for a in activities if a.category == category_filter]
    )

    if not filtered:
        st.caption("No matching activities yet.")
    else:
        for item in filtered:
            if item.status == "VERIFIED":
                badge = "✅ Verified"
            elif item.status == "PENDING_SIGNOFF":
                badge = "🟡 Pending Sign-Off"
            else:
                badge = "📘 Logged"

            with st.expander(f"{item.title} [{item.sub_category}] — {item.hours} hrs | {badge}"):
                st.write(f"**Category:** {item.category} | **Org/Client:** {item.organization_or_client}")
                st.write(f"**Date Logged:** {item.created_at.strftime('%b %d, %Y')}")
                if item.role:
                    st.write(f"**Role:** {item.role}")
                if item.achievement:
                    st.write(f"**Achievement:** 🏆 {item.achievement}")
                if item.estimated_pay > 0:
                    st.write(f"**Net Profit:** ${item.estimated_pay:.2f} (Supplies: ${item.material_cost:.2f})")
                if item.notes:
                    st.write(f"**Notes:** {item.notes}")
                if item.sign_off:
                    st.success(f"Signed off by **{item.sign_off.verifier_name}** ({item.sign_off.contact_info})")
                    if item.sign_off.voice_note_transcript:
                        st.caption(f"Voice transcript: \"{item.sign_off.voice_note_transcript}\"")

        csv_buffer = io.StringIO()
        writer = csv.writer(csv_buffer)
        writer.writerow(["Date", "Category", "Sub-Category", "Title", "Org/Client", "Role", "Achievement", "Hours", "Net Pay ($)", "Status", "Verified By"])
        for a in activities:
            writer.writerow([
                a.created_at.strftime("%Y-%m-%d"),
                a.category,
                a.sub_category,
                a.title,
                a.organization_or_client,
                a.role,
                a.achievement,
                a.hours,
                f"{a.estimated_pay:.2f}",
                a.status,
                a.sign_off.verifier_name if a.sign_off else "",
            ])
        st.download_button(
            "⬇️ Export Record (CSV)",
            data=csv_buffer.getvalue(),
            file_name="youthchampion_record.csv",
            mime="text/csv",
            use_container_width=True,
        )

# ---------------- TAB 3: GOALS ----------------
with tab_goals:
    st.subheader("Financial & Volunteering Goals")

    vol_hours = sum(a.hours for a in activities if a.category == "VOLUNTEER")
    earned_dollars = sum(a.estimated_pay for a in activities if a.category == "PAID_JOB")

    vol_ratio = min(1.0, vol_hours / goals.volunteer_hours_goal) if goals.volunteer_hours_goal > 0 else 0.0
    pay_ratio = min(1.0, earned_dollars / goals.savings_goal_dollars) if goals.savings_goal_dollars > 0 else 0.0

    with st.container(border=True):
        st.markdown(f"**Volunteer Hours:** {vol_hours:.1f} / {goals.volunteer_hours_goal:.0f} hrs ({vol_ratio * 100:.0f}%)")
        st.progress(vol_ratio)
        st.markdown(f"**Savings Goal:** ${earned_dollars:.2f} / ${goals.savings_goal_dollars:.0f} ({pay_ratio * 100:.0f}%)")
        st.progress(pay_ratio)

    with st.form("goals_form"):
        new_savings = st.number_input(
            "Financial Savings Goal ($)",
            min_value=0.0,
            value=float(goals.savings_goal_dollars),
            step=50.0,
        )
        new_vol = st.number_input(
            "Volunteer Hours Goal",
            min_value=0.0,
            value=float(goals.volunteer_hours_goal),
            step=5.0,
        )
        new_zip = st.text_input("ZIP Code (for local gig pricing)", value=goals.zip_code)

        if st.form_submit_button("Save Goals", type="primary", use_container_width=True):
            save_goals(
                UserGoals(
                    savings_goal_dollars=new_savings,
                    volunteer_hours_goal=new_vol,
                    zip_code=new_zip.strip() or "55344",
                )
            )
            st.success("Goals updated!")
            st.rerun()

# ---------------- TAB 4: SUMMARY ----------------
with tab_summary:
    st.subheader("Your YouthChampion Summary")
    st.caption("Generate a high-level overview and college-app-ready descriptions from your log.")

    if st.button("✨ Generate AI Summary", type="primary", use_container_width=True):
        with st.spinner("Building your portfolio summary..."):
            try:
                summary_md = generate_portfolio_summary(activities, goals)
                st.session_state["yc_summary"] = summary_md
            except Exception as e:
                st.error(f"Could not generate summary: {e}")

    if "yc_summary" in st.session_state:
        with st.container(border=True):
            st.markdown(st.session_state["yc_summary"])
