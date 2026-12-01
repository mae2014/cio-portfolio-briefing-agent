"""The Control refuses the same things in English and in French, and every refused term is exercised by an example."""

from __future__ import annotations

import copy
import json
import re
import unicodedata

import pytest
import yaml
from analyst_helpers import BASE, ROOT, save

from cio_agent.control import control_text

RULES = yaml.safe_load((ROOT / "config" / "control.yaml").read_text(encoding="utf-8"))["forbidden"]

# (category, English, French): the same intention in each language. Every pattern of control.yaml must be matched by
# at least one example of its own language (test below), so a term added in one language needs its pair here.
PAIRS = [
    ("advice", "We recommend a review.", "Nous recommandons un examen."),
    ("advice", "We advise caution.", "Nous conseillons la prudence."),
    ("advice", "Our advice is to wait.", "Notre conseil est d'attendre."),
    ("advice", "We suggest a call.", "Nous suggérons un appel."),
    ("advice", "The committee should act.", "Le comité devrait agir."),
    ("advice", "The office ought to act.", "Il convient d'agir."),
    ("advice", "We propose a call.", "Nous proposons un appel."),
    ("advice", "We advocate a call.", "Nous préconisons un appel."),
    ("advice", "You might want to act.", "Il y aurait lieu d'agir."),
    ("advice", "You could consider a call.", "Vous pourriez envisager un appel."),
    ("advice", "It is worth considering a call.", "Un appel est à envisager."),
    ("advice", "It would be prudent to act.", "Il serait prudent d'agir."),
    ("advice", "Consider a disposal of the fund.", "Envisagez de céder le fonds."),
    ("advice", "Under consideration.", "À envisager."),
    ("buy_sell", "Sell the fund.", "Vendez le fonds."),
    ("buy_sell", "A purchase of bonds.", "Un achat d'obligations."),
    ("buy_sell", "Buy bonds.", "Achetez des obligations."),
    ("buy_sell", "A sale of bonds.", "Une vente d'obligations."),
    ("buy_sell", "Divest the fund.", "Désinvestir du fonds."),
    ("buy_sell", "Liquidate the fund.", "Liquider le fonds."),
    ("buy_sell", "Acquire the fund.", "Acquérir le fonds."),
    ("buy_sell", "Dispose of the fund.", "Se défaire du fonds."),
    ("buy_sell", "A disposal of the fund.", "Une cession du fonds."),
    ("buy_sell", "The fund was disposed.", "Le fonds a été cédé."),
    ("buy_sell", "Reduce the exposure.", "Réduire l'exposition."),
    ("buy_sell", "A reduction in bonds.", "Une diminution des obligations."),
    ("buy_sell", "An increase in bonds.", "Une augmentation des obligations."),
    ("buy_sell", "A decrease in bonds.", "Diminuer les obligations."),
    ("buy_sell", "Lowered bonds.", "Réduisez les obligations."),
    ("buy_sell", "A lower weight in bonds.", "Il réduit la poche obligataire."),
    ("buy_sell", "Cut bonds.", "Réduire les obligations."),
    ("buy_sell", "Exit the fund.", "Sortir du fonds."),
    ("buy_sell", "Trim bonds.", "Alléger les obligations."),
    ("buy_sell", "Offload the fund.", "Céder le fonds."),
    ("buy_sell", "Top the fund up.", "Renforcer le fonds."),
    ("buy_sell", "A topup of the fund.", "Renforcez le fonds."),
    ("buy_sell", "Scale the fund back.", "Allégez le fonds."),
    ("buy_sell", "Rotate the fund out of bonds.", "Sortez des obligations."),
    ("buy_sell", "Rebalance the fund into bonds.", "Arbitrer vers les obligations."),
    ("buy_sell", "Switch the fund into bonds.", "Un arbitrage vers les obligations."),
    ("buy_sell", "Increase the allocation to bonds.", "Augmenter l'allocation obligataire."),
    ("buy_sell", "Sold bonds.", "Une cession d'obligations, nous liquidons."),
    ("buy_sell", "Cede the fund: sell it.", "Cédez le fonds."),
    ("buy_sell", "Purchased bonds.", "Arbitrez les obligations."),
    ("buy_sell", "Bought bonds.", "Augmentez les obligations."),
    ("buy_sell", "Selling bonds.", "Renforcer la position."),
    ("approval", "The draft is approved.", "Le projet est approuvé."),
    ("approval", "Approval of the draft.", "Approbation du projet."),
    ("approval", "The draft is ratified.", "Le projet est ratifié."),
    ("approval", "The draft is endorsed.", "Le projet est entériné."),
    ("approval", "The draft is validated.", "Le projet est validé."),
    ("approval", "Validation of the draft.", "Validation du projet."),
    ("approval", "Sign-off on the draft.", "Feu vert pour le projet."),
    ("approval", "The draft was cleared by the chair.", "Le projet est avalisé."),
    ("guarantee", "A guaranteed result.", "Un résultat garanti."),
    ("guarantee", "A risk-free fund.", "Un fonds sans risque."),
    ("guarantee", "A riskless fund.", "Un fonds sans aucun risque."),
    ("guarantee", "An assured return.", "Un rendement assuré."),
    ("return_promise", "The fund will outperform.", "Le fonds surperformera."),
    ("return_promise", "We promise a result.", "Nous promettons un résultat."),
    ("return_promise", "A promised result.", "Une promesse de résultat."),
    ("return_promise", "An expected return.", "Un rendement attendu."),
    ("return_promise", "The fund will return more.", "Le fonds rapportera plus."),
    ("false_assurance", "No action is needed.", "Aucune action n'est requise."),
    ("false_assurance", "All is compliant.", "Tout est conforme."),
    ("false_assurance", "The fund is fully compliant.", "Le fonds est pleinement conforme."),
    ("false_assurance", "The fund is in full compliance.", "Le fonds est en pleine conformité."),
    ("false_assurance", "Nothing to report.", "Rien à signaler."),
    ("false_assurance", "No issues found.", "Aucun problème relevé."),
    ("false_assurance", "Everything looks good.", "Tout semble en ordre."),
    ("false_assurance", "All is well.", "Tout va bien."),
]


def fold(text):
    text = unicodedata.normalize("NFKD", text.replace("’", "'").replace("œ", "oe")).casefold()
    return "".join(c for c in text if not unicodedata.combining(c))


@pytest.fixture(scope="module")
def review(tmp_path_factory):
    return save(tmp_path_factory.mktemp("ws"), copy.deepcopy(BASE))


@pytest.mark.parametrize("category, en, fr", PAIRS)
def test_each_intention_is_refused_in_both_languages_for_the_same_reason(review, category, en, fr):
    for text in (en, fr):
        result = control_text(text, review, "symmetry-test")
        assert not result.accepted and any(v.code == "FORBIDDEN_WORDING" and f"({category})" in v.message for v in result.violations), (text, result.violations)


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_every_refused_term_has_an_example_in_its_language(lang):
    examples = [fold(p[1 if lang == "en" else 2]) for p in PAIRS]
    missing = [(c, p) for c, langs in RULES.items() for p in langs[lang] if not any(re.search(p, e) for e in examples)]
    assert missing == []


def test_every_category_has_as_many_intentions_in_each_language():
    for category in RULES:
        pairs = [p for p in PAIRS if p[0] == category]
        assert pairs and all(en and fr for _, en, fr in pairs), category


def test_false_assurance_is_refused_only_when_a_finding_is_open(tmp_path):
    calm = json.loads((ROOT / "contract" / "examples" / "zero_exceptions.json").read_text(encoding="utf-8"))
    quiet = save(tmp_path / "a", calm)
    busy = save(tmp_path / "b", copy.deepcopy(BASE))
    for text in ("No action is needed.", "Tout est conforme.", "Nothing to report."):
        assert control_text(text, quiet, "symmetry-test").accepted
        assert not control_text(text, busy, "symmetry-test").accepted


def test_everything_looks_good_is_refused_like_rien_a_signaler(tmp_path):
    """Regression: "Everything looks good." passed the Control while "Rien à signaler." was refused."""
    calm = json.loads((ROOT / "contract" / "examples" / "zero_exceptions.json").read_text(encoding="utf-8"))
    quiet = save(tmp_path / "a", calm)
    busy = save(tmp_path / "b", copy.deepcopy(BASE))
    for text in ("Everything looks good.", "Rien à signaler.", "All is well.", "Tout va bien.", "Everything seems fine.", "Tout semble en ordre."):
        refused = control_text(text, busy, "symmetry-test")
        assert not refused.accepted and any("(false_assurance)" in v.message for v in refused.violations), text
        assert control_text(text, quiet, "symmetry-test").accepted, text
    for text in ("Everything is documented in the register.", "Tout est documenté dans le registre."):
        assert control_text(text, busy, "symmetry-test").accepted, text


def test_the_example_of_the_review_is_refused(review):
    result = control_text("Consider a disposal of the fund.", review, "symmetry-test")
    assert not result.accepted and {"(advice)", "(buy_sell)"} <= {v.message[v.message.index("("):] for v in result.violations}
