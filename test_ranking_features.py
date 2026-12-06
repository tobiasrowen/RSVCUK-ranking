import tempfile
import unittest
from pathlib import Path

from ranking_data import RankingData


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


if __name__ == "__main__":
    unittest.main()
