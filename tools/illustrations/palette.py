"""Warm-paper illustration palette, font stacks, and reusable SVG defs."""

from __future__ import annotations

INK = "#22201B"
PAPER = "#FBF8F1"
BG = "#F3EEE4"
COPPER = "#C36D3F"
COPPER_DEEP = "#9C5530"
COPPER_SOFT = "#F2D9C8"
BLUE = "#3E6F91"
BLUE_SOFT = "#D9E5ED"
SAGE = "#7D8C6F"
SAGE_SOFT = "#E1E7D8"
MUSTARD = "#DDAA4A"

SANS_FONT = "'DejaVu Sans', 'Liberation Sans', 'Noto Sans CJK SC', sans-serif"
MONO_FONT = "'DejaVu Sans Mono', 'Liberation Mono', 'Noto Sans Mono CJK SC', monospace"


def background_defs() -> str:
    """Return SVG pattern defs (dots, hatch, grain) for use inside ``<defs>``."""
    return (
        f'  <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">\n'
        f'    <circle cx="5" cy="5" r="1.7" fill="{COPPER}" fill-opacity="0.28"/>\n'
        f"  </pattern>\n"
        f'  <pattern id="hatch" width="12" height="12" patternUnits="userSpaceOnUse" '
        f'patternTransform="rotate(45)">\n'
        f'    <line x1="0" y1="0" x2="0" y2="12" stroke="{COPPER_SOFT}" stroke-width="1.5"/>\n'
        f"  </pattern>\n"
        f'  <pattern id="grain" width="32" height="32" patternUnits="userSpaceOnUse">\n'
        f'    <circle cx="4" cy="7" r="0.9" fill="{INK}" fill-opacity="0.07"/>\n'
        f'    <circle cx="17" cy="3" r="0.7" fill="{INK}" fill-opacity="0.06"/>\n'
        f'    <circle cx="25" cy="13" r="1" fill="{INK}" fill-opacity="0.07"/>\n'
        f'    <circle cx="10" cy="19" r="0.8" fill="{INK}" fill-opacity="0.06"/>\n'
        f'    <circle cx="21" cy="27" r="0.9" fill="{INK}" fill-opacity="0.07"/>\n'
        f'    <circle cx="30" cy="24" r="0.6" fill="{INK}" fill-opacity="0.06"/>\n'
        f"  </pattern>"
    )
