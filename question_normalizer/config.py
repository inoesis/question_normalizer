"""Allowlists and constants shared by the pipeline stages.

These are data, not code. Extending the allowed markup is a config change.
"""

from __future__ import annotations

# ── Stage 2: tag allowlist ──────────────────────────────────────────────────
ALLOWED_TAGS: frozenset[str] = frozenset(
    {
        "div",
        "span",
        "p",
        "br",
        "b",
        "strong",
        "i",
        "em",
        "u",
        "sub",
        "sup",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "ul",
        "ol",
        "li",
        "img",
    }
)

# MathML (QUIC-308): NEET chemistry/maths formulas come as MathML (WIRIS
# editor output). Without these the sanitizer kept only the text inside,
# glued together ("C6H5NO2→Fe/HClA→273K..."). Presentation tags only -
# annotation-xml, maction and mglyph/malignmark stay out: annotation-xml can
# switch the parser back to HTML inside <math>, and the others are known
# mutation-XSS vectors. <annotation> holds editor source text; browsers don't
# show it.
MATHML_TAGS: frozenset[str] = frozenset(
    {
        "math",
        "mi",
        "mn",
        "mo",
        "ms",
        "mtext",
        "mspace",
        "mrow",
        "msub",
        "msup",
        "msubsup",
        "mover",
        "munder",
        "munderover",
        "mfrac",
        "msqrt",
        "mroot",
        "mstyle",
        "mpadded",
        "mphantom",
        "menclose",
        "mtable",
        "mtr",
        "mtd",
        "semantics",
        "annotation",
    }
)
ALLOWED_TAGS = ALLOWED_TAGS | MATHML_TAGS

# Per-tag attribute allowlist. The implicit global allow is `style` (handled
# below). Tags not listed here get no attributes beyond `style`.
ALLOWED_ATTRIBUTES: dict[str, list[str]] = {
    "*": ["style"],
    "img": ["src", "alt", "loading", "width", "height", "style"],
    "th": ["colspan", "rowspan", "style"],
    "td": ["colspan", "rowspan", "style"],
    # MathML (QUIC-308): layout attributes only - no href/src/event handlers.
    "math": ["xmlns", "display", "class", "style"],
    "mi": ["mathvariant", "style"],
    "mn": ["mathvariant", "style"],
    "mo": ["mathvariant", "stretchy", "fence", "separator", "style"],
    "mtext": ["mathvariant", "style"],
    "mspace": ["width", "height", "depth", "style"],
    "mfrac": ["linethickness", "style"],
    "mstyle": ["displaystyle", "scriptlevel", "mathvariant", "style"],
    "menclose": ["notation", "style"],
    "mtd": ["columnalign", "style"],
}

# Allowed schemes for any URL-bearing attribute (notably img.src). data:image
# is permitted so base64 placeholders survive sanitization.
ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https", "data"})

# Allowed CSS properties for inline style attributes. Anything outside this
# list is dropped at sanitization time (Stage 2).
ALLOWED_CSS_PROPERTIES: frozenset[str] = frozenset(
    {
        "color",
        "background",
        "background-color",
        "border",
        "border-left",
        "border-right",
        "border-top",
        "border-bottom",
        "border-radius",
        "border-collapse",
        "padding",
        "padding-left",
        "padding-right",
        "padding-top",
        "padding-bottom",
        "margin",
        "margin-left",
        "margin-right",
        "margin-top",
        "margin-bottom",
        "font-size",
        "font-weight",
        "font-style",
        "font-family",
        "line-height",
        "letter-spacing",
        "text-align",
        "vertical-align",
        "width",
        "max-width",
        "min-width",
        "height",
        "max-height",
        "display",
        "white-space",
    }
)

# Always stripped tags. Bleach removes them by virtue of not being in
# ALLOWED_TAGS, but we list these to keep intent visible.
ALWAYS_STRIPPED_TAGS: frozenset[str] = frozenset({"script", "style", "iframe", "object", "embed"})

# Event-handler attribute prefix (any `on*` attribute is dropped).
EVENT_HANDLER_PREFIX = "on"

# Strict 3-key output. The spec flags this as up-for-review; default is
# False (preserve metadata like `render_type`, `QB_id`).
STRICT_OUTPUT_KEYS: bool = False

# Library logger name. Per spec the library never configures handlers.
LOGGER_NAME = "question_normalizer"
