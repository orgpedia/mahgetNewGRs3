from pathlib import Path

import pytest

from mahgetgrs_import.lib.depts import Depts, normalize_name

CONFIG = Path(__file__).parent.parent / "config"

# Every spelling the listing table used, October 2020 to October 2026 (mahgetGR's rows, SPEC.md §2.1).
LISTED = {
    "Agriculture Department": "mahagri2026",
    "Agriculture Department (Since 24-June-2026)": "mahagri2026",
    "Agriculture, Dairy Development, Animal Husbandry and Fisheries Department": "mahagri",
    "Animal Husbandry, Dairy Development & Fisheries Department": "mahahdf2026",
    "General Administration Department": "mahadmin",
    "General Administration Department (From 24-June-2026)": "mahadmin",
    "Relief and Rehabilitation Department(Since 24-June-2026)": "mahrelief2026",
    "Revenue Department": "mahrev2026",
    "Revenue and Forest Department": "mahrev",
    "Soil & Water Conservation Department": "mahsoil",
    "Soil and Water Conservation Department (Since 24-June-2026)": "mahsoil",
    "Information Technology Department": "mahit",
    "गृह विभाग": "mahhome",
    "पाणीपुरवठा व स्वच्छता विभाग": "mahsanit",
}


@pytest.fixture(scope="module")
def depts():
    return Depts(CONFIG)


def test_53_departments_each_its_own_option(depts):
    assert len(depts.entries) == 53
    assert len(depts.by_option) == 53


@pytest.mark.parametrize("name,code", sorted(LISTED.items()))
def test_listed_names(depts, name, code):
    assert depts.code_for_name(name) == code


def test_spelling_noise_ignored(depts):
    assert depts.code_for_name("  Revenue   Department ") == "mahrev2026"
    assert depts.code_for_name("Soil &amp; Water Conservation Department") == "mahsoil"
    assert depts.code_for_name("Fin\u200dance Department") == "mahfin"  # zero-width joiners dropped
    assert normalize_name("a‍b") == "ab"


def test_unknown_name_is_not_guessed(depts):
    assert depts.code_for_name("Some New Department") is None
    assert depts.candidates("Some New Department") == []


def test_option_code(depts):
    assert depts.code_for_option("46") == "mahagri2026"
    assert depts.code_for_option("01") == "mahagri"
