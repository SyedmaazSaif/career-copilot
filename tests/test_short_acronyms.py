"""Short role acronyms (AI, ML, PM, BA, UX, QA, BI, HR, UI, PO, SRE, NLP) must
survive matching as whole words, without matching inside other words.
"""
import unittest

from backend.keywords import job_keywords
from backend.matching import SCORE_VERSION, score_job, skill_forms, skill_parts, tokenize


def _profile(skills, titles):
    resume = " ".join(titles + skills)
    return {
        "skills": skills,
        "resume_text": resume,
        "resume_tokens": tokenize(resume),
        "target_titles": titles,
        "user_band": None,
        "preferred_arrangements": ["remote", "hybrid", "onsite"],
        "home_locations": ["remote"],
        "has_resume": True,
    }


def _job(title, description):
    return {"title": title, "description": description, "location": "Remote", "tags": []}


class ShortAcronymTests(unittest.TestCase):
    def test_score_version_bumped_to_six(self):
        self.assertGreaterEqual(SCORE_VERSION, 6)

    def test_tokenize_keeps_acronyms(self):
        toks = tokenize("We need AI and ML skills for our PM and UX roles")
        for a in ("ai", "ml", "pm", "ux"):
            self.assertIn(a, toks)

    def test_tokenize_does_not_match_acronym_inside_word(self):
        self.assertNotIn("ai", tokenize("maintain the database"))
        self.assertNotIn("hr", tokenize("throughput metrics"))

    def test_skill_forms_keep_two_letter_acronym(self):
        self.assertIn("ai", skill_forms("AI"))
        self.assertIn("ml", skill_forms("ML"))
        self.assertIn("qa", skill_forms("QA"))

    def test_skill_forms_build_short_initialism(self):
        self.assertIn("ai", skill_forms("Artificial Intelligence"))

    def test_skill_parts_keep_acronym(self):
        self.assertEqual(skill_parts("AI"), ["AI"])

    def test_ai_skill_matches_ai_posting_not_maintain(self):
        prof = _profile(["AI"], ["AI Engineer"])
        ai_job = score_job(_job("AI Engineer", "Build AI systems"), prof)
        maintain_job = score_job(
            _job("Maintenance Engineer", "Maintain our systems"), prof
        )
        self.assertGreater(
            ai_job["reason"]["skills"]["score"],
            maintain_job["reason"]["skills"]["score"],
        )

    def test_job_keywords_keep_acronym(self):
        j = type("J", (), {"title": "PM", "description": "AI ML QA"})()
        toks = job_keywords(j)
        for a in ("ai", "ml", "qa", "pm"):
            self.assertIn(a, toks)


if __name__ == "__main__":
    unittest.main()
