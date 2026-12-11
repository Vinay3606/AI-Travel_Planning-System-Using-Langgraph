import asyncio
import json
import re
from typing import Any
import math
from langchain_core.messages import AIMessage,HumanMessage,SystemMessage
from langgraph.types import interrupt

from config import get_llm

from mcp_client12 import current_weather, forecast, list_airlines, list_airports, tavily_search


from state import TravelState

llm=get_llm()

def _llm_text(system : str,prompt : str):
    response= llm.invoke([
        SystemMessage(content=system),
        HumanMessage(content=prompt)
    ])
    return response.content

def _json_from_llm(text:str):
    print("\n RAW LLM TEXT\n\n\n\n" )
    print(text)
    print('\n')


    start = text.index('{')
    end = text.rindex('}') + 1

    json_text = text[start:end]
    print("\n===== Extracted JSON ======")
    print(json_text)
    print("=============================\n")

    return json.loads(json_text)



# WITH GUARDRILS

# def supervisor_agent(state: TravelState):
#     query = state["user_query"]
            
#     # INPUT GUARDRAIL
#     guardrail_prompt = f"""
#     Determine whether the following request is a valid travel planning request.

#     Return only JSON in this format:

#     {{
#         "allowed": true,
#         "reason": ""
#     }}

#     User request:
#     {query}
#     """

#     guardrail_raw = _llm_text(
#         "You are an input validation guardrail. Return strict JSON only.",
#         guardrail_prompt,
#     )

#     print("\n========== GUARDRAIL RAW RESPONSE ==========")
#     print(guardrail_raw)
#     print("============================================\n")

#     guardrail_result = _json_from_llm(guardrail_raw)

#     print("\n========== GUARDRAIL PARSED RESPONSE ==========")
#     print(json.dumps(guardrail_result, indent=2))
#     print("================================================\n")

#     if not guardrail_result.get("allowed", False):
#         reason = guardrail_result.get(
#             "reason",
#             "Request rejected by input guardrail."
#         )

#         return {
#             "selected_agents": [],
#             "trip_constraints": {},
#             "supervisor_reasoning": reason,
#             "final_response": reason,
#             "messages": [
#                 AIMessage(content=f"Guardrail blocked request: {reason}")
#             ],
#             "llm_calls": state.get("llm_calls", 0) + 1,
#         }


#     # supervisor logic is starting from here:

#     prompt = f"""
# You are the supervisor of a real-world multi-agent travel planning system.

# Decide which specialist agents are needed for this user request.

# Available agents:

# - flight_agent: MUST select if the request mentions flights, flying,
#   airfare, airlines, airports, routes, departure, arrival,
#   direct flight, layover, overnight flight, or no overnight flights.

# - hotel_agent: MUST select if the request mentions hotels,
#   accommodation, stay, hostel, resort, lodging, or budget hotels.

# - weather_agent: MUST select if weather, climate, season,
#   temperature, rain, forecast, or weather-based packing is requested
#   or clearly useful for the trip.

# - budget_agent: MUST select if budget, affordability, cost,
#   price, spending limit, or budget constraints are mentioned.

# - itinerary_agent: MUST select for trip planning, vacation planning,
#   day-by-day planning, sightseeing, activities, or places to visit.

# IMPORTANT AGENT SELECTION RULES:

# 1. If the user mentions any flight-related requirement,
#    ALWAYS select flight_agent.

# 2. "No overnight flights" is a flight-related requirement.
#    Therefore, ALWAYS select flight_agent when the user mentions
#    no overnight flights or similar flight-time preferences.

# 3. If the user mentions budget hotels or accommodation,
#    ALWAYS select hotel_agent.

# 4. If the user gives a spending limit such as
#    "under 2 lakh", "under ₹2 lakh", "$2000 budget", etc.,
#    ALWAYS select budget_agent.

# 5. For a travel planning request, ALWAYS select itinerary_agent.

# 6. Select only the agents that are actually relevant to the request.

# 7. Do not reject an agent just because the user did not provide
#    complete information. The specialist agent can handle missing
#    details using the available tools and data.

# Return only valid JSON with this schema:

# {{
#   "selected_agents": [],
#   "trip_constraints": {{
#     "destination": "",
#     "origin": "",
#     "duration": "",
#     "budget": "",
#     "travel_style": "",
#     "special_preferences": []
#   }},
#   "reasoning": ""
# }}

# Extract the user's travel constraints accurately.

# User request:
# {query}
# """
 
#     raw = _llm_text(
#         "You route work to specialist agents. Return strict JSON only.",
#         prompt,
#     )

#     print("\n========== RAW LLM RESPONSE ==========")
#     print(raw)
#     print("======================================\n")

#     parsed = _json_from_llm(raw)
   
#     #parsed = json.loads(raw)
    
#     print("\n========== PARSED JSON ==========")
#     print(json.dumps(parsed, indent=2))
#     print("=================================\n")
    
#     '''
#     At first glance they look the same, but they're not:

#     raw → string returned by the LLM
#     parsed → Python dictionary created from that string

#     If you really want to demonstrate the difference, add:

#     print(type(raw))
#     print(type(parsed))
#     Output:

#     <class 'str'>
#     <class 'dict'>
#     Yes, you can get output from a string, but it's much harder and less reliable.
#     '''
    
#     selected = parsed["selected_agents"]    

#     return {
#         "selected_agents": selected,
#         "trip_constraints": parsed["trip_constraints"],
#         "supervisor_reasoning": parsed["reasoning"],
#         "messages": [AIMessage(content="Supervisor created the agent plan.")],
#         "llm_calls": state.get("llm_calls", 0) + 1,
#     }

# Without Guardrilss
def supervisor_agent(state:TravelState):
    query = state['user_query']
    prompt = f'''
You are an supervisor of a real world multiagent travel Planning system.

Decide which specialist agents needed for this user request.

Available agents:
- flight_agent: use when flights, airports, airlines, routes, or airfare guidance are needed
- hotel_agent: use when hotels, stays, neighborhoods, or accommodation are needed
- weather_agent: use when weather, climate, season, packing, or forecast is useful
- budget_agent: use when budget, affordability, cost, or price constraints are mentioned
- itinerary_agent: almost always needed to produce the travel plan

Return only JSON with this schema:
{{
  "selected_agents": ["flight_agent", "hotel_agent", "weather_agent", "budget_agent", "itinerary_agent"],
  "trip_constraints": {{
    "destination": "",
    "origin": "",
    "duration": "",
    "budget": "",
    "travel_style": "",
    "special_preferences": []
  }},
  "reasoning": ""
}}

User request: {query}
''' 

    raw=_llm_text('You route work to specialist agents. Return strict JSON Only',prompt)

    print("\n========= RAW LLM RESPONSE =========")
    print(raw)
    print('========================\n')

    parsed=_json_from_llm(raw)
    print("\n========= PARSED JSON =========")
    print(json.dumps(parsed, indent=2))
    print('========================\n')

    print(type(raw))
    print(type(parsed))


    selected = parsed['selected_agents']

    return {
        "selected_agents": selected,
        "trip_constraints": parsed["trip_constraints"],
        "supervisor_reasoning": parsed["reasoning"],
        "messages": [AIMessage(content="Supervisor created the agent plan.")],
        "llm_calls": state.get("llm_calls", 0) + 1,
    }



def flight_agent(state:TravelState):
    query = state["user_query"]
    constraints = state["trip_constraints"]
    destination = constraints["destination"]

    print("\n========== FLIGHT AGENT INPUT ==========")
    print("Query:", query)
    print("Constraints:", constraints)
    print("========================================\n")

    airports = asyncio.run(list_airports(destination, limit=10))
    airlines = asyncio.run(list_airlines("", limit=10))

    print("\n========== AIRPORT MCP DATA ==========")
    print(airports)
    print("======================================\n")

    print("\n========== AIRLINE MCP DATA ==========")
    print(airlines)
    print("======================================\n")

    prompt = f"""
Create flight guidance for this trip.

User request:
{query}

Trip constraints:
{constraints}

Latest human feedback:
{state.get('human_feedback', '')}

Previous flight results:
{state.get('flight_results', '')}

Airport MCP data:
{str(airports)[:3000]}

Airline MCP data:
{str(airlines)[:3000]}

Include likely departure/arrival airports, relevant airlines,
estimated duration, fare range, peak season warning,
and booking advice.

Apply relevant human feedback when revising flight guidance.
Preserve unaffected flight preferences.
Clearly label estimated fares and unverified flight timings.
"""
    

    result = _llm_text('You are an expert flight planning specialist.',prompt)
     


    return {
        'flight_results' : result,
        'messages' : [
            AIMessage(content="Flight Agent Completed")
        ],
        'llm_calls' : state.get("llm_calls",0) + 1
    } 



def hotel_agent(state: TravelState):
    query = f"""
Find suitable hotels for this trip.

Original request:
{state['user_query']}

Trip constraints:
{state.get('trip_constraints', {})}

Latest human feedback:
{state.get('human_feedback', '')}

Include hotel names, locations and estimated prices.
Apply relevant updated hotel preferences.
"""

     
    print("\n========== HOTEL AGENT INPUT ==========")
    print(query)
    print("=======================================\n")

    result = asyncio.run(tavily_search(query))

    print("\n========== HOTEL SEARCH RESULT ==========")
    print(result)
    print("=========================================\n")


    return {
        "hotel_results": str(result),
        "messages": [AIMessage(content="Hotel Agent Completed")]

    }


def weather_agent(state:TravelState):
    constraints = state['trip_constraints']
    city = constraints['destination']

    print("\n========== WEATHER AGENT INPUT ==========")
    print("City:", city)
    print("=========================================\n")

    weather_data = asyncio.run(current_weather(city))
    forecast_data = asyncio.run(forecast(city))

    print("\n========== CURRENT WEATHER ==========")
    print(weather_data)
    print("=====================================\n")

    print("\n========== WEATHER FORECAST ==========")
    print(forecast_data)
    print("======================================\n")

    result = f"""
Current weather:
{weather_data}

Forecast:
{forecast_data}
"""

    print("\n========== WEATHER AGENT OUTPUT ==========")
    print(result)
    print("==========================================\n")

    return {
        "weather_results": result,
        "messages": [AIMessage(content="Weather agent completed.")],
    }
def extract_user_budget(text):

    pattern = (
        r"(?:₹|rs\.?|inr)\s*(\d[\d,]*(?:\.\d+)?)"
        r"\s*(lakhs?|lacs?|k|thousand)?\b"
    )

    match = re.search(pattern, text, re.IGNORECASE)

    if not match:
        pattern = (
            r"(?:budget(?:\s+of)?|under|within|up to)"
            r"\s*[:=]?\s*(\d[\d,]*(?:\.\d+)?)"
            r"\s*(lakhs?|lacs?|k|thousand)?\b"
        )

        match = re.search(pattern, text, re.IGNORECASE)

    if not match:
        return None

    amount = float(match.group(1).replace(",", ""))
    unit = (match.group(2) or "").lower()

    if unit in ("lakh", "lakhs", "lac", "lacs"):
        amount *= 100000

    elif unit in ("k", "thousand"):
        amount *= 1000

    return amount if math.isfinite(amount) else None
def budget_agent(state: TravelState):

    user_budget = extract_user_budget(
        state.get("user_query", "")
    )

    feedback = state.get("human_feedback", "")

    # Update budget only when feedback explicitly mentions
    # a budget change.
    if re.search(
        r"\b(budget|under|within|up to)\b",
        feedback,
        re.IGNORECASE
    ):
        updated_budget = extract_user_budget(feedback)

        if updated_budget is not None:
            user_budget = updated_budget

    prompt = f"""
    Analyze the estimated travel expenses.

    User request:
    {state['user_query']}

    Fixed user budget in INR:
    {user_budget}

    Trip constraints:
    {state.get('trip_constraints', {})}

    Flight results:
    {state.get('flight_results', '')}

    Hotel results:
    {state.get('hotel_results', '')}

    Latest human feedback:
    {feedback}

    Return ONLY valid JSON:

    {{
        "flights": null,
        "accommodation": null,
        "food": null,
        "transportation": null,
        "activities": null,
        "visa": null
    }}

    Rules:
    - All amounts must be in INR.
    - Estimate expenses for the entire trip.
    - Include return flights when required.
    - Calculate accommodation for all required nights.
    - Consider the latest human feedback.
    - Return one numeric value or null per field.
    - Never return lists, dictionaries or price ranges.
    - Do not calculate the total.
    - Do not return or modify the user budget.
    - Do not reduce realistic costs artificially
      just to satisfy the user budget.
    - Use null for unavailable expenses.
    - Use zero only when an expense is known
      to be unnecessary.
    - Do not assume visa costs are zero.
    """

    try:
       
        json_llm = llm.bind(format="json")

        response = json_llm.invoke([
    SystemMessage(
        content="You are a travel budget analyst. Return only a valid JSON object."
    ),
    HumanMessage(content=prompt)
])

        raw = response.content

        print("Budget Raw Response:", raw)

        data = json.loads(raw)

        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")

        categories = [
            "flights",
            "accommodation",
            "food",
            "transportation",
            "activities",
            "visa"
        ]

        total = 0
        missing = []
        lines = []

        for category in categories:

            cost = data.get(category)

            if cost is None or isinstance(
                cost, (list, dict, bool)
            ):
                missing.append(category)
                lines.append(
                    f"- {category.title()}: Unknown"
                )
                continue

            try:
                cost = float(cost)

                if not math.isfinite(cost) or cost < 0:
                    raise ValueError("Invalid cost")

            except (ValueError, TypeError, OverflowError):
                missing.append(category)
                lines.append(
                    f"- {category.title()}: Unknown"
                )
                continue

            total += cost

            lines.append(
                f"- {category.title()}: ₹{cost:,.0f}"
            )

        if user_budget is None:
            status = "Budget not specified"

        elif total > user_budget:
            status = "Over Budget"

        elif missing:
            status = "Incomplete Estimate"

        else:
            status = "Within Estimated Budget"

        result = "### Estimated Trip Expenses\n\n"

        result += "\n".join(lines)

        result += (
            f"\n\n**Total Known Cost:** ₹{total:,.0f}"
        )

        if user_budget is not None:

            remaining = user_budget - total

            result += (
                f"\n\n**User Budget:** ₹{user_budget:,.0f}"
            )

            if remaining < 0:
                result += (
                    f"\n\n**Budget Exceeded By:** "
                    f"₹{abs(remaining):,.0f}"
                )
            else:
                result += (
                    f"\n\n**Remaining Known Budget:** "
                    f"₹{remaining:,.0f}"
                )

        result += f"\n\n**Status:** {status}"

        if missing:
            result += (
                "\n\nMissing estimates: "
                + ", ".join(missing)
            )

            result += (
                "\n\nFinal trip cost may be higher "
                "because some expenses are unavailable."
            )

        result += (
            "\n\n*Prices are estimates, "
            "not confirmed booking prices.*"
        )

    except Exception as e:

        result = f"Budget calculation failed: {str(e)}"

    return {
        "budget_results": result,
        "messages": [
            AIMessage(
                content="Budget agent completed."
            )
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def itinerary_agent(state: TravelState):

    prompt = f"""
    Create a detailed day-by-day travel itinerary.

    User request:
    {state['user_query']}

    Trip constraints:
    {state.get('trip_constraints', {})}

    Flight results:
    {state.get('flight_results', '')}

    Hotel results:
    {state.get('hotel_results', '')}

    Weather results:
    {state.get('weather_results', '')}

    Budget results:
    {state.get('budget_results', '')}

    Previous itinerary:
    {state.get('itinerary', '')}

    Latest human feedback:
    {state.get('human_feedback', '')}

    Follow these rules strictly:

    1. Create an itinerary for the exact number of requested days.
    2. Include morning, afternoon and evening activities for each day.
    3. Include arrival and hotel check-in on the first day.
    4. Include checkout and departure on the last day.
    5. Consider weather conditions when planning activities.
    6. Follow the budget assessment and do not change its calculations.
    7. If the budget is exceeded, suggest affordable alternatives.
    8. Apply the latest human feedback when revising the itinerary.
    9. Preserve previous plans that are not affected by feedback.
    10. Do not invent confirmed flight timings, hotel prices or weather.
    11. Clearly mention unavailable information.
    12. Do not generate a Budget Summary section.
    13. Do not calculate or modify any budget amounts.
    14. Do not invent flight or hotel prices.
    15. The budget summary will be appended separately by Python.
    16. If the budget estimate is incomplete or unavailable,
        do not claim the trip is within budget.

    Output format:

    # Trip Overview

    ## Day 1
    - Morning:
    - Afternoon:
    - Evening:

    Continue for all requested days.

    ## Flight and Accommodation Summary

    ## Weather and Packing Suggestions

    ## Important Travel Tips

    Produce a practical draft itinerary for human approval.
    """

    result = _llm_text(
        "You are an expert travel itinerary planner.",
        prompt
    )

    # Append actual budget calculated by Budget Agent
    # Remove duplicate budget section if generated by LLM
    result = re.split(
    r"(?im)^\s*(?:#{1,6}\s*|\*{1,2})?"
    r"Budget Summary\b[^\n]*",
    result,
    maxsplit=1
)[0].strip()

    result += "\n\n## Budget Summary\n\n"
    result += state.get("budget_results") or "Budget estimate unavailable."

    approval_request = f"""
    Please review this draft travel plan.

    {result}

    Reply with approval or feedback.
    """

    return {
        "itinerary": result,
        "approval_request": approval_request,
        "workflow_status": "pending_approval",
        "messages": [
            AIMessage(
                content="Draft itinerary created for human review."
            )
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }
def human_approval_agent(state: TravelState):

    retry_count = state.get("retry_count", 0)

    feedback = interrupt({
        "question": "Do you approve this itinerary?",
        "draft_itinerary": state.get("itinerary", ""),
        "approval_request": state.get("approval_request", ""),
        "retry_count": retry_count,
        "remaining_attempts": max(0, 5 - retry_count),
        "expected_response": {
            "approved": True,
            "feedback": "Optional feedback for revision"
        }
    })

    approved = feedback["approved"]
    human_feedback = feedback.get("feedback", "")

    if approved:
        status = "approved"

    else:
        retry_count += 1

        if retry_count >= 5:
            status = "terminated"
        else:
            status = "rejected"

    return {
        "approved": approved,
        "human_feedback": human_feedback,
        "retry_count": retry_count,
        "workflow_status": status,
        "messages": [
            AIMessage(content=f"Human approval status: {status}")
        ]
    }

def feedback_router_agent(state: TravelState):

    prompt = f"""
    Analyze the human feedback and identify which agents
    need to revise their results.

    Original user request:
    {state['user_query']}

    Current itinerary:
    {state.get('itinerary', '')}

    Human feedback:
    {state.get('human_feedback', '')}

    Available agents:
    - flight_agent: flight, airline, timing, airport changes
    - hotel_agent: hotel, accommodation, location changes
    - weather_agent: weather and forecast changes
    - budget_agent: budget and expense changes
    - itinerary_agent: activities and sightseeing changes

    Select only the agents directly affected by the feedback.
    Select multiple agents if necessary.

    Return ONLY valid JSON:

    {{
        "revision_agents": ["hotel_agent"],
        "reasoning": "Reason for selecting the agents"
    }}
    """

    try:
        raw = _llm_text(
            "You are a feedback routing specialist. Return strict JSON.",
            prompt
        )

        parsed = _json_from_llm(raw)

        selected = parsed.get("revision_agents", [])

        valid_agents = [
            "flight_agent",
            "hotel_agent",
            "weather_agent",
            "budget_agent",
            "itinerary_agent"
        ]

        selected = [
            agent for agent in valid_agents
            if agent in selected
        ]

        # Recalculate budget if flights or hotels change
        if "flight_agent" in selected or "hotel_agent" in selected:
            if "budget_agent" not in selected:
                selected.append("budget_agent")

        # Always regenerate itinerary
        if "itinerary_agent" not in selected:
            selected.append("itinerary_agent")

        # Maintain correct execution order
        selected = [
            agent for agent in valid_agents
            if agent in selected
        ]

    except Exception as e:
        print("Feedback routing error:", e)
        selected = ["itinerary_agent"]

    print("Revision agents:", selected)

    return {
        "revision_agents": selected,
        "workflow_status": "revising",
        "messages": [
            AIMessage(content=f"Selected revision agents: {selected}")
        ],
        "llm_calls": state.get("llm_calls", 0) + 1
    }

def final_response_agent(state: TravelState):

    if not state.get("approved", False):
        return {
            "final_response": ""
        }

    result = state.get("itinerary", "")

    return {
        "final_response": result,
        "workflow_status": "completed",
        "messages": [AIMessage(content=result)]
    }