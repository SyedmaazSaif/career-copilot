"""The ATS CV layout renders readable, machine-parseable PDF and Word files.

Uses an invented person -- no real user's details belong in the repo.
"""
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from backend import ats_cv, cv_generator

CV = {
    "name": "Jane Example",
    "title": "Product Manager — Payments & Platforms",
    "contact": "Lisbon, Portugal  |  +351 000 000 000  |  jane@example.com",
    "contact2": "jane.example  |  linkedin.com/in/jane-example",
    "availability": "Open to remote roles",
    "summary": "Product manager with 7 years across payments and marketplaces.",
    "skills_by_cat": [("Product", ["Roadmaps", "Discovery"]), ("Tools", ["SQL", "Figma"])],
    "experiences": [
        {"role": "Product Manager", "company": "Acme Pay", "location": "Remote",
         "dates": "Jan 2023 – Present", "context": "A payments start-up.",
         "bullets": ["Grew checkout conversion 12% through pricing tests.",
                     "Launched a wallet used by 40K+ customers."]},
    ],
    "education": [{"degree": "BSc Economics", "school": "Example University", "location": "Lisbon", "dates": "2016"}],
    "certifications": [{"name": "Scrum Product Owner", "issuer": "Scrum.org", "date": "2021"}],
    "languages": ["English (Fluent)"],
}


class RenderTests(unittest.TestCase):
    def test_pdf_text_is_ats_readable(self):
        from pypdf import PdfReader

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cv.pdf"
            ats_cv.build_pdf(CV, path)
            text = "\n".join(p.extract_text() for p in PdfReader(str(path)).pages)
        # letter-spaced name must still read as words, not "J A N E"
        self.assertIn("JANE EXAMPLE", text.replace(" ", " "))
        for heading in ("PROFESSIONAL SUMMARY", "CORE COMPETENCIES", "PROFESSIONAL EXPERIENCE",
                        "EDUCATION & CERTIFICATIONS"):
            self.assertIn(heading, text)
        self.assertIn("Grew checkout conversion 12%", text)
        # reading order: summary before experience before education
        self.assertLess(text.index("PROFESSIONAL SUMMARY"), text.index("PROFESSIONAL EXPERIENCE"))
        self.assertLess(text.index("PROFESSIONAL EXPERIENCE"), text.index("EDUCATION"))

    def test_docx_has_sections_and_bullets(self):
        import docx

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cv.docx"
            ats_cv.build_docx(CV, path)
            doc = docx.Document(str(path))
        paras = [p.text for p in doc.paragraphs]
        self.assertEqual(paras[0], "JANE EXAMPLE")
        self.assertIn("PROFESSIONAL EXPERIENCE", paras)
        self.assertTrue(any(p.startswith("Grew checkout") for p in paras))
        bullets = [p for p in doc.paragraphs if p.style.name == "List Bullet"]
        self.assertEqual(len(bullets), 2)

    def test_metrics_are_bolded(self):
        m = ats_cv.bold_metrics_markup("Grew revenue 6x to PKR 14M at 11% and 44M+ users")
        for token in ("6x", "PKR 14M", "11%", "44M+"):
            self.assertIn(f"<b>{token}</b>", m)
        self.assertIn("&amp;", ats_cv.bold_metrics_markup("P&L"))


class WordingTests(unittest.TestCase):
    def test_tidy_bullet(self):
        self.assertEqual(cv_generator.tidy_bullet("• - led the launch of x  "), "Led the launch of x.")
        self.assertEqual(cv_generator.tidy_bullet("Owned roadmap;"), "Owned roadmap.")

    def test_polish_keeps_original_when_numbers_change(self):
        fake = {"bullets": ["Spearheaded growth of 99%.", "Built the KPI framework."]}
        with mock.patch.object(cv_generator.llm, "generate_json", return_value=(fake, None)):
            out = cv_generator.polish_bullets(
                ["grew revenue 12%", "built kpi framework"], current=False, use_ai=True
            )
        self.assertEqual(out, ["Grew revenue 12%.", "Built the KPI framework."])

    def test_polish_without_ai_only_tidies(self):
        out = cv_generator.polish_bullets(["did a thing"], current=True, use_ai=False)
        self.assertEqual(out, ["Did a thing."])

    def test_group_skills_never_invents(self):
        skills = [NS(name=n, category="") for n in ["SQL", "Figma", "Roadmaps", "Discovery", "Pricing", "Jira"]]
        fake = {"groups": [
            {"heading": "Product", "skills": ["Roadmaps", "Discovery", "Pricing", "Kubernetes"]},
            {"heading": "Tools", "skills": ["sql", "Figma"]},
        ]}
        with mock.patch.object(cv_generator.llm, "generate_json", return_value=(fake, None)):
            groups = dict(cv_generator.group_skills(skills, use_ai=True))
        self.assertEqual(groups["Product"], ["Roadmaps", "Discovery", "Pricing"])  # no Kubernetes
        self.assertEqual(groups["Tools"], ["SQL", "Figma"])
        self.assertEqual(groups["Other"], ["Jira"])  # nothing dropped

    def test_user_categories_are_kept(self):
        skills = [NS(name="SQL", category="Tools"), NS(name="Roadmaps", category="Product")]
        self.assertEqual(cv_generator.group_skills(skills, use_ai=True),
                         [("Tools", ["SQL"]), ("Product", ["Roadmaps"])])


if __name__ == "__main__":
    unittest.main()
