"""Translation file parity and required key tests."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

TRANSLATIONS_DIR = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "menstruation"
    / "translations"
)


def flatten_keys(value: dict, prefix: str = "") -> set[str]:
    """Return dotted leaf keys for one translation document."""
    keys: set[str] = set()
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict):
            keys.update(flatten_keys(item, path))
        else:
            keys.add(path)
    return keys


class TranslationTests(unittest.TestCase):
    """Keep English and Korean translation files structurally aligned."""

    def setUp(self) -> None:
        self.en = json.loads((TRANSLATIONS_DIR / "en.json").read_text("utf-8"))
        self.ko = json.loads((TRANSLATIONS_DIR / "ko.json").read_text("utf-8"))

    def test_language_files_have_identical_keys(self) -> None:
        en_keys = flatten_keys(self.en)
        ko_keys = flatten_keys(self.ko)
        self.assertEqual(en_keys, ko_keys)
        self.assertTrue(en_keys)

    def test_required_exception_keys_exist(self) -> None:
        expected = {
            "start_in_future",
            "start_too_old",
            "end_in_future",
            "end_before_start",
            "period_too_long",
            "period_already_ongoing",
            "no_ongoing_period",
            "ongoing_replace_forbidden",
            "period_not_found",
            "profile_not_found",
            "profile_not_loaded",
        }
        for language in (self.en, self.ko):
            self.assertEqual(set(language["exceptions"]), expected)

    def test_service_text_lives_in_translations(self) -> None:
        for language in (self.en, self.ko):
            services = language["services"]
            self.assertEqual(set(services), {"record_period", "delete_period"})
            for key, service in services.items():
                with self.subTest(service=key):
                    self.assertTrue(service["name"])
                    self.assertTrue(service["description"])
                    for field in service["fields"].values():
                        self.assertTrue(field["name"])
                        self.assertTrue(field["description"])

    def test_new_entity_and_option_keys_exist(self) -> None:
        for language in (self.en, self.ko):
            self.assertTrue(language["entity"]["date"]["period_start"]["name"])
            self.assertTrue(language["options"]["step"]["init"]["description"])
            self.assertTrue(
                language["entity"]["sensor"]["average_cycle_length"][
                    "state_attributes"
                ]["intervals_used"]["name"]
            )


if __name__ == "__main__":
    unittest.main()
