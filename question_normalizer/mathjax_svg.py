"""MathJax SVG output -> MathML (QUIC-330).

Some sources (JEE-main) were scraped after MathJax had already rendered the
page, so every formula arrives as ``<mjx-container><svg>…</svg></mjx-container>``
instead of TeX or MathML. The sanitizer drops ``<svg>``, which blanked whole
answer options and removed bonds/symbols from the rest.

The SVG still carries the formula: each ``<g data-mml-node="X">`` is MathML
element X, and each ``<use data-c="HEX">`` is one character. This rebuilds
the MathML (already allowlisted since QUIC-308) from that. If a container
can't be parsed, its characters are kept as plain text, so a formula is
never blanked.

Runs before the sanitizer; the output still goes through it.
"""

from __future__ import annotations

import html
import re
import unicodedata

from lxml import etree
from lxml import html as lxml_html

from . import config

# Stops at the next container's start, so an unclosed one can't swallow the text after it.
_CONTAINER_RE = re.compile(
    r"<mjx-container\b[^>]*>(?:(?!<mjx-container\b).)*?</mjx-container>", re.IGNORECASE | re.DOTALL
)
_PLAIN_RE = re.compile(r'data-c="([0-9A-Fa-f]+)"|<text\b[^>]*>([^<]*)</text>', re.IGNORECASE)
_VARIANT_RE = re.compile(r"MJX-TEX-([A-Z]+)-")

# MathJax-only node names -> MathML equivalents.
# menclose: the SVG keeps no notation, and MathML's default (longdiv) would be wrong.
_RENAME = {"TeXAtom": "mrow", "merror": "mrow", "menclose": "mrow"}
# Nodes whose content is characters, not child elements.
_LEAVES = {"mi", "mn", "mo", "ms", "mtext", "text"}

# A stretched symbol is drawn as pieces inside a nested <svg> (an arrowhead
# plus a scaled shaft, or a bracket's top/middle/bottom). Its first piece
# names the symbol; for tall brackets that piece maps back to the bracket.
_STRETCHY_FIRST = {
    "239B": "(",
    "239E": ")",
    "23A1": "[",
    "23A4": "]",
    "23A7": "{",
    "23AB": "}",
}
# MathJax font of a glyph (from its xlink:href) -> mathvariant on <mi>. A lone
# <mi> letter renders italic by default; upright chemical symbols must not.
_MI_VARIANT = {"N": "normal", "B": "bold", "BI": "bold-italic"}


def _char(code: str) -> str:
    try:
        c = chr(int(code, 16))
    except (ValueError, OverflowError):
        return ""
    if 0xE000 <= ord(c) <= 0xF8FF or 0xD800 <= ord(c) <= 0xDFFF:  # glyph pieces / lone surrogates
        return ""
    # Math italic/bold letters (𝑐, 𝐎, ℎ) -> plain letters; <mi> renders italic itself.
    if unicodedata.name(c, "").startswith(("MATHEMATICAL ", "PLANCK CONSTANT")):
        return unicodedata.normalize("NFKC", c)
    return c


def _leaf_text(el) -> str:
    codes = [u.get("data-c") for u in el.iter("use") if u.get("data-c")]
    stretched = any(s is not el for s in el.iter("svg"))
    if codes and stretched:
        return _STRETCHY_FIRST.get(codes[0].upper()) or _char(codes[0])
    if codes:
        return "".join(_char(c) for c in codes)
    return "".join(t.text_content() for t in el.iter("text")).strip()


def _mml_children(el):
    """The MathML children of ``el``, looking through layout-only wrappers
    (<g transform>, nested <svg>, <rect> bars)."""
    for c in el:
        if c.get("data-mml-node") is not None:
            yield c
        else:
            yield from _mml_children(c)


def _mi_attrs(el) -> str:
    variants = {m.group(1) for u in el.iter("use") if (m := _VARIANT_RE.search(u.get("xlink:href") or ""))}
    variant = _MI_VARIANT.get(variants.pop()) if len(variants) == 1 else None
    return f' mathvariant="{variant}"' if variant else ""


def _convert(el) -> str:
    node = el.get("data-mml-node")
    tag = _RENAME.get(node, node)
    if tag not in config.MATHML_TAGS and node != "text":
        tag = "mrow"  # tag names never come from source data
    if node in _LEAVES:
        tag = "mtext" if node == "text" else tag
        attrs = _mi_attrs(el) if tag == "mi" else ""
        return f"<{tag}{attrs}>{html.escape(_leaf_text(el), quote=False)}</{tag}>"
    if node == "mspace":
        return '<mspace width="0.5em"></mspace>'  # SVG keeps no width; a small gap
    kids = list(_mml_children(el))
    if node == "msqrt":  # the radical sign is drawn as its own <mo> child
        kids = [k for k in kids if not (k.get("data-mml-node") == "mo" and _leaf_text(k) == "√")]
    if node == "msubsup" and len(kids) == 3:  # SVG draws base, sup, sub; MathML wants base, sub, sup
        kids = [kids[0], kids[2], kids[1]]
    return f"<{tag}>{''.join(_convert(k) for k in kids)}</{tag}>"


def _plain(container: str) -> str:
    """Last resort: the formula's characters and words, in order."""
    parts = (_char(code) if code else words for code, words in _PLAIN_RE.findall(container))
    return html.escape("".join(parts), quote=False)


def _replace(m: re.Match[str]) -> str:
    container = m.group(0)
    try:
        root = lxml_html.fragment_fromstring(container)
        math = next((g for g in root.iter("g") if g.get("data-mml-node") == "math"), None)
        if math is None:
            return _plain(container)
        out = _convert(math)
        if root.get("display") == "true":
            out = out.replace("<math>", '<math display="block">', 1)
        return out
    except (etree.ParserError, ValueError, RecursionError):
        return _plain(container)


def to_mathml(text: str) -> str:
    """Replace every MathJax SVG container in ``text`` with MathML. No-op
    (and cheap) when there is none. Idempotent."""
    if not text or "mjx-container" not in text.lower():
        return text
    return _CONTAINER_RE.sub(_replace, text)
