"""Unit tests for the heuristic language filter (backend/language_filter.py)."""
import unittest

from backend.language_filter import (
    is_non_english_text,
    requires_non_english,
    should_drop,
)


class RequiresNonEnglishTests(unittest.TestCase):
    def test_drops_explicit_german_requirement(self):
        for text in (
            "Fluent German required for this role.",
            "Deutsch C1 erforderlich",
            "You must speak German",
            "German is a must",
            "Native German speaker needed",
            "Fluency in German (C1 level) required",
        ):
            self.assertTrue(requires_non_english(text), text)

    def test_drops_french_requirement(self):
        for text in (
            "Maîtrise du français exigée",
            "Français courant requis",
            "Fluent French required",
            "You must be fluent in French",
        ):
            self.assertTrue(requires_non_english(text), text)

    def test_drops_dutch_and_nordic_requirements(self):
        for text in (
            "Nederlands vereist",
            "Flytende norsk er nødvendig",
            "Fluent Dutch is required",
            "Flytande svenska krävs",
            "Sujuva suomi vaaditaan",
        ):
            self.assertTrue(requires_non_english(text), text)

    def test_keeps_english_only(self):
        for text in (
            "Fluent English required.",
            "English is the working language.",
            "Strong written and spoken English.",
            "Product manager, fully remote, worldwide.",
        ):
            self.assertFalse(requires_non_english(text), text)

    def test_keeps_other_language_as_a_plus(self):
        for text in (
            "German is a plus, English is the working language.",
            "French would be an asset but not required.",
            "Knowledge of German is a nice-to-have.",
            "Dutch is optional — we work in English.",
            "German is not required for this position.",
        ):
            self.assertFalse(requires_non_english(text), text)

    def test_german_speaking_title_counts_as_requirement(self):
        self.assertTrue(requires_non_english("German-speaking Product Manager (Berlin)"))


class IsNonEnglishTextTests(unittest.TestCase):
    def test_detects_french_posting(self):
        text = (
            "Nous recherchons un ingénieur système sénior pour notre équipe à "
            "Berne. Vous travaillerez avec des technologies de virtualisation "
            "et d'infrastructure. Une expérience avec les serveurs est exigée."
        )
        self.assertTrue(is_non_english_text(text))

    def test_detects_german_posting(self):
        text = (
            "Wir suchen einen erfahrenen Produktmanager für unser Team in Zürich. "
            "Sie arbeiten mit unseren Kunden und entwickeln die Produktstrategie "
            "weiter. Eine abgeschlossene Ausbildung ist von Vorteil."
        )
        self.assertTrue(is_non_english_text(text))

    def test_keeps_english_posting(self):
        text = (
            "We are looking for a senior product manager to join our team in "
            "Lisbon. You will work with customers and own the product strategy. "
            "Experience with B2B SaaS is a plus."
        )
        self.assertFalse(is_non_english_text(text))

    def test_short_text_is_not_judged(self):
        # Too short to judge: never drop on the non-English-text rule alone.
        self.assertFalse(is_non_english_text("Ingénieur système"))


class ShouldDropTests(unittest.TestCase):
    def test_combined_rule(self):
        self.assertTrue(should_drop("Fluent German required"))
        self.assertFalse(should_drop("English required, German is a plus"))
        self.assertTrue(
            should_drop(
                "Nous recherchons un ingénieur système sénior pour notre équipe à "
                "Berne. Vous travaillerez avec des technologies de virtualisation."
            )
        )


if __name__ == "__main__":
    unittest.main()
