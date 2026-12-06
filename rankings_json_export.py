"""Build and write a portable national rankings JSON file."""

import json
from datetime import date, datetime


def _iso_event_date(value):
    if not isinstance(value, str):
        raise ValueError("Website rankings require a valid event end date.")

    try:
        parsed_date = datetime.strptime(value, "%d/%m/%Y").date()
        if parsed_date.strftime("%d/%m/%Y") == value:
            return parsed_date.isoformat()
    except ValueError:
        pass

    try:
        parsed_date = date.fromisoformat(value)
        if parsed_date.isoformat() == value:
            return parsed_date.isoformat()
    except ValueError:
        pass

    raise ValueError("Website rankings require a valid event end date.")


def build_rankings_json_document(
    ranking,
    rank_positions,
    recent_events,
    score_breakdowns,
    period_start,
    period_end,
    generated_at=None
):
    """Validate current rankings and build a versioned JSON document."""

    if not ranking:
        raise ValueError("There are no current rankings to publish.")
    if not recent_events:
        raise ValueError("At least one recent event is required to publish rankings.")
    if not isinstance(period_start, date) or not isinstance(period_end, date):
        raise ValueError("The ranking period is invalid.")

    events = []
    event_names = set()
    for event in recent_events:
        name = event.get("name")
        grade = event.get("grade")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Every published event must have a name.")
        if name in event_names:
            raise ValueError(f"Published event names must be unique: {name}.")
        if not isinstance(grade, str) or not grade.strip():
            raise ValueError(f"Event '{name}' is missing its grade.")
        event_names.add(name)
        events.append({
            "name": name,
            "grade": grade,
            "endDate": _iso_event_date(event.get("end_date"))
        })

    published_rankings = []
    crew_names = set()
    previous_rank = 0
    for crew, points in ranking:
        if not isinstance(crew, str) or not crew.strip():
            raise ValueError("Every published ranking must have a crew name.")
        if crew in crew_names:
            raise ValueError(f"Published crew names must be unique: {crew}.")
        if type(points) is not int or points < 0:
            raise ValueError(f"Crew '{crew}' has an invalid total score.")

        rank = rank_positions.get(crew)
        if type(rank) is not int or rank < 1 or rank < previous_rank:
            raise ValueError(f"Crew '{crew}' has an invalid ranking position.")

        event_results = []
        crew_breakdown = score_breakdowns.get(crew)
        if not isinstance(crew_breakdown, dict):
            raise ValueError(f"Crew '{crew}' is missing event score details.")
        for event in recent_events:
            result = crew_breakdown.get(event["name"])
            if result is None:
                event_results.append(None)
                continue
            position = result.get("position")
            event_points = result.get("points")
            if (
                type(position) is not int or position < 1
                or type(event_points) is not int or event_points < 0
            ):
                raise ValueError(
                    f"Crew '{crew}' has invalid results for '{event['name']}'."
                )
            event_results.append({
                "position": position,
                "points": event_points
            })

        crew_names.add(crew)
        previous_rank = rank
        published_rankings.append({
            "rank": rank,
            "crew": crew,
            "points": points,
            "eventResults": event_results
        })

    return {
        "schemaVersion": 1,
        "generatedAt": (generated_at or date.today()).isoformat(),
        "rankingPeriod": {
            "startDate": period_start.isoformat(),
            "endDate": period_end.isoformat()
        },
        "eventCount": len(events),
        "events": events,
        "rankings": published_rankings
    }


def write_rankings_json(path, document):
    """Write a rankings JSON document as UTF-8."""

    with open(path, "w", encoding="utf-8", newline="\n") as output:
        json.dump(document, output, ensure_ascii=False, indent=2)
        output.write("\n")
