from service.places import get_places_for_province

def build_prompt(user_input: dict) -> str:
    start = user_input["start_date"].strftime("%Y-%m-%d")
    end = user_input["end_date"].strftime("%Y-%m-%d")
    province = user_input["preferred_province"]
    group = user_input["group_type"]
    budget = user_input["budget_amount"]
    budget_type = user_input["budget_type"]
    num_plans = user_input.get("num_plans", 1)

    places_data = get_places_for_province(province)

    context_text = "Use ONLY these places:\n"

    for hotel in places_data["hotels"][:3]:  # จำกัดโรงแรม
        context_text += f"- HOTEL: {hotel['place_name']}\n"

    for place in places_data["attractions"][:8]:  # จำกัด activity
        context_text += f"- PLACE: {place['place_name']}\n"

    return f"""
You are a travel planner.

Return ONLY a valid JSON array matching EXACTLY this JSON format:
[
  {{
    "recommended_hotels": [
      {{ "name": "Hotel Name" }}
    ],
    "daily_itinerary": [
      {{
        "day": 1,
        "activities": [
          {{ "place_name": "Attraction Name" }}
        ]
      }}
    ],
    "daily_budget": [
      {{
        "day": 1,
        "transportation": 0,
        "accommodation": 0,
        "food": 0,
        "others": 0
      }}
    ]
  }}
]
No explanation.
Keep total_places between 6-10.

Budget must equal EXACTLY {budget}.
Total expense breakdown total must equal {budget}.
Daily budget totals must sum to {budget}.

Use only one recommended hotel.

Create {num_plans} plan(s)
Province: {province}
From {start} to {end}
Group: {group}
Budget type: {budget_type}

{context_text}
"""