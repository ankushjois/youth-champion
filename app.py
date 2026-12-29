import streamlit as st
from models import SignOff
from router_agent import parse_user_input, transcribe_voice_signoff
from pricing_engine import calculate_fair_wage, get_negotiation_tips
from storage import load_activities, save_activity, load_goals

st.set_page_config(page_title="YouthChampion (YC)", layout="centered")

st.title("YouthChampion (YC)")
st.caption("Speak or type what you're doing—volunteering, paid gigs, or activities.")

goals = load_goals()

user_text = st.text_input(
    "What are you up to?",
    placeholder="e.g., Babysitting at Mr. Stephen's for 2 hours for 2 kids, what should I charge?",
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
                    entry.estimated_pay = wage_info["total_pay"]
                    tips = get_negotiation_tips(entry, wage_info, goals)
                    st.session_state["last_wage_card"] = {
                        "title": entry.title,
                        "wage_info": wage_info,
                        "tips": tips,
                    }
                else:
                    st.session_state.pop("last_wage_card", None)

                save_activity(entry)
                st.success(f"Logged **{entry.title}** ({entry.category}) — {entry.hours} hrs")
            except Exception as e:
                st.error(f"Something went wrong: {e}")

# Show Wage Recommendation & Negotiation Tips if a Paid Job was just logged
if "last_wage_card" in st.session_state:
    card = st.session_state["last_wage_card"]
    w = card["wage_info"]
    with st.container(border=True):
        st.subheader(f"💰 Fair Rate for {card['title']}")
        col1, col2 = st.columns(2)
        col1.metric("Recommended Rate", f"${w['hourly_rate']:.2f}/hr")
        col2.metric("Estimated Total", f"${w['total_pay']:.2f}", f"{w['goal_pct']}% of goal")
        st.markdown("**Negotiation Talking Points:**")
        st.markdown(card["tips"])

st.divider()

# Pending Sign-Off Section
activities = list(reversed(load_activities()))
pending = [a for a in activities if a.status == "PENDING_SIGNOFF"]

if pending:
    st.subheader(f"🟡 Pending Adult Sign-Off ({len(pending)})")
    for item in pending:
        with st.container(border=True):
            st.markdown(f"**{item.title}** — {item.organization_or_client} ({item.hours} hrs)")
            with st.expander("✍️ Hand to Adult for Sign-Off"):
                st.caption(
                    f"Please confirm {item.hours} hours for **{item.title}**."
                )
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
                        save_activity(item)
                        st.rerun()

st.subheader("Recent Entries")
if not activities:
    st.caption("No activities logged yet.")
else:
    for item in activities:
        if item.status == "VERIFIED":
            badge = "✅ Verified"
        elif item.status == "PENDING_SIGNOFF":
            badge = "🟡 Pending Sign-Off"
        else:
            badge = "📘 Logged"

        with st.expander(f"{item.title} — {item.organization_or_client} ({item.hours} hrs) | {badge}"):
            st.write(f"**Category:** {item.category}")
            if item.estimated_pay > 0:
                st.write(f"**Estimated Pay:** ${item.estimated_pay:.2f}")
            if item.notes:
                st.write(f"**Notes:** {item.notes}")
            if item.sign_off:
                st.success(f"Signed off by **{item.sign_off.verifier_name}** ({item.sign_off.contact_info})")
                if item.sign_off.voice_note_transcript:
                    st.caption(f"Voice transcript: \"{item.sign_off.voice_note_transcript}\"")
