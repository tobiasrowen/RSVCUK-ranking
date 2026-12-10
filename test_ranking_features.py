import tempfile
import unittest
from pathlib import Path

from ranking_data import DuplicateEventError, RankingData


class RankingFeatureTests(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_directory.name) / "Ranking database"
        self.data = RankingData(self.database)
        self.data.add_current_crew("Crew A", "1")
        self.data.save_current_event(
            "Test Event",
            "Grade 3 - Other",
            "01/01/2026",
            "31/01/2026"
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_undo_and_redo_saved_event_changes(self):
        self.assertTrue(self.data.undo())
        self.assertEqual(self.data.events, [])
        self.assertTrue(self.data.redo())
        self.assertEqual(len(self.data.events), 1)

    def test_integrity_check_accepts_valid_event(self):
        issues = self.data.find_integrity_issues()
        self.assertEqual(issues, ["No data integrity issues found."])

    def test_crew_profile_contains_event_history(self):
        history = self.data.get_crew_profile("Crew A")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["name"], "Test Event")
        self.assertEqual(history[0]["position"], 1)

    def test_backup_and_restore(self):
        backup = Path(self.temp_directory.name) / "backup.json"
        self.data.create_backup(backup)
        self.data.remove_events({"Test Event"})
        self.assertEqual(len(self.data.events), 0)
        restored = self.data.restore_backup(backup)
        self.assertEqual(restored, 1)
        self.assertEqual(len(self.data.events), 1)

    def test_duplicate_detection_matches_same_event_name(self):
        candidate = {
            "name": "test event",
            "grade": "Grade 3 - Other",
            "start_date": "02/02/2026",
            "end_date": "28/02/2026",
            "crews": [{"crew": "Crew B", "position": 1}]
        }

        matches = self.data.find_duplicate_events(candidate)

        self.assertEqual(len(matches), 1)
        self.assertIn("same event name", matches[0]["reasons"])

    def test_duplicate_detection_matches_overlapping_dates_and_similar_crews(self):
        candidate = {
            "name": "A Second Event",
            "grade": "Grade 3 - Other",
            "start_date": "15/01/2026",
            "end_date": "15/02/2026",
            "crews": [
                {"crew": "Crew A", "position": 1},
                {"crew": "Crew B", "position": 2}
            ]
        }

        matches = self.data.find_duplicate_events(candidate)

        self.assertEqual(len(matches), 1)
        self.assertTrue(any(
            "overlapping dates" in reason
            for reason in matches[0]["reasons"]
        ))

    def test_skip_duplicate_import_leaves_saved_event_unchanged(self):
        imported = [{
            "name": "Test Event",
            "grade": "Grade 2 - Open Meeting",
            "start_date": "01/01/2026",
            "end_date": "31/01/2026",
            "crews": [{"crew": "Crew B", "position": 1}]
        }]

        imported_count = self.data.save_imported_events(
            imported,
            duplicate_action="skip"
        )

        self.assertEqual(imported_count, 0)
        self.assertEqual(len(self.data.events), 1)
        self.assertEqual(self.data.events[0]["crews"][0]["crew"], "Crew A")

    def test_replace_duplicate_import_updates_saved_event(self):
        imported = [{
            "name": "Test Event",
            "grade": "Grade 2 - Open Meeting",
            "start_date": "01/02/2026",
            "end_date": "28/02/2026",
            "crews": [{"crew": "Crew B", "position": 1}]
        }]

        imported_count = self.data.save_imported_events(
            imported,
            duplicate_action="replace"
        )

        self.assertEqual(imported_count, 1)
        self.assertEqual(len(self.data.events), 1)
        self.assertEqual(self.data.events[0]["grade"], "Grade 2 - Open Meeting")
        self.assertEqual(self.data.events[0]["crews"][0]["crew"], "Crew B")

    def test_merge_duplicate_import_combines_crews(self):
        imported = [{
            "name": "Test Event",
            "grade": "Grade 3 - Other",
            "start_date": "01/01/2026",
            "end_date": "31/01/2026",
            "crews": [
                {"crew": "Crew A", "position": 2},
                {"crew": "Crew B", "position": 1}
            ]
        }]

        imported_count = self.data.save_imported_events(
            imported,
            duplicate_action="merge"
        )

        self.assertEqual(imported_count, 1)
        crews = self.data.events[0]["crews"]
        self.assertEqual(
            {crew["crew"] for crew in crews},
            {"Crew A", "Crew B"}
        )
        self.assertEqual(
            [crew["position"] for crew in crews],
            [1, 2]
        )

    def test_save_current_event_reports_duplicate_error(self):
        self.data.add_current_crew("Crew B", "1")

        with self.assertRaises(DuplicateEventError) as context:
            self.data.save_current_event(
                "Test Event",
                "Grade 3 - Other",
                "01/01/2026",
                "31/01/2026"
            )

        self.assertEqual(len(context.exception.matches), 1)


if __name__ == "__main__":
    unittest.main()
