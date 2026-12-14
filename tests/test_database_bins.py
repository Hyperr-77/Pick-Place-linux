import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pick_and_place_ur3.database import Database


class DatabaseBinTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.database = Database(str(Path(self.temp_dir.name) / "database.sqlite"))

    def add_bins(self, count):
        for bin_id in range(1, count + 1):
            self.assertEqual(self.database.add_bin(bin_id, 0), bin_id)

    def add_cluster(self):
        return self.database.add_cluster(b"features", 0.5)

    def test_removes_all_clusters_and_associated_data(self):
        self.add_bins(3)
        cluster_ids = [self.add_cluster(), self.add_cluster()]
        for cluster_id in cluster_ids:
            self.database.subscribe_bin(cluster_id)
            self.database.add_ui(cluster_id, b"previous", b"full", b"background")

        self.database.remove_all_clusters()

        with self.database as cursor:
            cursor.execute("SELECT COUNT(*) FROM clusters")
            cluster_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM bin_data")
            bin_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM ui_data")
            ui_count = cursor.fetchone()[0]

        self.assertEqual((cluster_count, bin_count, ui_count), (0, 1, 0))

    def test_ensures_configured_bin_count_without_duplicating_existing_bins(self):
        self.add_bins(2)
        self.database.ensure_bin_count(4)
        self.database.ensure_bin_count(4)

        with self.database as cursor:
            cursor.execute("SELECT id, x, y FROM bin_data ORDER BY id")
            bins = cursor.fetchall()

        self.assertEqual(len(bins), 4)
        self.assertEqual([row["id"] for row in bins], [1, 2, 3, 4])
        self.assertEqual(
            [(row["x"], row["y"]) for row in bins],
            [(1, 0), (2, 0), (None, None), (None, None)],
        )

    def test_ensuring_non_positive_bin_count_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least 1"):
            self.database.ensure_bin_count(0)

    def test_updates_bin_base_frame_position(self):
        self.add_bins(1)

        self.assertTrue(self.database.update_bin_position(1, 512.0, 275.0))
        self.assertFalse(self.database.update_bin_position(2, 0.0, 0.0))

        with self.database as cursor:
            cursor.execute("SELECT x, y FROM bin_data WHERE id = 1")
            position = cursor.fetchone()

        self.assertEqual((position["x"], position["y"]), (512.0, 275.0))

    def test_assigns_bins_to_clusters_then_reuses_last_bin_for_overflow(self):
        self.add_bins(4)
        clusters = [self.add_cluster() for _ in range(5)]

        assigned_bins = [
            self.database.get_or_assign_bin(cluster_id, 4)
            for cluster_id in clusters
        ]

        self.assertEqual(assigned_bins, [1, 2, 3, 4, 4])
        self.assertIsNone(self.database.get_bin(clusters[3]))
        self.assertEqual(self.database.get_or_assign_bin(clusters[0], 4), 1)

    def test_routes_overflow_to_configured_last_bin_without_database_row(self):
        self.add_bins(2)
        clusters = [self.add_cluster() for _ in range(3)]

        self.assertEqual(self.database.get_or_assign_bin(clusters[0], 3), 1)
        self.assertEqual(self.database.get_or_assign_bin(clusters[1], 3), 2)
        self.assertEqual(self.database.get_or_assign_bin(clusters[2], 3), 3)
        self.assertIsNone(self.database.get_bin(clusters[2]))

    def test_rejects_non_positive_bin_count(self):
        cluster_id = self.add_cluster()

        with self.assertRaisesRegex(ValueError, "at least 1"):
            self.database.get_or_assign_bin(cluster_id, 0)


if __name__ == "__main__":
    unittest.main()
