from pathlib import Path

import pytest

from mahgetgrs_import.lib.settings import Settings, load_settings

CONFIG = Path(__file__).parent.parent / "config"


def test_the_repository_settings_load():
    s = load_settings(CONFIG)
    assert (s.download_attempts, s.wayback_attempts, s.archive_attempts) == (10, 5, 3)
    assert s.download_404_attempts == 3
    assert s.pause_seconds == (1.0, 1.0)


def test_attempts_override():
    s = Settings()
    assert s.attempts("download") == 10
    assert s.attempts("download", 13) == 13
    with pytest.raises(ValueError):
        s.attempts("crawl")


def test_legacy_fonts_by_name():
    s = Settings(legacy_fonts=("DV-TT", "Kruti Dev"))
    assert s.is_legacy_font("ABCDEE+DV-TTSurekh")
    assert s.is_legacy_font("kruti dev 010")
    assert not s.is_legacy_font("ABCDEE+Sakal Marathi")


def test_a_mistyped_setting_is_refused(tmp_path):
    (tmp_path / "settings.yml").write_text("download_attempt: 10\n")
    with pytest.raises(ValueError):
        load_settings(tmp_path)


def test_a_pause_under_one_second_is_refused(tmp_path):
    (tmp_path / "settings.yml").write_text("pause_seconds: [0, 2]\n")
    with pytest.raises(ValueError):
        load_settings(tmp_path)
