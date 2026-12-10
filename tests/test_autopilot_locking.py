"""The Autopilot runner must not hold SQLite's write lock while it waits for
the AI. When it did, every other save in the app failed with "database is
locked" and the UI showed "Failed to fetch" at random (2026-12-10)."""
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.autopilot import review, runner
from backend.autopilot.models import AutopilotSettings
from backend.db import Base
from backend.models import Job, Profile, SearchConfig


class LockTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.engine = create_engine(f"sqlite:///{self.path}")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.Session() as db:
            db.add(Profile(id=1, title="Product Manager", location="Lahore, Pakistan"))
            db.add(SearchConfig(id=1))
            db.add(AutopilotSettings(id=1, enabled=True, ai_review=True,
                                     accepted_regions=["worldwide", "emea"], min_score=70))
            for i in range(3):
                db.add(Job(work_type="remote", score=40 - i, title=f"PM {i}", company="Acme",
                           location="Remote — EMEA", description=f"Role {i}",
                           url="https://ex.com", stage="Sourced"))
            db.commit()

    def tearDown(self):
        self.engine.dispose()
        os.remove(self.path)

    def test_other_writers_not_blocked_during_ai_call(self):
        results = []

        def fake_review(db, job, settings):
            # The real review reads the profile first, which flushes pending
            # changes -- that is what used to take the write lock.
            db.query(Profile).first()
            # While "the AI is thinking", another part of the app saves something.
            other = sqlite3.connect(self.path, timeout=0.2)
            try:
                other.execute("UPDATE profile SET title = 'x' WHERE id = 1")
                other.commit()
                results.append("ok")
            except sqlite3.OperationalError as exc:
                results.append(str(exc))
            finally:
                other.close()
            return {"ai_score": 80, "ai_reasons": [], "ai_gaps": [],
                    "final_score": 80, "used_ai": True}

        with self.Session() as db:
            s = db.get(AutopilotSettings, 1)
            with mock.patch.object(review, "review_job", side_effect=fake_review):
                runner.process_new_jobs(db, s)
        self.assertEqual(results, ["ok", "ok", "ok"])

    def test_second_pass_writes_nothing_when_nothing_changed(self):
        with self.Session() as db:
            s = db.get(AutopilotSettings, 1)
            s.ai_review = False
            runner.process_new_jobs(db, s)
            counts = runner.process_new_jobs(db, s)
        self.assertEqual(counts["changed"], 0)


if __name__ == "__main__":
    unittest.main()
