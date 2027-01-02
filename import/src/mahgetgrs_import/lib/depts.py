"""The departments (config/depts.yml, config/depts-new.yml), keyed by our code.

The portal's dropdown is read by its option code, never its text (SPEC.md §5.1); the listing table names a
department in many spellings, each listed in its entry's ``names_listed`` (SPEC.md §5.2). A name on two
departments is never guessed.
"""

from __future__ import annotations

import html
import re
import unicodedata
from pathlib import Path

import yaml

DEPTS_FILES = ("depts.yml", "depts-new.yml")
_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"))


def normalize_name(name: str | None) -> str:
    text = html.unescape(name or "")
    text = unicodedata.normalize("NFC", text).translate(_ZERO_WIDTH)
    return re.sub(r"\s+", " ", text).strip()


def _name_key(name: str | None) -> str:
    return normalize_name(name).casefold()


class DeptsError(Exception):
    pass


class Depts:
    def __init__(self, config_dir: str | Path = "import/config"):
        self.config_dir = Path(config_dir)
        self.entries: dict[str, dict] = {}
        for file_name in DEPTS_FILES:
            data = yaml.safe_load((Path(config_dir) / file_name).read_text(encoding="utf-8")) or {}
            for code, entry in data.items():
                if code in self.entries:
                    raise DeptsError(f"{code} in two depts files")
                self.entries[code] = entry
        self.by_option: dict[str, str] = {}
        self._names: dict[str, set[str]] = {}
        for code, entry in self.entries.items():
            option = str(entry.get("form_option", ""))
            if option in self.by_option:
                raise DeptsError(f"form_option {option} on {self.by_option[option]} and {code}")
            self.by_option[option] = code
            for name in [entry.get("name_en", ""), *entry.get("names_listed", [])]:
                if name:
                    self._names.setdefault(_name_key(name), set()).add(code)

    def codes(self) -> list[str]:
        return sorted(self.entries)

    def code_for_option(self, option: str) -> str | None:
        return self.by_option.get(str(option))

    def candidates(self, listed_name: str | None) -> list[str]:
        return sorted(self._names.get(_name_key(listed_name), ()))

    def option_of(self, code: str) -> str:
        return f"{int(self.entries[code]['form_option']):02d}"

    def ending_of(self, code: str, unique_code: str) -> str:
        """The two digits a department's codes end in: its portal option, or for a code made since a day (its first
        eight digits) the ``code_ending_since`` of its entry (Marketing and Textiles, exchanged on the new site)."""
        since = self.entries[code].get("code_ending_since") or {}
        days = [d for d in since if str(d).replace("-", "") <= unique_code[:8]]
        return f"{int(since[max(days)]):02d}" if days else self.option_of(code)

    def code_for(self, listed_name: str | None, unique_code: str | None = None) -> str | None:
        """Our code for a listed name; a name on two departments (on purpose: Marketing and Textiles, whose English
        labels the site swaps) is settled by the code's last two digits, its department's portal option."""
        codes = self.candidates(listed_name)
        if len(codes) == 1:
            return codes[0]
        digits = re.sub(r"\D", "", unique_code or "")
        fits = [c for c in codes if len(digits) == 18 and self.ending_of(c, digits) == digits[-2:]]
        return fits[0] if len(fits) == 1 else None

    def code_for_name(self, listed_name: str | None) -> str | None:
        """Our code for a name as the listing shows it; None if no department or more than one has it."""
        codes = self.candidates(listed_name)
        return codes[0] if len(codes) == 1 else None
