"""Catalogues of visible texts (locales/en.json, locales/fr.json), shared with the interface."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .formats import LANGUAGES, count

LOCALES = Path(__file__).parent / "locales"


@lru_cache(maxsize=None)
def catalogue(lang: str) -> dict[str, str]:
    if lang not in LANGUAGES:
        raise ValueError(f"Unknown language: {lang}")
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def _fill(text: str, params: dict[str, object]) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str(params.get(m.group(1), m.group(0))), text)


def tr(lang: str, key: str, **params: object) -> str:
    return _fill(catalogue(lang)[key], params)


def trn(lang: str, key: str, n: int, **params: object) -> str:
    """``one|many`` or ``none|one|many``."""
    forms = catalogue(lang)[key].split("|")
    one = n < 2 if lang == "fr" else n == 1
    form = (forms[0] if n == 0 else forms[1] if one else forms[2]) if len(forms) == 3 else forms[0] if one else forms[1]
    return _fill(form, {"n": count(n, lang), **params})


def key_of(english: str) -> str:
    """Key of an English text of the catalogue."""
    return _index()[english]


@lru_cache(maxsize=1)
def _index() -> dict[str, str]:
    return {v: k for k, v in reversed(list(catalogue("en").items()))}


SCENARIOS = {"Capital calls +50%": "Capital calls +50 %", "Distributions withheld": "Distributions withheld", "Combined": "Combined"}


def scenario(name: str, lang: str) -> str:
    """The three standard scenarios have a name in each language; any other name is quoted as given."""
    return tr(lang, key_of(SCENARIOS[name])) if name in SCENARIOS else name
