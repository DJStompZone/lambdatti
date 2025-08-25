"""
SZBadge — a defensive, dependency-free text→SVG badge API for AWS Lambda.

Routes
------
1) Path mode:
   /badge/<label>/<message>?color=<hex>&labelColor=<hex>&style=<flat|plastic>&scale=<1-3>
2) Query mode:
   /badge?label=<...>&message=<...>&color=<hex>&labelColor=<hex>&style=<...>&scale=<...>

Author: DJ Stomp <85457381+DJStompZone@users.noreply.github.com>
License: MIT
Repo: https://github.com/djstompzone/szbadge
PyPi: https://pypi.org/project/szbadge/
"""
from __future__ import annotations

import importlib.metadata
import json
import logging
import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from urllib.parse import unquote_plus

version = {importlib.metadata.version("szbadge") or "dev"}

# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------

@dataclass(frozen=True)
class AppLimits:
    """Centralized input and rendering limits."""
    max_label_len: int = 128
    max_message_len: int = 256
    min_scale: int = 1
    max_scale: int = 3
    default_scale: int = 1
    default_label_color: str = "555555"
    default_color: str = "4c1"
    default_style: str = "flat"


@dataclass(frozen=True)
class Geometry:
    """Geometric constants derived from 'scale' and 'style'."""
    pad_x: int
    height: int
    radius: int
    font_size: int

    @staticmethod
    def for_scale_and_style(scale: int, style: str) -> "Geometry":
        height = 20 * scale if style == "flat" else 22 * scale
        return Geometry(
            pad_x=6 * scale,
            height=height,
            radius=4 * scale,
            font_size=11 * scale,
        )


# -----------------------------------------------------------------------------
# Sanitizers
# -----------------------------------------------------------------------------

class Sanitizer:
    """Strict, goblin-resistant input sanitizers."""
    _HEX_RX = re.compile(r"^[0-9a-fA-F]{3,6}$")
    _STYLE_SET = {"flat", "plastic"}

    @staticmethod
    def hex_color(s: Optional[str], default: str) -> str:
        """Return a lowercase 6-hex color string or the default on invalid input."""
        s = (s or "").strip().lstrip("#")
        if not Sanitizer._HEX_RX.fullmatch(s):
            return default
        if len(s) == 3:
            s = "".join(ch * 2 for ch in s)
        return s.lower()

    @staticmethod
    def style(s: Optional[str], default: str) -> str:
        v = (s or default).strip().lower()
        return v if v in Sanitizer._STYLE_SET else default

    @staticmethod
    def bounded_int(s: Optional[str], default: int, lo: int, hi: int) -> int:
        try:
            v = int(s)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return default
        if v < lo:
            return lo
        if v > hi:
            return hi
        return v

    @staticmethod
    def text(s: Optional[str], max_len: int) -> str:
        """Return a safe text value trimmed to max_len; no normalization of spaces."""
        v = (s or "")
        if len(v) > max_len:
            v = v[:max_len]
        return v

    @staticmethod
    def url_unescape(s: str) -> str:
        try:
            return unquote_plus(s)
        except Exception:
            return s


# -----------------------------------------------------------------------------
# SVG utilities
# -----------------------------------------------------------------------------

def esc_xml(s: str) -> str:
    """Escape a string for safe XML embedding."""
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def estimate_panel_width(text: str, scale: int, pad_x: int) -> int:
    """
    Cheap width estimate: len(text) * avg_em + padding.
    We then force the text to fit precisely with `textLength`.
    """
    avg_em = 7 * scale
    panel = max(1, len(text)) * avg_em + pad_x * 2
    return panel


# -----------------------------------------------------------------------------
# Renderer
# -----------------------------------------------------------------------------

class BadgeRenderer:
    """Responsible for rendering the badge SVG string."""

    def __init__(self, limits: AppLimits) -> None:
        super().__init__()
        self.limits = limits

    def render(self, label: str, message: str, color: str, label_color: str, style: str, scale: int) -> str:
        geom = Geometry.for_scale_and_style(scale, style)

        lw = estimate_panel_width(label, scale, geom.pad_x)
        rw = estimate_panel_width(message, scale, geom.pad_x)
        total_w = lw + rw

        text_color = "ffffff"
        border = "00000020" if style == "plastic" else "00000000"
        label_grad = ' fill="url(#gradLabel)"' if style == "plastic" else ""
        right_grad = ' fill="url(#gradRight)"' if style == "plastic" else ""

        label_text_len = max(1, lw - geom.pad_x * 2)
        message_text_len = max(1, rw - geom.pad_x * 2)
        label_y = int(geom.height / 2) + int(geom.font_size / 3)

        label_esc = esc_xml(label)
        message_esc = esc_xml(message)

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{geom.height}" role="img" '
            f'aria-label="{label_esc}: {message_esc}">\n'
            f'  <title>{label_esc}: {message_esc}</title>\n'
            f'  <defs>\n'
            f'    <linearGradient id="gradLabel" x2="0" y2="1">\n'
            f'      <stop offset="0" stop-color="#ffffff" stop-opacity="0.12"/>\n'
            f'      <stop offset="1" stop-color="#000000" stop-opacity="0.12"/>\n'
            f'    </linearGradient>\n'
            f'    <linearGradient id="gradRight" x2="0" y2="1">\n'
            f'      <stop offset="0" stop-color="#ffffff" stop-opacity="0.12"/>\n'
            f'      <stop offset="1" stop-color="#000000" stop-opacity="0.12"/>\n'
            f'    </linearGradient>\n'
            f'    <clipPath id="round">\n'
            f'      <rect width="{total_w}" height="{geom.height}" rx="{geom.radius}" ry="{geom.radius}"/>\n'
            f'    </clipPath>\n'
            f'  </defs>\n'
            f'  <g clip-path="url(#round)">\n'
            f'    <rect width="{lw}" height="{geom.height}" fill="#{label_color}"/>\n'
            f'    <rect x="{lw}" width="{rw}" height="{geom.height}" fill="#{color}"/>\n'
            f'    <rect width="{total_w}" height="{geom.height}" fill="#{border}"/>\n'
            f'    {f"<rect width={chr(34)}{lw}{chr(34)} height={chr(34)}{geom.height}{chr(34)}{label_grad}/>" if style == "plastic" else ""}\n'
            f'    {f"<rect x={chr(34)}{lw}{chr(34)} width={chr(34)}{rw}{chr(34)} height={chr(34)}{geom.height}{chr(34)}{right_grad}/>" if style == "plastic" else ""}\n'
            f'  </g>\n'
            f'  <g fill="#{text_color}" font-family="DejaVu Sans,Verdana,Geneva,sans-serif" font-size="{geom.font_size}">\n'
            f'    <text x="{geom.pad_x}" y="{label_y}" textLength="{label_text_len}" lengthAdjust="spacingAndGlyphs">{label_esc}</text>\n'
            f'    <text x="{lw + geom.pad_x}" y="{label_y}" textLength="{message_text_len}" lengthAdjust="spacingAndGlyphs">{message_esc}</text>\n'
            f'  </g>\n'
            f'</svg>'
        )
        return svg


# -----------------------------------------------------------------------------
# Lambda handler
# -----------------------------------------------------------------------------

log = logging.getLogger(__name__)
log.setLevel(logging.INFO)
LIMITS = AppLimits()
RENDERER = BadgeRenderer(LIMITS)


def _parse_path(raw_path: str) -> Optional[Tuple[str, str]]:
    parts = [p for p in (raw_path or "/").strip("/").split("/") if p]
    if len(parts) >= 3 and parts[0].lower() == "badge":
        return Sanitizer.url_unescape(parts[1]), Sanitizer.url_unescape("/".join(parts[2:]))
    return None


def _bad_request(msg: str) -> Dict[str, object]:
    return {
        "statusCode": 400,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"error": msg}),
    }


def lambda_handler(event, context):
    """
    AWS Lambda entrypoint for Function URL or API Gateway HTTP API.

    Query parameters:
      label, message, color, labelColor, style, scale
    """
    try:
        qp = event.get("queryStringParameters") or {}
        raw_path = event.get("rawPath") or "/"

        parsed = _parse_path(raw_path)
        label = qp.get("label")
        message = qp.get("message")
        if parsed:
            label, message = parsed

        if not label or not message:
            return _bad_request("Missing label or message. Use /badge/<label>/<message> or ?label=...&message=...")

        label = Sanitizer.text(label, LIMITS.max_label_len)
        message = Sanitizer.text(message, LIMITS.max_message_len)
        color = Sanitizer.hex_color(qp.get("color"), LIMITS.default_color)
        label_color = Sanitizer.hex_color(qp.get("labelColor"), LIMITS.default_label_color)
        style = Sanitizer.style(qp.get("style"), LIMITS.default_style)
        scale = Sanitizer.bounded_int(qp.get("scale"), LIMITS.default_scale, LIMITS.min_scale, LIMITS.max_scale)

        svg = RENDERER.render(label=label, message=message, color=color, label_color=label_color, style=style, scale=scale)

        return {
            "statusCode": 200,
            "headers": {
                "Content-Type": "image/svg+xml; charset=utf-8",
                "Cache-Control": "max-age=300, s-maxage=300, public",
            },
            "body": svg,
        }
    except Exception as exc:
        log.exception("BadgeForge error")
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": f"Server error: {exc.__class__.__name__}"}),
        }


# -----------------------------------------------------------------------------
# development harness
# -----------------------------------------------------------------------------

def main():
    print(f"SZBadge version {version}")
    event = {
        "rawPath": "/badge/Henlo/Mundo",
        "queryStringParameters": {
            "color": "ff3e00",
            "labelColor": "A44",
            "style": "plastic",
            "scale": "2"
        }
    }
    result = lambda_handler(event, None)
    print("Status:", result["statusCode"])
    print("Headers:", result["headers"])
    body = result["body"]
    if isinstance(body, str):
        with open("test.svg", "w", encoding="utf-8") as fp:
            fp.write(body)
        print("Wrote test.svg")

if __name__ == "__main__":
    main()