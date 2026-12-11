from typing import Annotated, Any, TypedDict
import operator
from langchain_core.messages import AnyMessage


class TravelState(TypedDict):

    messages:Annotated[list[AnyMessage],operator.add]
    user_id: str
    user_query: str

    trip_constraints: dict[str,Any]
    selected_agents:list[str]
    supervisor_reasoning : str


    flight_results: str
    hotel_results: str
    weather_results : str
    budget_results : str
    itinerary: str

    approval_request : str
    human_feedback:str
    approved : bool

    final_response:str
    llm_calls:int

    retry_count: int
    revision_agents: list[str]
    workflow_status: str
