import uuid

import streamlit as st
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from graph import app


st.set_page_config(
    page_title="Real-World Multi-Agent Travel Planner",
    layout="wide"
)

st.title("Real-World Multi-Agent Travel Planner")


# Session management
with st.sidebar:

    st.subheader("Session")

    user_id = st.text_input("User ID", value="demo_user")

    if "thread_id" not in st.session_state:
        st.session_state.thread_id = (
            f"{user_id}_{uuid.uuid4().hex[:8]}"
        )

    if st.button("New Thread"):

        st.session_state.thread_id = (
            f"{user_id}_{uuid.uuid4().hex[:8]}"
        )

        st.session_state.pop("waiting_for_approval", None)
        st.session_state.pop("latest_result", None)

    st.caption(f"Thread: {st.session_state.thread_id}")


# User input
query = st.text_area(
    "Travel request",
    placeholder="Plan a 7-day Japan trip under Rs. 2 lakh.",
    height=110,
)


config = {
    "configurable": {
        "thread_id": st.session_state.thread_id
    },
    "recursion_limit": 100
}


# Create initial draft
if st.button(
    "Create Draft Plan",
    type="primary",
    disabled=st.session_state.get("waiting_for_approval", False)
):

    if not query.strip():
        st.warning("Enter a travel request first.")

    else:

        # Create a fresh thread for every new travel request
        st.session_state.thread_id = (
            f"{user_id}_{uuid.uuid4().hex[:8]}"
        )

        config["configurable"]["thread_id"] = (
            st.session_state.thread_id
        )

        with st.spinner("Agents are planning..."):

            result = app.invoke(
                {
                    "messages": [HumanMessage(content=query)],
                    "user_id": user_id,
                    "user_query": query,
                    "flight_results": "",
                    "hotel_results": "",
                    "weather_results": "",
                    "budget_results": "",
                    "itinerary": "",
                    "final_response": "",
                    "human_feedback": "",
                    "approval_request": "",
                    "approved": False,
                    "llm_calls": 0,
                    "retry_count": 0,
                    "revision_agents": [],
                    "workflow_status": "planning"
                },
                config=config,
            )

        st.session_state.latest_result = result

        st.session_state.waiting_for_approval = bool(
            result.get("__interrupt__")
        )

        st.rerun()


result = st.session_state.get("latest_result")


# Display agent results
if result:

    retry_count = result.get("retry_count", 0)

    col1, col2, col3 = st.columns(3)

    col1.metric("LLM Calls", result.get("llm_calls", 0))
    col2.metric("Rejections", f"{retry_count}/5")
    col3.metric("Remaining Attempts", max(0, 5 - retry_count))

    st.subheader("Supervisor Plan")

    st.write(result.get("supervisor_reasoning", ""))

    st.write(
        "Selected agents:",
        result.get("selected_agents", [])
    )

    if result.get("revision_agents"):

        st.write(
            "Revision agents:",
            result["revision_agents"]
        )

    col1, col2 = st.columns(2)

    with col1:

        st.subheader("Flight")
        st.markdown(result.get("flight_results", ""))

        st.subheader("Weather")
        st.markdown(result.get("weather_results", ""))

    with col2:

        st.subheader("Hotels")
        st.markdown(result.get("hotel_results", ""))

        st.subheader("Budget")
        st.markdown(result.get("budget_results", ""))


    # Display initial or revised itinerary
    if result.get("workflow_status") != "completed":

        if retry_count > 0:
            st.subheader(f"Revised Itinerary - Revision {retry_count}")
        else:
            st.subheader("Draft Itinerary")

        if result.get("__interrupt__"):

            draft = result["__interrupt__"][0].value.get(
                "draft_itinerary", ""
            )

        else:
            draft = result.get("itinerary", "")

        st.markdown(draft)


# Human approval
if st.session_state.get("waiting_for_approval") and result:

    st.divider()
    st.subheader("Human Approval")

    retry_count = result.get("retry_count", 0)

    st.info(
        f"Remaining rejection attempts: {max(0, 5 - retry_count)}"
    )

    widget_key = f"{st.session_state.thread_id}_{retry_count}"

    approved = st.radio(
        "Approve this draft?",
        ["Yes", "No, revise it"],
        horizontal=True,
        key=f"approval_{widget_key}"
    )

    feedback = st.text_area(
        "Feedback",
        placeholder="Example: Find cheaper hotels.",
        disabled=approved == "Yes",
        key=f"feedback_{widget_key}"
    )

    if st.button("Submit Approval"):

        if approved == "No, revise it" and not feedback.strip():

            st.warning("Please provide feedback for revision.")

        else:

            spinner_message = (
                "Finalizing approved itinerary..."
                if approved == "Yes"
                else "Required agents are revising your plan..."
            )

            with st.spinner(spinner_message):

                final_result = app.invoke(
                    Command(
                        resume={
                            "approved": approved == "Yes",
                            "feedback": (
                                "" if approved == "Yes"
                                else feedback
                            )
                        }
                    ),
                    config=config,
                )

            st.session_state.latest_result = final_result

            # Important: Check if human approval is required again
            st.session_state.waiting_for_approval = bool(
                final_result.get("__interrupt__")
            )

            st.rerun()


# Final workflow status
final_result = st.session_state.get("latest_result")

if final_result:

    status = final_result.get("workflow_status")

    if status == "terminated":

        st.divider()

        st.error(
            "Workflow terminated: Maximum 5 rejections reached. "
            "Please create a new travel request."
        )

    elif status == "completed" and final_result.get("final_response"):

        st.divider()

        st.success("Travel plan approved successfully!")

        st.subheader("Final Travel Plan")

        st.markdown(final_result["final_response"])