"""Offline tests for the names alcohol_specs.py writes."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scrapers"))

import alcohol_specs  # noqa: E402

KNOWN = {"marlboro touch gray", "marlboro touch white", "parliament aqua blue", "parliament reserve"}


def names(raw, tuik=""):
    return [name for name, _, _ in alcohol_specs.products(raw, tuik, KNOWN)]


class NamesTest(unittest.TestCase):
    def test_one_bottle_is_written_one_way(self):
        for raw in ("70’lik Yeni Rakı Rezerv", "Yeni Rakı Rezerv 70 cl", "Yeni Rakı Rezerv | 70 cl | Şişe | 700 ml"):
            self.assertEqual(names(raw, "0211001"), ["Yeni Rakı Rezerv 70 cl"])

    def test_gin_and_vodka_of_one_brand_stay_apart(self):
        self.assertEqual(names("Gilbey's 70 cl", "0211002"), ["Gilbey's Votka 70 cl"])
        self.assertEqual(names("Gilbey's Gin 70 cl", "0"), ["Gilbey's Cin 70 cl"])

    def test_shared_lines_are_split(self):
        self.assertEqual(names("Marlboro Touch Blue / Gray / White", "0230101"),
                         ["Marlboro Touch Blue", "Marlboro Touch Gray", "Marlboro Touch White"])
        self.assertEqual(names("- Parliament Night Blue / Aqua Blue / Reserve", "0230101"),
                         ["Parliament Night Blue", "Parliament Aqua Blue", "Parliament Reserve"])
        self.assertEqual(names("Mistik (75 cl. Kırmızı-Beyaz-Roze)", "0212101"),
                         ["Mistik Kırmızı 75 cl", "Mistik Beyaz 75 cl", "Mistik Roze 75 cl"])

    def test_loose_tobacco_is_excluded(self):
        self.assertTrue(alcohol_specs.products("Tekel 2000 (1000 GR)", "0230101", KNOWN)[0][2])


if __name__ == "__main__":
    unittest.main()
