"""MathML (QUIC-308) - NEET chemistry/maths formulas survive the pipeline;
nothing dangerous comes in with them."""

import pytest

from question_normalizer import normalize_questions
from question_normalizer.sanitizer import sanitize

# NEET question 7107d218-6778-4050-88ef-76738621dc93 (Chemistry / Amines),
# as the WIRIS editor exported it. It used to come out as
# "C6H5NO2→Fe/HClA→273KNaNO2/HClB→283KH2OC 'C' is".
FORMULA = (
    '<math class="wrs_chemistry" xmlns="http://www.w3.org/1998/Math/MathML">'
    '<msub><mi mathvariant="normal">C</mi><mn>6</mn></msub>'
    '<msub><mi mathvariant="normal">H</mi><mn>5</mn></msub>'
    "<msub><mi>NO</mi><mn>2</mn></msub>"
    "<mover><mo>→</mo><mrow><mi>Fe</mi><mo>/</mo><mi>HCl</mi></mrow></mover>"
    '<mi mathvariant="normal">A</mi>'
    "<munderover><mo>→</mo>"
    '<mrow><mn>273</mn><mo><mspace width="1em"></mspace></mo><mi mathvariant="normal">K</mi></mrow>'
    "<mrow><msub><mi>NaNO</mi><mn>2</mn></msub><mo>/</mo><mi>HCl</mi></mrow>"
    "</munderover>"
    '<mi mathvariant="normal">B</mi>'
    "</math>"
)
QUESTION = f"<p>{FORMULA} 'C' is</p>"


def _normalize(html, answers=("a",)):
    out = normalize_questions(
        [{"QB_id": "q", "question": html, "answers": list(answers), "correct_answers": [0]}]
    )
    return out[0]


def test_neet_formula_survives_the_pipeline():
    assert _normalize(QUESTION)["question"] == QUESTION


def test_idempotent():
    once = _normalize(QUESTION)["question"]
    assert _normalize(once)["question"] == once


def test_formula_in_an_answer_survives():
    answer = '<math><msub><mi>H</mi><mn>2</mn></msub><mi>O</mi></math>'
    assert _normalize("<p>Water is</p>", [answer])["answers"][0] == answer


def test_fractions_roots_and_tables():
    html = (
        "<math><mfrac><mn>1</mn><mn>2</mn></mfrac><msqrt><mi>x</mi></msqrt>"
        "<mroot><mi>y</mi><mn>3</mn></mroot><msup><mi>e</mi><mn>2</mn></msup>"
        '<mtable><mtr><mtd columnalign="left"><mn>1</mn></mtd></mtr></mtable></math>'
    )
    assert sanitize(html) == html


@pytest.mark.parametrize(
    "evil, gone",
    [
        ('<math><mi onclick="alert(1)">x</mi></math>', "onclick"),
        ("<math><mi>x</mi><script>alert(1)</script></math>", "<script"),
        ('<math href="javascript:alert(1)"><mi>x</mi></math>', "javascript"),
        ('<math><mi xlink:href="javascript:alert(1)">x</mi></math>', "javascript"),
        # annotation-xml can switch the browser back to HTML inside <math>.
        (
            '<math><annotation-xml encoding="text/html"><img src=x onerror=alert(1)>'
            "</annotation-xml></math>",
            "onerror",
        ),
        ('<math><maction actiontype="statusline"><mi>x</mi></maction></math>', "maction"),
        # Known mutation-XSS shape (mglyph/style inside a table inside math).
        ("<math><mtext><table><mglyph><style><img src=x onerror=alert(1)>", "onerror"),
    ],
)
def test_attacks_inside_math_are_still_stripped(evil, gone):
    assert gone not in sanitize(evil).lower()
    assert gone not in _normalize(evil)["question"].lower()
