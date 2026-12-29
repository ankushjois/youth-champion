import streamlit as st
from router_agent import parse_user_input
from storage import load_activities, save_activity

st.set_page_config(page_title="YouthChampion (YC)", layout="centered")

st.title("YouthChampion (YC)")
st.caption("Speak or type what you're doing—volunteering, paid gigs, or activities.")

user_text = st.text_input(
    "What are you up to?",
    placeholder="e.g., Volunteering at PROP for 2 hours",
)
audio_clip = st.audio_input("Or record a quick voice note")

if st.button("Log Activity", type="primary", use_container_width=True):
    if not user_text and not audio_clip:
        st.warning("Type something or record a voice note first.")
    else:
        with st.spinner("Understanding your activity..."):
            try:
                audio_bytes = audio_clip.read() if audio_clip else None
                entry = parse_user_input(text=user_text or None, audio_bytes=audio_bytes)
                save_activity(entry)
                st.success(
                    f"Logged **{entry.title}** ({entry.category}) — {entry.hours} hrs"
                )
                if entry.status == "PENDING_SIGNOFF":
                    st.info("Status: Pending adult sign-off.")
            except Exception as e:
                st.error(f"Something went wrong: {e}")

st.divider()
st.subheader("Recent Entries")

activities = list(reversed(load_activities()))
if not activities:
    st.caption("No activities logged yet.")
else:
    for item in activities:
        badge = "🟡 Pending Sign-Off" if item.status == "PENDING_SIGNOFF" else "✅ Logged"
        with st.expander(f"{item.title} — {item.organization_or_client} ({item.hours} hrs)"):
            st.write(f"**Category:** {item.category} | **Status:** {badge}")
            if item.notes:
                st.write(f"**Notes:** {item.notes}")
