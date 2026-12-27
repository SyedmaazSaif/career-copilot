"""Strong-match alert selection: which jobs are new, strong, and never alerted.

These lock in the "which jobs are new strong matches" decision behind the
desktop notification (backend/notifications.py). Pure functions only -- no
database, no Electron -- so they need no network and no fixtures.
"""
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace

from backend.notifications import (
    STRONG_MATCH_THRESHOLD,
    is_strong_match,
    select_new_strong_matches,
)

START = datetime(2026, 12, 20, 9, 0, 0)


def job(score, first_scanned_at, notified=False):
    return SimpleNamespace(
        score=score, first_scanned_at=first_scanned_at, notified=notified
    )


class ThresholdTests(unittest.TestCase):
    def test_below_threshold_is_not_strong(self):
        self.assertFalse(is_strong_match(STRONG_MATCH_THRESHOLD - 1))

    def test_at_threshold_is_strong(self):
        self.assertTrue(is_strong_match(STRONG_MATCH_THRESHOLD))

    def test_above_threshold_is_strong(self):
        self.assertTrue(is_strong_match(95))

    def test_no_score_is_not_strong(self):
        self.assertFalse(is_strong_match(None))


class SelectionTests(unittest.TestCase):
    def test_new_strong_job_is_selected(self):
        picked = select_new_strong_matches(
            [job(80, START + timedelta(seconds=1))], START
        )
        self.assertEqual(len(picked), 1)

    def test_old_job_is_not_new(self):
        picked = select_new_strong_matches(
            [job(80, START - timedelta(seconds=1))], START
        )
        self.assertEqual(picked, [])

    def test_weak_job_is_excluded(self):
        picked = select_new_strong_matches(
            [job(STRONG_MATCH_THRESHOLD - 1, START + timedelta(seconds=1))], START
        )
        self.assertEqual(picked, [])

    def test_already_notified_job_is_never_realerted(self):
        picked = select_new_strong_matches(
            [job(80, START + timedelta(seconds=1), notified=True)], START
        )
        self.assertEqual(picked, [])

    def test_mixed_batch_filters_to_only_new_strong_unnotified(self):
        picked = select_new_strong_matches(
            [
                job(85, START + timedelta(seconds=2)),  # new strong -> keep
                job(85, START + timedelta(seconds=3), notified=True),  # re-alert skip
                job(50, START + timedelta(seconds=4)),  # weak -> skip
                job(90, START - timedelta(seconds=5)),  # old -> skip
                job(72, START + timedelta(seconds=6)),  # new strong -> keep
            ],
            START,
        )
        self.assertEqual(len(picked), 2)
        self.assertTrue(all(p.score >= STRONG_MATCH_THRESHOLD for p in picked))

    def test_no_start_time_means_nothing_is_new(self):
        picked = select_new_strong_matches([job(80, START)], None)
        self.assertEqual(picked, [])


if __name__ == "__main__":
    unittest.main()
