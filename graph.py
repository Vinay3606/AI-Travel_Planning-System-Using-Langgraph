import psycopg

from psycopg.rows import dict_row
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.memory import InMemorySaver

from agent import (
    supervisor_agent,
    flight_agent,
    hotel_agent,
    weather_agent,
    budget_agent,
    itinerary_agent,
    human_approval_agent,
    feedback_router_agent,
    final_response_agent
)

from config import DATABASE_URL
from state import TravelState


AGENT_ORDER = [
    "flight_agent",
    "hotel_agent",
    "weather_agent",
    "budget_agent",
    "itinerary_agent"
]

ROUTE_MAP = {
    agent: agent for agent in AGENT_ORDER
}


def _selected_agents(state: TravelState):

    selected = (
        state.get("revision_agents")
        or state.get("selected_agents")
        or []
    )

    return [
        agent for agent in AGENT_ORDER
        if agent in selected
    ]


def route_from_supervisor(state: TravelState):

    selected = _selected_agents(state)

    return selected[0] if selected else "itinerary_agent"


def route_after_agent(current_agent: str):

    def route(state: TravelState):

        selected = _selected_agents(state)

        current_index = AGENT_ORDER.index(current_agent)

        for next_agent in AGENT_ORDER[current_index + 1:]:

            if next_agent in selected:
                return next_agent

        return "itinerary_agent"

    return route


# Route based on human approval
def route_after_approval(state: TravelState):

    if state.get("approved", False):
        return "final_response"

    if state.get("retry_count", 0) >= 5:
        return END

    return "feedback_router"


# Route to the required revision agent
def route_after_feedback(state: TravelState):

    selected = state.get("revision_agents", [])

    return selected[0] if selected else "itinerary_agent"


def build_graph():

    graph = StateGraph(TravelState)

    # Add nodes
    graph.add_node("supervisor", supervisor_agent)
    graph.add_node("flight_agent", flight_agent)
    graph.add_node("hotel_agent", hotel_agent)
    graph.add_node("weather_agent", weather_agent)
    graph.add_node("budget_agent", budget_agent)
    graph.add_node("itinerary_agent", itinerary_agent)
    graph.add_node("human_approval", human_approval_agent)
    graph.add_node("feedback_router", feedback_router_agent)
    graph.add_node("final_response", final_response_agent)

    # Initial routing
    graph.add_edge(START, "supervisor")

    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        ROUTE_MAP
    )

    # Specialist agent routing
    for agent in AGENT_ORDER[:-1]:

        graph.add_conditional_edges(
            agent,
            route_after_agent(agent),
            ROUTE_MAP
        )

    # Human approval
    graph.add_edge(
        "itinerary_agent",
        "human_approval"
    )

    graph.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {
            "final_response": "final_response",
            "feedback_router": "feedback_router",
            END: END
        }
    )

    # Feedback routing
    graph.add_conditional_edges(
        "feedback_router",
        route_after_feedback,
        ROUTE_MAP
    )

    graph.add_edge("final_response", END)

    # PostgreSQL checkpointing
    if DATABASE_URL:

        conn = psycopg.connect(
            DATABASE_URL,
            autocommit=True,
            prepare_threshold=0,
            row_factory=dict_row
        )

        checkpointer = PostgresSaver(conn)
        checkpointer.setup()

    else:
        checkpointer = InMemorySaver()

    return graph.compile(checkpointer=checkpointer)


app = build_graph()