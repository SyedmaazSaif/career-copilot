"""Autopilot isolation: off = 409 + inert; on = only "I applied" writes jobs."""
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.autopilot import router, runner
from backend.autopilot.models import AutopilotSettings
from backend.db import Base
from backend.models import Job, Profile, ScrapeRun, SearchConfig


class _DbTestCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.Session() as db:
            db.add(Profile(id=1))
            db.add(SearchConfig(id=1))
            db.add(AutopilotSettings(id=1))  # enabled=False
            db.commit()

    def add_job(self, db, **kw):
        j = Job(
            work_type="remote", score=80, title="Product Manager", company="Acme",
            location="Remote — EMEA", description="A great PM role.",
            url="https://ex.com/job", stage="Sourced", **kw,
        )
        db.add(j)
        db.commit()
        db.refresh(j)
        return j


class IsolationTests(_DbTestCase):
    def test_disabled_handlers_return_409(self):
        with self.Session() as db:
            for handler in (router.get_today, router.get_eligible, router.run_now):
                with self.assertRaises(HTTPException) as ctx:
                    handler(db)
                self.assertEqual(ctx.exception.status_code, 409)
            # settings endpoints are exempt
            self.assertFalse(router.get_settings(db)["enabled"])

    def test_disabled_runner_does_nothing(self):
        with self.Session() as db:
            job = self.add_job(db)
        with self.Session() as db:
            res = runner.run_once(db)
        self.assertEqual(res["status"], "off")
        with self.Session() as db:
            self.assertEqual(db.get(Job, job.id).stage, "Sourced")

    def test_enabled_run_does_not_change_job_columns(self):
        with self.Session() as db:
            s = db.get(AutopilotSettings, 1)
            s.enabled = True
            s.ai_review = False  # no AI in this test
            s.accepted_regions = ["worldwide", "emea"]
            s.min_score = 70
            db.add(ScrapeRun(id=1, status="done", trigger="daily", total_found=1))
            db.commit()
        with self.Session() as db:
            job = self.add_job(db)
            before = (job.stage, job.score, job.url, job.title)

        with self.Session() as db:
            res = runner.run_once(db)

        self.assertEqual(res["status"], "ok")
        with self.Session() as db:
            j = db.get(Job, job.id)
            self.assertEqual((j.stage, j.score, j.url, j.title), before)

    def test_i_applied_moves_job_to_applied(self):
        with self.Session() as db:
            s = db.get(AutopilotSettings, 1)
            s.enabled = True
            db.commit()
        with self.Session() as db:
            job = self.add_job(db)
            jid = job.id

        with self.Session() as db:
            router.mark_applied(jid, db)

        with self.Session() as db:
            j = db.get(Job, jid)
            self.assertEqual(j.stage, "Applied")
            self.assertIsNotNone(j.applied_at)

    def test_restore_undoes_a_mistaken_i_applied(self):
        """2026-12-10: Maaz pressed "I applied" by mistake and had no undo."""
        with self.Session() as db:
            s = db.get(AutopilotSettings, 1)
            s.enabled = True
            db.commit()
        with self.Session() as db:
            jid = self.add_job(db).id
        with self.Session() as db:
            router.mark_applied(jid, db)
        with self.Session() as db:
            self.assertEqual([j["job_id"] for j in router.get_done(db)["jobs"]], [jid])
            router.restore_job(jid, db)
        with self.Session() as db:
            j = db.get(Job, jid)
            self.assertEqual(j.stage, "Sourced")
            self.assertIsNone(j.applied_at)
            self.assertEqual(router.get_done(db)["jobs"], [])


if __name__ == "__main__":
    unittest.main()
