"""Every UI string exists in all three languages and keeps its {placeholders}."""
from __future__ import annotations

import re

from app import i18n
from app.i18n_ku import KU


def test_kurdish_is_complete_and_keeps_placeholders():
    assert set(i18n.S) == set(KU), (set(i18n.S) ^ set(KU))
    ph = lambda s: sorted(re.findall(r"\{\w+\}", s))  # noqa: E731
    for k, (fa, en) in i18n.S.items():
        assert ph(fa) == ph(en) == ph(KU[k]), k


def test_language_switch_and_digits():
    try:
        i18n.set_language("ckb")
        assert i18n.is_rtl() and i18n.t("nav.search") == KU["nav.search"]
        assert i18n.num(1234) == "١٬٢٣٤"
        i18n.set_language("en")
        assert not i18n.is_rtl() and i18n.num(1234) == "1,234"
        i18n.set_language("xx")                 # unknown -> Persian
        assert i18n.language() == "fa" and i18n.num(12) == "۱۲"
    finally:
        i18n.set_language("fa")
