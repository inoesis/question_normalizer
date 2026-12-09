"""MathJax SVG -> MathML (QUIC-330). Fixtures are real JEE-main containers
(glyph <path> outlines stripped; they carry no formula information)."""

import json
from pathlib import Path

from question_normalizer import normalize_questions
from question_normalizer.mathjax_svg import to_mathml

FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "jee_mathjax_svg.json").read_text())


def _html(name):
    return FIXTURES[name]["html"]


def _answer(html):
    out = normalize_questions([{"QB_id": "q", "question": "Q", "answers": [html], "correct_answers": [0]}])
    return out[0]["answers"][0]


def test_option_made_only_of_mathjax_is_no_longer_blank():
    # fe1dac9d option 1: used to come out "" after sanitizing.
    # The source letters are upright (\\mathrm), so they stay upright.
    up = '<mi mathvariant="normal">'
    assert _answer(_html("pka_option_order")) == (
        f"<math><mrow>{up}a</mi></mrow><mo>&gt;</mo><mrow>{up}b</mi></mrow><mo>&gt;</mo>"
        f"<mrow>{up}c</mi></mrow><mo>&gt;</mo><mrow>{up}d</mi></mrow></math>"
    )


def test_bond_dashes_survive():
    # d55d8493 option 2: the "−" single bonds were inline SVGs and vanished.
    out = _answer(_html("bond_option"))
    assert out.count("<mo>−</mo>") == 5
    assert "COOH" in out


def _svg(body):
    return f'<mjx-container class="MathJax"><svg><g data-mml-node="math">{body}</g></svg></mjx-container>'


def _g(node, *codes, font="I"):
    uses = "".join(f'<use data-c="{c}" xlink:href="#MJX-TEX-{font}-{c}"></use>' for c in codes)
    return f'<g data-mml-node="{node}">{uses}</g>'


def test_math_italic_letters_become_plain_letters():
    # 1D450 is MATHEMATICAL ITALIC SMALL C; <mi> renders italic by itself.
    assert to_mathml(_svg(_g("mi", "1D450"))) == "<math><mi>c</mi></math>"


def test_upright_and_bold_letters_keep_their_font():
    assert to_mathml(_svg(_g("mi", "43", font="N"))) == '<math><mi mathvariant="normal">C</mi></math>'
    assert to_mathml(_svg(_g("mi", "1D405", font="B"))) == '<math><mi mathvariant="bold">F</mi></math>'


def test_square_root_has_no_second_radical_sign():
    # MathJax draws the surd as its own <mo> child of msqrt.
    svg = _svg(
        '<g data-mml-node="msqrt">' + _g("mo", "221A", font="N") + '<g transform="x">' + _g("mi", "1D465") + "</g></g>"
    )
    assert to_mathml(svg) == "<math><msqrt><mi>x</mi></msqrt></math>"


def test_subsup_scripts_in_mathml_order():
    # SVG draws base, superscript, subscript; MathML wants base, sub, sup.
    svg = _svg(
        '<g data-mml-node="msubsup">' + _g("mi", "1D465") + _g("mn", "32", font="N") + _g("mi", "1D456") + "</g>"
    )
    assert to_mathml(svg) == "<math><msubsup><mi>x</mi><mi>i</mi><mn>2</mn></msubsup></math>"


def test_menclose_without_notation_is_a_plain_group():
    assert to_mathml(_svg('<g data-mml-node="menclose">' + _g("mi", "1D465") + "</g>")) == (
        "<math><mrow><mi>x</mi></mrow></math>"
    )


def test_lone_surrogate_code_is_dropped():
    assert to_mathml(_svg(_g("mi", "D800") + _g("mi", "1D465"))).encode() == b"<math><mi></mi><mi>x</mi></math>"


def test_unclosed_container_does_not_swallow_following_text():
    text = '<mjx-container><svg><use data-c="61"></use></svg> KEEP ME ' + _svg(_g("mi", "1D44F"))
    out = to_mathml(text)
    assert "KEEP ME" in out and "<mi>b</mi>" in out


def test_uppercase_container_is_converted():
    assert to_mathml(_svg(_g("mi", "1D465")).replace("mjx-container", "MJX-CONTAINER")) == "<math><mi>x</mi></math>"


def test_fallback_path_converts_mathjax_too():
    from question_normalizer.pipeline import fallback_one

    out = fallback_one({"question": "Q", "answers": [_svg(_g("mi", "1D465"))], "correct_answers": [0]}, cause="x")
    assert out["answers"] == ["<math><mi>x</mi></math>"]


def test_stretched_arrow_is_one_arrow_not_two_glyphs():
    # MathJax draws a stretched → as arrowhead (2192) + scaled shaft (2190).
    out = to_mathml(_html("equilibrium_arrow"))
    assert "<mo>→</mo>" in out
    assert "←" not in out


def test_fraction_keeps_numerator_and_denominator():
    out = to_mathml(_html("fraction"))
    assert out.startswith("<math>") and "<mfrac>" in out


def test_mtext_keeps_its_words():
    out = to_mathml(_html("mtext"))
    assert "<mtext>" in out
    assert out.replace("<mtext></mtext>", "") != "<math></math>"


def test_unparseable_container_keeps_its_characters_and_words():
    broken = (
        '<mjx-container class="MathJax"><svg><use data-c="61"></use><use data-c="3E"></use>'
        "<text> Identify (P) </text></svg></mjx-container>"
    )
    assert to_mathml(broken) == "a&gt; Identify (P) "


def test_no_mathjax_is_untouched():
    assert to_mathml("<p>CH<sub>3</sub> plain</p>") == "<p>CH<sub>3</sub> plain</p>"


def test_idempotent_through_pipeline():
    once = _answer(_html("bond_option"))
    assert _answer(once) == once


def test_nothing_dangerous_comes_through():
    evil = (
        '<mjx-container class="MathJax"><svg onload="alert(1)"><g data-mml-node="math">'
        '<g data-mml-node="mi" onclick="x()"><use data-c="3C"></use></g>'
        '<g data-mml-node="script"><use data-c="61"></use></g></g></svg></mjx-container>'
    )
    out = _answer(evil)
    assert "onload" not in out and "onclick" not in out and "<script" not in out
    assert "<mi>&lt;</mi>" in out


def test_unknown_node_names_never_become_tags():
    evil = (
        '<mjx-container class="MathJax"><svg><g data-mml-node="math">'
        '<g data-mml-node="img src=x onerror=alert(1)"><g data-mml-node="mi"><use data-c="61"></use></g></g>'
        "</g></svg></mjx-container>"
    )
    assert to_mathml(evil) == "<math><mrow><mi>a</mi></mrow></math>"
