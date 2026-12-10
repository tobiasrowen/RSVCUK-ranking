"""Event storage, validation, imports, and ranking calculations."""

import json
import os
import platform
import shutil
import sys
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path

from csv_io import (
    read_events_csv,
    read_sailwave_results_csv,
    write_events_csv,
    write_rankings_csv
)
from rankings_json_export import (
    build_rankings_json_document,
    write_rankings_json
)


GRADE_POINTS = {
    "Grade 1 - Nationals": 200,
    "Grade 2 - Open Meeting": 100,
    "Grade 3 - Other": 50
}


class DuplicateEventError(ValueError):
    """Raised when an event may duplicate one or more saved events."""

    def __init__(self, candidate, matches):
        self.candidate = candidate
        self.matches = matches
        names = ", ".join(match["event"]["name"] for match in matches)
        super().__init__(
            f"Potential duplicate event '{candidate['name']}' matches saved "
            f"event(s): {names}. Choose how to resolve it."
        )

APP_DATA_DIRECTORY_NAME = "RSVCUK Ranking Calculator"
LEGACY_DATABASE_FILE = Path(__file__).with_name("Ranking database")


def get_user_data_directory():

    """Return the standard per-user data directory for the current OS."""

    if platform.system() == "Windows":
        data_home = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        base_directory = (
            Path(data_home)
            if data_home
            else Path.home() / "AppData" / "Local"
        )
    elif platform.system() == "Darwin":
        base_directory = Path.home() / "Library" / "Application Support"
    else:
        data_home = os.environ.get("XDG_DATA_HOME")
        base_directory = (
            Path(data_home)
            if data_home
            else Path.home() / ".local" / "share"
        )

    return base_directory / APP_DATA_DIRECTORY_NAME


DATABASE_FILE = get_user_data_directory() / "Ranking database"
SETTINGS_FILE = get_user_data_directory() / "settings.json"


def initialize_database_file(database_file=DATABASE_FILE):

    """Create the user data directory and migrate an existing database once."""

    database_file.parent.mkdir(parents=True, exist_ok=True)
    if database_file.exists():
        return

    legacy_files = [LEGACY_DATABASE_FILE]
    if getattr(sys, "frozen", False):
        legacy_files.append(Path(sys.executable).with_name("Ranking database"))

    for legacy_file in legacy_files:
        if legacy_file.is_file() and legacy_file.resolve() != database_file.resolve():
            shutil.copy2(legacy_file, database_file)
            return


def parse_event_date(value, allow_iso=False):

    """Parse a date entered as DD/MM/YYYY, optionally accepting stored ISO dates."""

    if not isinstance(value, str):
        raise ValueError("Event dates must use DD/MM/YYYY format.")

    try:
        parsed_date = datetime.strptime(value, "%d/%m/%Y").date()
        if parsed_date.strftime("%d/%m/%Y") == value:
            return parsed_date
    except ValueError:
        pass

    if allow_iso:
        try:
            parsed_date = date.fromisoformat(value)
            if parsed_date.isoformat() == value:
                return parsed_date
        except ValueError:
            pass

    raise ValueError("Dates must use DD/MM/YYYY format.")


def validate_event_dates(start_date, end_date, allow_missing=False, allow_iso=False):

    """Validate event dates and return them in DD/MM/YYYY format."""

    if not isinstance(start_date, str) or not isinstance(end_date, str):
        raise ValueError("Event dates must use DD/MM/YYYY format.")

    if allow_missing and not start_date and not end_date:
        return "", ""

    if not start_date or not end_date:
        raise ValueError("Enter both a start date and an end date.")

    parsed_start = parse_event_date(start_date, allow_iso)
    parsed_end = parse_event_date(end_date, allow_iso)
    if parsed_end < parsed_start:
        raise ValueError("End date cannot be before start date.")

    return (
        parsed_start.strftime("%d/%m/%Y"),
        parsed_end.strftime("%d/%m/%Y")
    )


def two_years_before(value):

    """Return the date 24 calendar months earlier, clamping leap day to February 28."""

    try:
        return value.replace(year=value.year - 2)
    except ValueError:
        return value.replace(year=value.year - 2, day=28)


def events_in_last_24_months(events, as_of=None):

    """Select dated events ending within the rolling 24-month period."""

    period_end = as_of or date.today()
    period_start = two_years_before(period_end)
    recent_events = []

    for event in events:
        event_end = event.get("end_date")
        if not event_end:
            continue

        event_end = parse_event_date(event_end, allow_iso=True)
        if period_start <= event_end <= period_end:
            recent_events.append(event)

    return recent_events, period_start, period_end


def sort_rankings_with_tiebreaker(totals, events):

    """Sort equal-point crews by recent event participation and head-to-head place."""

    ordered_events = sorted(
        events,
        key=lambda event: parse_event_date(event["end_date"], allow_iso=True),
        reverse=True
    )
    event_positions = [
        {
            crew["crew"]: crew["position"]
            for crew in event["crews"]
        }
        for event in ordered_events
    ]

    def ranking_key(entry):
        crew, total = entry
        event_results = tuple(
            (0, positions[crew]) if crew in positions else (1, 0)
            for positions in event_positions
        )
        return -total, event_results

    ranking = sorted(totals.items(), key=ranking_key)
    rank_positions = {}
    previous_key = None
    current_rank = 0

    for index, entry in enumerate(ranking, 1):
        key = ranking_key(entry)
        if key != previous_key:
            current_rank = index
        rank_positions[entry[0]] = current_rank
        previous_key = key

    return ranking, rank_positions


def has_consecutive_positions(crews):

    """Check that crews contain each position from 1 through the crew count."""

    positions = {crew["position"] for crew in crews}
    return (
        len(positions) == len(crews)
        and all(position in positions for position in range(1, len(crews) + 1))
    )


def insert_crew_by_position(crews, crew):

    """Insert a crew into a position-sorted list and return its index."""

    low = 0
    high = len(crews)
    while low < high:
        middle = (low + high) // 2
        if crews[middle]["position"] <= crew["position"]:
            low = middle + 1
        else:
            high = middle

    crews.insert(low, crew)
    return low


def round_fraction(numerator, denominator):

    """Round a fraction to the nearest integer using Python's round semantics."""

    sign = -1 if numerator < 0 else 1
    quotient, remainder = divmod(abs(numerator), denominator)
    doubled_remainder = remainder * 2
    if doubled_remainder > denominator:
        return sign * (quotient + 1)
    if doubled_remainder < denominator:
        return sign * quotient
    rounded = quotient if quotient % 2 == 0 else quotient + 1
    return sign * rounded


def _validate_event(event, existing_events, ignore_event=None, allow_missing_dates=False):

    """Validate an event record and return a normalized copy."""

    name = event["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Events must have a name.")
    name = name.strip()

    if any(
        saved_event is not ignore_event
        and saved_event["name"].casefold() == name.casefold()
        for saved_event in existing_events
    ):
        raise ValueError(f"Event name '{name}' is already in use.")

    grade = event["grade"]
    if not isinstance(grade, str) or grade not in GRADE_POINTS:
        raise ValueError(f"Event '{name}' has an invalid grade: {grade}.")

    try:
        start_date, end_date = validate_event_dates(
            event.get("start_date", ""),
            event.get("end_date", ""),
            allow_missing=allow_missing_dates,
            allow_iso=allow_missing_dates
        )
    except ValueError as error:
        raise ValueError(f"Event '{name}' has invalid dates: {error}") from error

    crews = []
    crew_names = set()
    for crew in event["crews"]:
        crew_name = crew["crew"]
        if not isinstance(crew_name, str) or not crew_name.strip():
            raise ValueError(f"Event '{name}' contains a blank crew name.")
        position = crew["position"]
        if type(position) is not int or position < 1:
            raise ValueError(f"Event '{name}' has an invalid finishing position.")
        if crew_name.casefold() in crew_names:
            raise ValueError(f"Event '{name}' contains duplicate crew names.")
        crew_names.add(crew_name.casefold())
        crews.append({
            "crew": crew_name,
            "position": position
        })

    if not crews:
        raise ValueError(f"Event '{name}' must contain at least one crew result.")
    if not has_consecutive_positions(crews):
        raise ValueError(
            f"Event '{name}' finishing positions must run from 1 to "
            f"{len(crews)} with no duplicates."
        )

    return {
        "name": name,
        "grade": grade,
        "start_date": start_date,
        "end_date": end_date,
        "crews": crews
    }


def event_dates_overlap(first, second):
    """Return whether two dated events have overlapping date ranges."""

    if not first.get("start_date") or not first.get("end_date"):
        return False
    if not second.get("start_date") or not second.get("end_date"):
        return False

    try:
        first_start = parse_event_date(first["start_date"], allow_iso=True)
        first_end = parse_event_date(first["end_date"], allow_iso=True)
        second_start = parse_event_date(second["start_date"], allow_iso=True)
        second_end = parse_event_date(second["end_date"], allow_iso=True)
    except ValueError:
        return False

    return first_start <= second_end and second_start <= first_end


def crew_overlap_ratio(first, second):
    """Return Jaccard overlap for crew names in two events."""

    first_crews = {
        crew["crew"].casefold()
        for crew in first.get("crews", [])
    }
    second_crews = {
        crew["crew"].casefold()
        for crew in second.get("crews", [])
    }
    union = first_crews | second_crews
    if not union:
        return 0.0
    return len(first_crews & second_crews) / len(union)


class RankingData:

    """Own event data, persistence, validation, and ranking calculations."""

    def __init__(self, database_file=DATABASE_FILE):
        self.database_file = database_file
        self.current_crews = []
        self.undo_stack = []
        self.redo_stack = []
        self.settings_file = SETTINGS_FILE
        self.load_settings()
        initialize_database_file(self.database_file)
        self.events = self.load_events()

    def load_settings(self):
        """Load persisted grade-point settings, retaining built-in defaults."""

        if not self.settings_file.exists():
            return
        try:
            with self.settings_file.open("r", encoding="utf-8") as settings:
                saved = json.load(settings)
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(saved, dict) or not isinstance(saved.get("grade_points"), dict):
            return

        for grade, default_points in GRADE_POINTS.items():
            points = saved["grade_points"].get(grade)
            if type(points) is int and points >= 0:
                GRADE_POINTS[grade] = points

    def save_grade_points(self, grade_points):
        """Validate and persist configurable grade-point values."""

        if set(grade_points) != set(GRADE_POINTS):
            raise ValueError("Grade settings are incomplete.")
        for grade, points in grade_points.items():
            if type(points) is not int or points < 0 or points > 100000:
                raise ValueError(f"Points for '{grade}' must be between 0 and 100000.")

        self.settings_file.parent.mkdir(parents=True, exist_ok=True)
        temporary_file = self.settings_file.with_suffix(".tmp")
        with temporary_file.open("w", encoding="utf-8") as settings:
            json.dump({"grade_points": grade_points}, settings, indent=2)
        temporary_file.replace(self.settings_file)
        GRADE_POINTS.update(grade_points)

    def load_events(self):

        """Load and validate saved event data."""

        if not self.database_file.exists() or self.database_file.stat().st_size == 0:
            return []

        with self.database_file.open("r", encoding="utf-8") as database:
            events = json.load(database)

        if not isinstance(events, list):
            raise ValueError("The ranking database must contain a list of events.")

        validated_events = []
        for event in events:
            if not isinstance(event, dict):
                raise ValueError("Each database event must be an object.")
            if not isinstance(event.get("crews"), list):
                raise ValueError("Event crew results must be a list.")
            try:
                validated_events.append(
                    _validate_event(
                        event,
                        validated_events,
                        allow_missing_dates=True
                    )
                )
            except (KeyError, TypeError) as error:
                name = event.get("name", "Unknown")
                raise ValueError(f"Invalid event data in database event {name}.") from error

        return validated_events

    def save_events(self, events):

        """Write all saved events to the text database."""

        with self.database_file.open("w", encoding="utf-8") as database:
            json.dump(events, database, indent=2, ensure_ascii=False)

    def _commit_events(self, events):
        self.save_events(events)
        self.undo_stack.append(deepcopy(self.events))
        if len(self.undo_stack) > 50:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        self.events = events

    def undo(self):
        """Restore the most recent saved-event change."""

        if not self.undo_stack:
            return False
        previous = self.undo_stack.pop()
        self.redo_stack.append(deepcopy(self.events))
        self.save_events(previous)
        self.events = previous
        return True

    def redo(self):
        """Reapply the most recently undone saved-event change."""

        if not self.redo_stack:
            return False
        following = self.redo_stack.pop()
        self.undo_stack.append(deepcopy(self.events))
        self.save_events(following)
        self.events = following
        return True

    def create_backup(self, output_path):
        """Copy the active database to a user-selected backup location."""

        shutil.copy2(self.database_file, output_path)

    def restore_backup(self, input_path):
        """Replace the active database with a valid backup, preserving undo history."""

        source = Path(input_path)
        if not source.is_file():
            raise ValueError("The selected backup file does not exist.")

        backup_events = []
        with source.open("r", encoding="utf-8") as database:
            loaded = json.load(database)
        if not isinstance(loaded, list):
            raise ValueError("The backup must contain a list of events.")

        for event in loaded:
            if not isinstance(event, dict) or not isinstance(event.get("crews"), list):
                raise ValueError("The backup contains invalid event data.")
            backup_events.append(
                _validate_event(
                    event,
                    backup_events,
                    allow_missing_dates=True
                )
            )

        self.undo_stack.append(deepcopy(self.events))
        self.redo_stack.clear()
        self.save_events(backup_events)
        self.events = backup_events
        return len(backup_events)

    def find_integrity_issues(self):
        """Return data-quality problems found in saved events."""

        issues = []
        names = set()
        for event in self.events:
            name_key = event["name"].casefold()
            if name_key in names:
                issues.append(f"Duplicate event name: {event['name']}")
            names.add(name_key)
            try:
                _validate_event(
                    event,
                    self.events,
                    ignore_event=event,
                    allow_missing_dates=True
                )
            except (KeyError, TypeError, ValueError) as error:
                issues.append(f"{event['name']}: {error}")
        if not issues:
            issues.append("No data integrity issues found.")
        return issues

    def get_crew_profile(self, crew_name):
        """Build event history and totals for one crew."""

        history = []
        all_events = sorted(
            (
                event for event in self.events
                if any(result["crew"].casefold() == crew_name.casefold()
                       for result in event["crews"])
            ),
            key=lambda event: parse_event_date(
                event["end_date"],
                allow_iso=True
            ) if event.get("end_date") else date.min,
            reverse=True
        )
        for event in all_events:
            result = next(
                result for result in event["crews"]
                if result["crew"].casefold() == crew_name.casefold()
            )
            points = None
            if event.get("end_date"):
                points = round_fraction(
                    GRADE_POINTS[event["grade"]] *
                    (len(event["crews"]) - result["position"] + 1),
                    len(event["crews"])
                )
            history.append({
                "name": event["name"],
                "date": event.get("end_date") or "Undated",
                "grade": event["grade"],
                "position": result["position"],
                "competitors": len(event["crews"]),
                "points": points
            })
        return history

    def make_crew_result(self, crew_name, position_value, crews, exclude=None):

        """Validate one entered crew and return its result record."""

        if not isinstance(crew_name, str):
            raise ValueError("Enter crew name and position.")
        crew_name = crew_name.strip()
        if not crew_name or not position_value:
            raise ValueError("Enter crew name and position.")

        try:
            position = int(position_value)
            if position < 1:
                raise ValueError
        except ValueError as error:
            raise ValueError(
                "Position must be a positive whole number."
            ) from error

        if any(
            crew is not exclude
            and crew["crew"].casefold() == crew_name.casefold()
            for crew in crews
        ):
            raise ValueError("Crew already added.")

        return {"crew": crew_name, "position": position}

    def add_current_crew(self, crew_name, position_value):
        return self.add_crew_result(
            self.current_crews,
            crew_name,
            position_value
        )

    def add_crew_result(self, crews, crew_name, position_value, exclude=None):
        crew_result = self.make_crew_result(
            crew_name,
            position_value,
            crews,
            exclude=exclude
        )
        insertion_index = insert_crew_by_position(crews, crew_result)
        return insertion_index, crew_result

    def update_crew_result(self, crews, crew_to_update, crew_name, position_value):
        crew_result = self.make_crew_result(
            crew_name,
            position_value,
            crews,
            exclude=crew_to_update
        )
        crews.remove(crew_to_update)
        crew_to_update.update(crew_result)
        insertion_index = insert_crew_by_position(crews, crew_to_update)
        return insertion_index, crew_to_update

    @staticmethod
    def remove_crew_results(crews, crew_names):
        crews[:] = [
            crew for crew in crews
            if crew["crew"] not in crew_names
        ]

    def remove_current_crews(self, crew_names):
        self.current_crews[:] = [
            crew for crew in self.current_crews
            if crew["crew"] not in crew_names
        ]

    def find_duplicate_events(self, event):
        """Find saved events that may be duplicates of an event candidate."""

        matches = []
        candidate_name = event["name"].strip().casefold()
        candidate_crews = event.get("crews", [])

        for saved_event in self.events:
            reasons = []
            if saved_event["name"].casefold() == candidate_name:
                reasons.append("same event name")

            overlap = crew_overlap_ratio(event, saved_event)
            if event_dates_overlap(event, saved_event) and overlap >= 0.5:
                reasons.append(
                    f"overlapping dates and {round(overlap * 100)}% crew overlap"
                )

            if reasons:
                matches.append({
                    "event": saved_event,
                    "reasons": reasons,
                    "crew_overlap": overlap
                })

        return matches

    @staticmethod
    def _unique_event_name(events, name):
        """Return name, or name (2), name (3), ... if it is in use."""

        used_names = {event["name"].casefold() for event in events}
        if name.casefold() not in used_names:
            return name
        suffix = 2
        while f"{name} ({suffix})".casefold() in used_names:
            suffix += 1
        return f"{name} ({suffix})"

    def replace_event(self, existing_event, incoming_event):
        """Replace a saved event with a validated incoming event."""

        if existing_event not in self.events:
            raise ValueError("The matched event is no longer saved.")
        updated_events = [
            incoming_event if event is existing_event else event
            for event in self.events
        ]
        self._commit_events(updated_events)

    def merge_duplicate_event(self, existing_event, incoming_event):
        """Merge incoming results into an existing event and replace it."""

        if existing_event not in self.events:
            raise ValueError("The matched event is no longer saved.")
        merged_event = self._merge_event_records(existing_event, incoming_event)
        merged_event = _validate_event(
            merged_event,
            self.events,
            ignore_event=existing_event
        )
        self.replace_event(existing_event, merged_event)

    @staticmethod
    def _merge_event_records(existing_event, incoming_event):
        """Merge crew results, preferring the incoming position for conflicts."""

        merged_crews = {}
        for crew in existing_event["crews"]:
            key = crew["crew"].casefold()
            merged_crews[key] = crew.copy()
        for crew in incoming_event["crews"]:
            key = crew["crew"].casefold()
            merged_crews[key] = {
                "crew": crew["crew"],
                "position": crew["position"]
            }

        ordered_crews = sorted(
            merged_crews.values(),
            key=lambda result: (result["position"], result["crew"].casefold())
        )
        for position, crew in enumerate(ordered_crews, 1):
            crew["position"] = position

        return {
            "name": incoming_event["name"],
            "grade": incoming_event["grade"],
            "start_date": incoming_event["start_date"],
            "end_date": incoming_event["end_date"],
            "crews": ordered_crews
        }

    def save_current_event(
        self,
        name,
        grade,
        start_date,
        end_date,
        duplicate_action="error",
        duplicate_event=None
    ):
        if not name or not self.current_crews:
            raise ValueError("Enter event name and add crews.")

        event = _validate_event(
            {
                "name": name,
                "grade": grade,
                "start_date": start_date,
                "end_date": end_date,
                "crews": self.current_crews
            },
            [],
            allow_missing_dates=False
        )
        matches = self.find_duplicate_events(event)

        if matches and duplicate_action == "error":
            raise DuplicateEventError(event, matches)
        if matches and duplicate_action == "replace":
            if duplicate_event is None:
                raise ValueError("Choose a saved event to replace.")
            event = _validate_event(
                event,
                self.events,
                ignore_event=duplicate_event
            )
            self.replace_event(duplicate_event, event)
            self.current_crews.clear()
            return event
        if matches and duplicate_action == "merge":
            if duplicate_event is None:
                raise ValueError("Choose a saved event to merge.")
            event = _validate_event(
                event,
                self.events,
                ignore_event=duplicate_event
            )
            self.merge_duplicate_event(duplicate_event, event)
            self.current_crews.clear()
            return event
        if matches and duplicate_action == "keep":
            event = dict(event)
            event["name"] = self._unique_event_name(self.events, event["name"])

        event = _validate_event(event, self.events)
        self._commit_events(self.events + [event])
        self.current_crews.clear()
        return event

    def get_event(self, name):
        return next(
            (event for event in self.events if event["name"] == name),
            None
        )

    @staticmethod
    def copy_event_crews(event):
        return sorted(
            (crew.copy() for crew in event["crews"]),
            key=lambda result: result["position"]
        )

    def save_event_changes(
        self,
        original_event,
        name,
        grade,
        start_date,
        end_date,
        crews
    ):
        updated_event = {
            "name": name,
            "grade": grade,
            "start_date": start_date,
            "end_date": end_date,
            "crews": crews
        }
        validated_event = _validate_event(
            updated_event,
            self.events,
            ignore_event=original_event
        )
        if original_event not in self.events:
            raise ValueError("The selected event is no longer saved.")

        updated_events = [
            validated_event if event is original_event else event
            for event in self.events
        ]
        self._commit_events(updated_events)

    def remove_events(self, event_names):
        updated_events = [
            event for event in self.events
            if event["name"] not in event_names
        ]
        self._commit_events(updated_events)

    def save_imported_events(self, imported_events, duplicate_action="error"):
        validated_events = []
        existing_events = list(self.events)
        imported_count = 0
        for event in imported_events:
            try:
                validated_event = _validate_event(
                    event,
                    [],
                    allow_missing_dates=True
                )
            except (KeyError, TypeError) as error:
                raise ValueError("Imported event data is incomplete or invalid.") from error

            matches = []
            for saved_event in existing_events + validated_events:
                reasons = []
                if saved_event["name"].casefold() == validated_event["name"].casefold():
                    reasons.append("same event name")
                overlap = crew_overlap_ratio(validated_event, saved_event)
                if event_dates_overlap(validated_event, saved_event) and overlap >= 0.5:
                    reasons.append(
                        f"overlapping dates and {round(overlap * 100)}% crew overlap"
                    )
                if reasons:
                    matches.append({
                        "event": saved_event,
                        "reasons": reasons,
                        "crew_overlap": overlap
                    })

            if matches:
                if duplicate_action == "error":
                    raise DuplicateEventError(validated_event, matches)
                if duplicate_action == "skip":
                    continue
                if duplicate_action == "skip":
                    continue
                if duplicate_action == "replace":
                    matched_event = matches[0]["event"]
                    if matched_event in existing_events:
                        existing_events.remove(matched_event)
                    existing_events.append(validated_event)
                    imported_count += 1
                    continue
                if duplicate_action == "merge":
                    matched_event = matches[0]["event"]
                    merged_event = self._merge_event_records(
                        matched_event,
                        validated_event
                    )
                    if matched_event in existing_events:
                        existing_events.remove(matched_event)
                    existing_events.append(merged_event)
                    imported_count += 1
                    continue

            if duplicate_action == "keep":
                validated_event = dict(validated_event)
                validated_event["name"] = self._unique_event_name(
                    existing_events + validated_events,
                    validated_event["name"]
                )

            validated_event = _validate_event(
                validated_event,
                existing_events + validated_events,
                allow_missing_dates=True
            )
            validated_events.append(validated_event)
            imported_count += 1

        if duplicate_action == "replace" or duplicate_action == "merge":
            updated_events = existing_events
        else:
            updated_events = self.events + validated_events
        self._commit_events(updated_events)
        return imported_count

    def save_imported_event(
        self,
        name,
        grade,
        start_date,
        end_date,
        crews,
        duplicate_action="error"
    ):
        return self.save_imported_events([{
            "name": name,
            "grade": grade,
            "start_date": start_date,
            "end_date": end_date,
            "crews": crews
        }], duplicate_action=duplicate_action)

    def read_sailwave_results(self, path):
        return read_sailwave_results_csv(path)

    def import_events_csv(self, path, duplicate_action="error"):
        imported_events = read_events_csv(path)
        return self.save_imported_events(
            imported_events,
            duplicate_action=duplicate_action
        )

    def export_events_csv(self, path):
        write_events_csv(path, self.events)

    def export_rankings_csv(
        self,
        path,
        ranking,
        recent_events,
        score_breakdowns,
        rank_positions
    ):
        write_rankings_csv(
            path,
            ranking,
            recent_events,
            score_breakdowns,
            rank_positions
        )

    def build_rankings_json(
        self,
        ranking,
        rank_positions,
        recent_events,
        score_breakdowns,
        period_start,
        period_end
    ):
        return build_rankings_json_document(
            ranking,
            rank_positions,
            recent_events,
            score_breakdowns,
            period_start,
            period_end
        )

    @staticmethod
    def write_rankings_json(path, document):
        write_rankings_json(path, document)

    def calculate_rankings(self, as_of=None):
        recent_events, period_start, period_end = events_in_last_24_months(
            self.events,
            as_of=as_of
        )
        totals = {}
        score_breakdowns = {}

        for event in recent_events:
            numcomp = len(event["crews"])
            event_points = GRADE_POINTS[event["grade"]]

            for crew in event["crews"]:
                name = crew["crew"]
                position = crew["position"]
                numerator = event_points * (numcomp - position + 1)
                points = round_fraction(numerator, numcomp)
                totals[name] = totals.get(name, 0) + points
                score_breakdowns.setdefault(name, {})[event["name"]] = {
                    "position": position,
                    "points": points
                }

        ranking, rank_positions = sort_rankings_with_tiebreaker(
            totals,
            recent_events
        )
        return (
            ranking,
            rank_positions,
            recent_events,
            period_start,
            period_end,
            score_breakdowns
        )
