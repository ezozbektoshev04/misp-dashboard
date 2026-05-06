"""Region-passport PDF generator.

`build_passport(region_code, ...)` produces a one-page A4 PDF with the
region's MISP composite + tier, 7-block scorecard vs national average,
active alerts, and the auto-generated policy recommendations.

Cyrillic support: at module load we try to register a TTF font that has
Cyrillic glyphs (Arial on macOS, DejaVu Sans on Linux). If neither is
present, we fall back to Helvetica — text would render as boxes for
non-Latin glyphs in that case, but the PDF will still build.
"""
from __future__ import annotations

import io
import os
from datetime import datetime

from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from .index import BLOCK_IDS
from .spec import BLOCKS, REGIONS, SOURCES, tier_of

# Try common Cyrillic-capable TTF font paths in order. First successful pair
# (regular + bold) wins.
_FONT_CANDIDATES = [
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
]

_FONT_REG = "MISPSans"
_FONT_BOLD = "MISPSans-Bold"
_FONTS_OK = False


def _ensure_fonts() -> None:
    global _FONTS_OK
    if _FONTS_OK:
        return
    for regular, bold in _FONT_CANDIDATES:
        if os.path.isfile(regular) and os.path.isfile(bold):
            try:
                pdfmetrics.registerFont(TTFont(_FONT_REG, regular))
                pdfmetrics.registerFont(TTFont(_FONT_BOLD, bold))
                _FONTS_OK = True
                return
            except Exception:
                continue
    # No Cyrillic font found; will fall back to Helvetica.
    _FONTS_OK = False


def _font(bold: bool = False) -> str:
    if _FONTS_OK:
        return _FONT_BOLD if bold else _FONT_REG
    return "Helvetica-Bold" if bold else "Helvetica"


def build_passport(
    region_code: str,
    scorecard,
    alerts,
    nat_avg,
    recommendations: list[dict],
    *,
    period_label: str = "",
) -> bytes:
    """Build the region passport PDF and return its bytes."""
    _ensure_fonts()

    region = next(r for r in REGIONS if r["code"] == region_code)
    row = scorecard[scorecard["region_code"] == region_code].iloc[0]
    composite = float(row["composite"])
    tier = tier_of(composite)
    rank = int((scorecard["composite"] > composite).sum()) + 1

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"МИСП паспорт — {region['name']}",
        author="МИСП дашборд",
    )

    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        name="Body", parent=styles["Normal"],
        fontName=_font(False), fontSize=10, leading=14, textColor=black,
    )
    h1 = ParagraphStyle(
        name="H1", parent=styles["Heading1"],
        fontName=_font(True), fontSize=22, leading=26,
        textColor=HexColor("#1B3A6B"), spaceAfter=4,
    )
    h2 = ParagraphStyle(
        name="H2", parent=styles["Heading2"],
        fontName=_font(True), fontSize=14, leading=18,
        textColor=HexColor("#028090"), spaceBefore=14, spaceAfter=8,
    )
    sub = ParagraphStyle(
        name="Sub", parent=styles["Normal"],
        fontName=_font(False), fontSize=10, leading=13,
        textColor=HexColor("#64748B"),
    )

    story = []

    # ── Header ───────────────────────────────────────────────────────────
    period_line = f" · {period_label}" if period_label else ""
    story.append(Paragraph(region["name"], h1))
    story.append(Paragraph(
        f"МИСП — Минтақавий иқтисодий соғлиқ паспорти{period_line}<br/>"
        f"Аҳоли: {region['pop_mln']} млн · Сана: {datetime.now().strftime('%Y-%m-%d')}",
        sub,
    ))
    story.append(Spacer(1, 5 * mm))

    # ── Score block ──────────────────────────────────────────────────────
    score_table = Table(
        [
            ["МИСП балл", "Тоифа", "Рейтинг (14 дан)"],
            [f"{composite:.1f} / 100", tier["label"], f"{rank}"],
        ],
        colWidths=[58 * mm, 58 * mm, 58 * mm],
    )
    score_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#1B3A6B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("FONTNAME", (0, 0), (-1, 0), _font(True)),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BACKGROUND", (0, 1), (-1, 1), HexColor(tier["bg"])),
        ("TEXTCOLOR", (0, 1), (-1, 1), HexColor(tier["fg"])),
        ("FONTNAME", (0, 1), (-1, 1), _font(True)),
        ("FONTSIZE", (0, 1), (-1, 1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(score_table)

    # ── 7-block scorecard ───────────────────────────────────────────────
    story.append(Paragraph("7 блок профили", h2))
    nat_lookup = nat_avg.set_index("block_id")["national_score"]
    block_rows = [["#", "Блок", "Балл", "Миллий ўрт.", "Фарқ"]]
    for b in BLOCKS:
        score = float(row[b["id"]])
        nat = float(nat_lookup[b["id"]])
        gap = score - nat
        block_rows.append([
            b["id"], b["name"], f"{score:.0f}", f"{nat:.0f}",
            f"{gap:+.1f}",
        ])
    block_table = Table(block_rows, colWidths=[14 * mm, 80 * mm, 22 * mm, 28 * mm, 22 * mm])
    block_style = [
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#F1F5F9")),
        ("FONTNAME", (0, 0), (-1, 0), _font(True)),
        ("FONTNAME", (0, 1), (-1, -1), _font(False)),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, 0), 1, HexColor("#94A3B8")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]
    # Color the Фарқ column by sign
    for i in range(1, len(block_rows)):
        gap_val = float(row[BLOCKS[i - 1]["id"]]) - float(nat_lookup[BLOCKS[i - 1]["id"]])
        color = HexColor("#16A34A") if gap_val >= 0 else HexColor("#DC2626")
        block_style.append(("TEXTCOLOR", (4, i), (4, i), color))
        block_style.append(("FONTNAME", (4, i), (4, i), _font(True)))
    block_table.setStyle(TableStyle(block_style))
    story.append(block_table)

    # ── Alerts ──────────────────────────────────────────────────────────
    region_alerts = alerts[alerts["region"] == region["short"]] if not alerts.empty else alerts
    story.append(Paragraph(f"Фаол огоҳлантиришлар ({len(region_alerts)} та)", h2))
    if region_alerts.empty:
        story.append(Paragraph("Огоҳлантиришлар йўқ.", body))
    else:
        alert_rows = [["Кўрсаткич", "Тафсилоти", "Даража"]]
        for _, a in region_alerts.iterrows():
            alert_rows.append([
                str(a["indicator"]), str(a["detail"]), str(a["severity_label"]),
            ])
        alert_table = Table(alert_rows, colWidths=[50 * mm, 88 * mm, 28 * mm])
        alert_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#FCEBEB")),
            ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#791F1F")),
            ("FONTNAME", (0, 0), (-1, 0), _font(True)),
            ("FONTNAME", (0, 1), (-1, -1), _font(False)),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, 0), 1, HexColor("#791F1F")),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(alert_table)

    # ── Policy recommendations ──────────────────────────────────────────
    story.append(Paragraph("Сиёсий тавсиялар (авто-генерация)", h2))
    for i, item in enumerate(recommendations, start=1):
        block = item["block"]
        rec = item["rec"]
        story.append(Paragraph(
            f"<b>{i:02d}. {rec['title']}</b><br/>"
            f"{rec['description']}<br/>"
            f"<i>Блок {block['id']}. {block['short']}: "
            f"{item['region_score']:.0f} балл "
            f"({item['gap']:+.1f} миллий ўртамага)</i>",
            body,
        ))
        story.append(Paragraph(
            f"<font size='9' color='#64748B'>"
            f"<b>Масъул:</b> {rec['owner']} &nbsp;·&nbsp; "
            f"<b>Бюджет:</b> {rec['budget']} &nbsp;·&nbsp; "
            f"<b>Муддат:</b> {rec['deadline']}"
            f"</font>",
            body,
        ))
        story.append(Spacer(1, 4 * mm))

    # ── Footer ──────────────────────────────────────────────────────────
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        f"<font size='8' color='#94A3B8'>"
        f"Манба: {SOURCES} · Прототип (синтетик маълумотлар) · "
        f"Чоп этилди: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        f"</font>",
        body,
    ))

    doc.build(story)
    return buf.getvalue()
