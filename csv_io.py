"""CSV import and export helpers for ranking events and results."""

import csv
from io import StringIO
from pathlib import Path


EVENT_FIELDS = (
    "event_name",
    "grade",
    "start_date",
    "end_date",
    "crew",
    "position"
)


def _spreadsheet_safe(value):
    """Prevent spreadsheet applications from treating text as a formula."""

    if not isinstance(value, str):
        return value

    trimmed = value.lstrip(" \t\r\n")
    if trimmed.startswith(("=", "+", "-", "@")):
        return "'" + value
    if value.startswith("'") and value[1:].lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + value
    return value


def _restore_spreadsheet_text(value):
    """Reverse formula escaping added by this module's CSV exporters."""

    if value.startswith("''") and value[2:].lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return value[1:]
    if value.startswith("'") and value[1:].lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return value[1:]
    return value


def read_events_csv(path):
    """Read event results from a CSV file with one row per crew."""

    events_by_name = {}
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not reader.fieldnames:
                raise ValueError("The CSV file is empty or has no header row.")

            headers = [header.strip() if header else "" for header in reader.fieldnames]
            if len(headers) != len(set(headers)):
                raise ValueError("The CSV contains duplicate column names.")
            missing_fields = set(EVENT_FIELDS) - set(headers)
            if missing_fields:
                missing = ", ".join(sorted(missing_fields))
                required = ", ".join(EVENT_FIELDS)
                raise ValueError(
                    f"CSV is missing required columns: {missing}. "
                    f"Required columns: {required}."
                )

            reader.fieldnames = headers
            for line_number, row in enumerate(reader, 2):
                if None in row:
                    raise ValueError(f"Row {line_number} has more values than the header.")
                if not any(value and value.strip() for value in row.values()):
                    continue
                if any(value is None for value in row.values()):
                    raise ValueError(f"Row {line_number} has fewer values than the header.")

                values = {
                    field: _restore_spreadsheet_text(row[field].strip())
                    for field in EVENT_FIELDS
                }
                for field in ("event_name", "grade", "crew", "position"):
                    if not values[field]:
                        raise ValueError(
                            f"Row {line_number} is missing required value '{field}'."
                        )

                try:
                    position = int(values["position"])
                except ValueError as error:
                    raise ValueError(
                        f"Row {line_number} has an invalid finishing position."
                    ) from error
                if position < 1:
                    raise ValueError(
                        f"Row {line_number} finishing position must be positive."
                    )

                name = values["event_name"]
                key = name.casefold()
                event_details = (
                    name,
                    values["grade"],
                    values["start_date"],
                    values["end_date"]
                )
                if key not in events_by_name:
                    events_by_name[key] = {
                        "name": name,
                        "grade": values["grade"],
                        "start_date": values["start_date"],
                        "end_date": values["end_date"],
                        "crews": []
                    }
                else:
                    existing = events_by_name[key]
                    existing_details = (
                        existing["name"],
                        existing["grade"],
                        existing["start_date"],
                        existing["end_date"]
                    )
                    if event_details != existing_details:
                        raise ValueError(
                            f"Rows for event '{name}' have inconsistent event details."
                        )

                events_by_name[key]["crews"].append({
                    "crew": values["crew"],
                    "position": position
                })
    except csv.Error as error:
        raise ValueError(f"Could not read the CSV file: {error}") from error

    if not events_by_name:
        raise ValueError("The CSV file contains no event results.")

    return list(events_by_name.values())


def read_sailwave_results_csv(path):
    """Read final Sailwave series standings into crew names and finishing places."""

    raw_data = Path(path).read_bytes()
    try:
        text = raw_data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_data.decode("cp1252")

    lines = text.splitlines()
    header_index = next(
        (
            index for index, line in enumerate(lines)
            if line.strip() and not line.lstrip().startswith(";")
        ),
        None
    )
    if header_index is None:
        raise ValueError("The Sailwave CSV file has no header row.")

    csv_lines = [
        lines[header_index],
        *(
            line for line in lines[header_index + 1:]
            if line.strip() and not line.lstrip().startswith(";")
        )
    ]
    reader = csv.DictReader(
        StringIO("\n".join(csv_lines)),
        skipinitialspace=True
    )
    if not reader.fieldnames:
        raise ValueError("The Sailwave CSV file has no header row.")

    def normalize_header(value):
        return "".join(character for character in value.casefold() if character.isalnum())

    columns = {}
    for field in reader.fieldnames:
        normalized = normalize_header(field or "")
        if not normalized:
            continue
        if normalized in columns:
            raise ValueError(f"The Sailwave CSV has duplicate '{field}' columns.")
        columns[normalized] = field

    position_column = next(
        (columns[name] for name in ("rank", "overallrank", "position", "place") if name in columns),
        None
    )
    if position_column is None:
        raise ValueError(
            "The Sailwave CSV must include a final series position column "
            "(usually 'Rank')."
        )

    helm_column = next(
        (columns[name] for name in ("helmname", "skippername", "name", "competitor") if name in columns),
        None
    )
    crew_column = next(
        (columns[name] for name in ("crewname", "crew") if name in columns),
        None
    )
    if helm_column is None and crew_column is None:
        boat_column = next(
            (columns[name] for name in ("boat", "sailno", "altsailno") if name in columns),
            None
        )
        if boat_column is None:
            raise ValueError(
                "The Sailwave CSV must include a crew field such as "
                "'HelmName', 'CrewName', 'Boat' or 'SailNo'."
            )
        helm_column = boat_column

    crew_results = []
    crew_names = set()
    try:
        for line_number, row in enumerate(reader, header_index + 2):
            if None in row:
                raise ValueError(
                    f"Sailwave CSV row {line_number} has more values than the header."
                )
            if not any(value and value.strip() for value in row.values()):
                continue
            if any(value is None for value in row.values()):
                raise ValueError(
                    f"Sailwave CSV row {line_number} has fewer values than the header."
                )

            first_name = (
                _restore_spreadsheet_text(row[helm_column].strip())
                if helm_column and row[helm_column]
                else ""
            )
            second_name = (
                _restore_spreadsheet_text(row[crew_column].strip())
                if crew_column and crew_column != helm_column and row[crew_column]
                else ""
            )
            crew_name = " / ".join(name for name in (first_name, second_name) if name)
            if not crew_name:
                raise ValueError(
                    f"Sailwave CSV row {line_number} has no crew name or boat number."
                )

            position_value = row[position_column].strip()
            try:
                position = int(position_value)
            except ValueError as error:
                raise ValueError(
                    f"Sailwave CSV row {line_number} has a non-numeric final rank "
                    f"'{position_value}'. Export the final series standings."
                ) from error
            if position < 1:
                raise ValueError(
                    f"Sailwave CSV row {line_number} has a non-positive final rank."
                )

            key = crew_name.casefold()
            if key in crew_names:
                raise ValueError(
                    f"Sailwave CSV contains duplicate crew '{crew_name}'."
                )
            crew_names.add(key)
            crew_results.append({"crew": crew_name, "position": position})
    except csv.Error as error:
        raise ValueError(f"Could not read the Sailwave CSV file: {error}") from error

    if not crew_results:
        raise ValueError("The Sailwave CSV contains no final crew results.")

    crew_results.sort(key=lambda result: result["position"])
    return crew_results


def write_events_csv(path, events):
    """Write all saved event results, with one row per crew."""

    with open(path, "w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=EVENT_FIELDS)
        writer.writerow({
            field: _spreadsheet_safe(field)
            for field in EVENT_FIELDS
        })
        for event in events:
            for crew in event["crews"]:
                writer.writerow({
                    "event_name": _spreadsheet_safe(event["name"]),
                    "grade": _spreadsheet_safe(event["grade"]),
                    "start_date": _spreadsheet_safe(event.get("start_date", "")),
                    "end_date": _spreadsheet_safe(event.get("end_date", "")),
                    "crew": _spreadsheet_safe(crew["crew"]),
                    "position": crew["position"]
                })


def write_rankings_csv(
    path,
    ranking,
    recent_events,
    score_breakdowns,
    rank_positions=None
):
    """Write current rankings and per-event points in a spreadsheet-friendly table."""

    event_fields = [
        f"points: {event['name']} ({event.get('end_date') or 'undated'})"
        for event in recent_events
    ]
    fields = ("rank", "crew", "total_points", *event_fields)
    with open(path, "w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writerow({
            field: _spreadsheet_safe(field)
            for field in fields
        })
        for index, (crew, total) in enumerate(ranking, 1):
            row = {
                "rank": (
                    rank_positions.get(crew, index)
                    if rank_positions is not None
                    else index
                ),
                "crew": _spreadsheet_safe(crew),
                "total_points": total
            }
            crew_breakdown = score_breakdowns[crew]
            for event, field in zip(recent_events, event_fields):
                result = crew_breakdown.get(event["name"])
                row[field] = result["points"] if result else ""
            writer.writerow(row)
