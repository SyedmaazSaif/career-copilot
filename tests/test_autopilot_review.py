"""AI fit review: fallback when AI is off/unreachable, and description-hash
caching so an unchanged job is never re-reviewed. The LLM is always mocked."""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.autopilot import eligibility, review, runner
from backend.autopilot.models import AutopilotSettings
from backend.db import Base
from backend.models import Job, Profile, SearchConfig


class _DbTestCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.Session() as db:
            db.add(Profile(id=1, title="Product Manager", location="Lahore, Pakistan"))
            db.add(SearchConfig(id=1))
            db.add(AutopilotSettings(id=1))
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


class ReviewTests(_DbTestCase):
    def test_ai_off_falls_back_to_job_score(self):
        with self.Session() as db:
            job = self.add_job(db)
            settings = NS(ai_review=False, min_score=70)
            with mock.patch.object(review.llm, "generate_json") as gen:
                out = review.review_job(db, job, settings)
            self.assertFalse(out["used_ai"])
            self.assertIsNone(out["ai_score"])
            self.assertEqual(out["final_score"], job.score)
            gen.assert_not_called()

    def test_unreachable_ai_falls_back(self):
        with self.Session() as db:
            job = self.add_job(db)
            settings = NS(ai_review=True, min_score=70)
            with mock.patch.object(review.llm, "preflight", return_value="no ollama"):
                out = review.review_job(db, job, settings)
            self.assertFalse(out["used_ai"])
            self.assertEqual(out["final_score"], job.score)

    def test_ai_run_blends_scores(self):
        with self.Session() as db:
            job = self.add_job(db)  # score 80
            settings = NS(ai_review=True, min_score=70)
            with mock.patch.object(review.llm, "preflight", return_value=None), \
                 mock.patch.object(review.llm, "generate_json", return_value=(
                     {"fit": 90, "reasons": ["strong PM"], "gaps": ["no fintech"], "seniority_ok": True},
                     None,
                 )):
                out = review.review_job(db, job, settings)
            self.assertTrue(out["used_ai"])
            self.assertEqual(out["ai_score"], 90)
            self.assertEqual(out["final_score"], 90)  # the AI fit itself

    def test_bad_ai_response_falls_back(self):
        with self.Session() as db:
            job = self.add_job(db)
            settings = NS(ai_review=True, min_score=70)
            with mock.patch.object(review.llm, "preflight", return_value=None), \
                 mock.patch.object(review.llm, "generate_json", return_value=("not json", None)):
                out = review.review_job(db, job, settings)
            self.assertFalse(out["used_ai"])
            self.assertEqual(out["final_score"], job.score)


class CacheTests(_DbTestCase):
    def test_unchanged_job_not_reviewed_twice(self):
        with self.Session() as db:
            job = self.add_job(db)
            settings = db.get(AutopilotSettings, 1)
            settings.enabled = True
            settings.accepted_regions = ["worldwide", "emea"]
            settings.min_score = 70
            db.commit()

            fake = {"ai_score": 88, "ai_reasons": ["r"], "ai_gaps": ["g"],
                    "final_score": 85, "used_ai": True}
            with mock.patch.object(review, "review_job", return_value=fake) as rv:
                runner.process_new_jobs(db, settings)
                first_calls = rv.call_count
                runner.process_new_jobs(db, settings)
                second_calls = rv.call_count
            self.assertEqual(first_calls, 1)  # one eligible job
            self.assertEqual(second_calls, first_calls)  # cached, no new review

    def test_changed_description_reviews_again(self):
        with self.Session() as db:
            job = self.add_job(db)
            settings = db.get(AutopilotSettings, 1)
            settings.enabled = True
            settings.accepted_regions = ["worldwide", "emea"]
            settings.min_score = 70
            db.commit()

            fake = {"ai_score": 88, "ai_reasons": [], "ai_gaps": [],
                    "final_score": 85, "used_ai": True}
            with mock.patch.object(review, "review_job", return_value=fake) as rv:
                runner.process_new_jobs(db, settings)
                job.description = "A completely different job description now."
                db.commit()
                runner.process_new_jobs(db, settings)
            self.assertEqual(rv.call_count, 2)


class ShortlistTests(_DbTestCase):
    def test_low_match_scores_still_fill_today(self):
        """Real data: the best remote job scored 41, so nothing ever reached the
        70 threshold. Not-yet-reviewed eligible jobs must still fill the list."""
        from backend.autopilot import shortlist
        with self.Session() as db:
            for sc in (41, 30, 12):
                j = Job(work_type="remote", score=sc, title=f"PM {sc}", company="Acme",
                        location="Remote — EMEA", description=f"Role {sc}", url="https://ex.com",
                        stage="Sourced")
                db.add(j)
            s = db.get(AutopilotSettings, 1)
            s.enabled = True
            s.ai_review = False
            s.accepted_regions = ["worldwide", "emea"]
            db.commit()
            runner.process_new_jobs(db, s)
            today = shortlist.today(db, s)
            self.assertEqual([db.get(Job, r.job_id).score for r in today], [41, 30, 12])

    def test_ai_rated_weak_job_left_out(self):
        from backend.autopilot import shortlist
        with self.Session() as db:
            self.add_job(db)
            s = db.get(AutopilotSettings, 1)
            s.enabled = True
            s.accepted_regions = ["worldwide", "emea"]
            s.min_score = 70
            db.commit()
            weak = {"ai_score": 40, "ai_reasons": [], "ai_gaps": [], "final_score": 40, "used_ai": True}
            with mock.patch.object(review, "review_job", return_value=weak):
                runner.process_new_jobs(db, s)
            self.assertEqual(shortlist.today(db, s), [])


if __name__ == "__main__":
    unittest.main()
