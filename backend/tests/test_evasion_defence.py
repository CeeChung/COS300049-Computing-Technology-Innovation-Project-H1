# 2.8 defence: look-alike letters and hidden characters are undone before the model sees the text

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "security" / "evasion"))

from app.ml import clean  # noqa: E402
from attacks import ATTACKS, apply_attack  # noqa: E402

ESSAY = ("Artificial intelligence is transforming the way people work and learn. However, it also raises "
         "important questions about trust, fairness and accountability. Many experts believe that clear "
         "rules will help society use these tools in a beneficial way.")

CHAR_ATTACKS = [a for a in ATTACKS if a != "paraphrase"]


@pytest.mark.parametrize("attack", CHAR_ATTACKS)
@pytest.mark.parametrize("rate", [0.05, 0.4])
def test_every_character_attack_is_undone(attack, rate):
    attacked, _ = apply_attack(attack, ESSAY, rate, seed=0)
    assert attacked != ESSAY
    assert clean.normalise_text(attacked) == clean.normalise_text(ESSAY)


def test_lookalikes_are_counted():
    attacked, n = apply_attack("cyrillic", ESSAY, 0.2, seed=0)
    assert clean.normalise_with_report(attacked)[1] == n


@pytest.mark.parametrize("text", [
    "I visited Hà Nội and ate phở with my friends.",
    "My grandmother said привет when we called her in Moscow.",
    "Он сказал, что придёт завтра.",
    "Καλημέρα, τι κάνεις σήμερα;",
    "Café, naïve and résumé keep their accents.",
])
def test_genuine_non_english_text_is_left_alone(text):
    out, n = clean.normalise_with_report(text)
    assert n == 0
    assert out == text


def test_plain_english_unchanged():
    assert clean.normalise_text("  Hello   world.\r\n\r\n\r\n\r\nBye.  ") == "Hello world.\n\nBye."


def test_api_warns_about_disguised_text(client):
    attacked, _ = apply_attack("cyrillic", ESSAY, 0.2, seed=0)
    r = client.post("/api/v1/detect", json={"text": attacked})
    assert r.status_code == 200
    assert any("disguised characters" in w for w in r.json()["warnings"])


def test_api_no_warning_for_clean_text(client):
    r = client.post("/api/v1/detect", json={"text": ESSAY})
    assert not any("disguised characters" in w for w in r.json()["warnings"])
