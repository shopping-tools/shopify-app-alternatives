#!/usr/bin/env python3
"""Generate PNG favicon, OpenGraph card, and README preview screenshot for StackAudit."""

from __future__ import annotations

import pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "docs" / "assets"


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/SFNS.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/SFNS.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if pathlib.Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_favicon() -> None:
    img = Image.new("RGBA", (32, 32), (15, 118, 110, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, 31, 31), radius=7, fill=(15, 118, 110, 255))
    draw.rectangle((7, 17, 11, 25), fill=(255, 255, 255, 255))
    draw.rectangle((14, 12, 18, 25), fill=(204, 251, 241, 255))
    draw.rectangle((21, 7, 25, 25), fill=(255, 255, 255, 255))
    img.save(ASSETS / "favicon-32.png")


def build_og_card() -> None:
    w, h = 1200, 630
    img = Image.new("RGB", (w, h), (248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 12), fill=(15, 118, 110))
    d.rounded_rectangle((48, 48, w - 48, h - 48), radius=16, fill=(255, 255, 255), outline=(203, 213, 225), width=2)

    f_tag = load_font(22, bold=True)
    f_h1 = load_font(46, bold=True)
    f_sub = load_font(25, bold=False)
    f_num = load_font(38, bold=True)
    f_lbl = load_font(18, bold=False)

    d.rounded_rectangle((88, 86, 330, 126), radius=18, fill=(204, 251, 241))
    d.text((106, 94), "STACKAUDIT DIRECTORY", font=f_tag, fill=(17, 94, 89))

    d.text((88, 152), "Shopify App Alternatives &", font=f_h1, fill=(15, 23, 42))
    d.text((88, 210), "True Monthly Cost Calculator", font=f_h1, fill=(15, 23, 42))
    d.text(
        (88, 282),
        "Compare published tiers, ticket and order overages, 1-star complaint rates,",
        font=f_sub,
        fill=(71, 85, 105),
    )
    d.text(
        (88, 318),
        "and Built for Shopify replacements across 29,115 cataloged apps.",
        font=f_sub,
        fill=(71, 85, 105),
    )

    cards = [
        ("29,115", "Cataloged Shopify apps"),
        ("23,541", "Pricing tiers parsed"),
        ("Built for Shopify", "Speed & badge filter"),
    ]
    x = 88
    for val, lbl in cards:
        d.rounded_rectangle((x, 400, x + 320, 528), radius=12, fill=(241, 245, 249), outline=(226, 232, 240))
        d.text((x + 24, 424), val, font=f_num, fill=(15, 118, 110))
        d.text((x + 24, 478), lbl, font=f_lbl, fill=(71, 85, 105))
        x += 348

    img.save(ASSETS / "og-preview.png", optimize=True)


def build_readme_screenshot() -> None:
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (241, 245, 249))
    d = ImageDraw.Draw(img)

    # Browser top bar
    d.rounded_rectangle((36, 28, w - 36, h - 28), radius=14, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    d.rounded_rectangle((38, 30, w - 38, 82), radius=12, fill=(248, 250, 252))
    d.line((38, 82, w - 38, 82), fill=(226, 232, 240), width=2)
    for idx, col in enumerate([(239, 68, 68), (245, 158, 11), (16, 185, 129)]):
        cx = 68 + idx * 22
        d.ellipse((cx - 6, 50, cx + 6, 62), fill=col)

    f_url = load_font(16)
    f_title = load_font(28, bold=True)
    f_bold = load_font(18, bold=True)
    f_reg = load_font(17, bold=False)
    f_sm = load_font(15, bold=False)
    f_big = load_font(30, bold=True)

    d.rounded_rectangle((160, 41, 880, 71), radius=8, fill=(255, 255, 255), outline=(203, 213, 225))
    d.text((178, 47), "https://shopping-tools.github.io/shopify-app-alternatives/", font=f_url, fill=(71, 85, 105))

    d.text((76, 106), "Shopify App Stack Cost & Overage Calculator (1,500 orders/month)", font=f_title, fill=(15, 23, 42))
    d.text(
        (76, 146),
        "Live tier + overage simulation from 23,541 scraped Shopify App Store pricing tables",
        font=f_reg,
        fill=(71, 85, 105),
    )

    # Table header
    top_y = 192
    d.rounded_rectangle((76, top_y, w - 76, 520), radius=10, fill=(255, 255, 255), outline=(203, 213, 225))
    d.rectangle((77, top_y + 1, w - 77, top_y + 46), fill=(248, 250, 252))
    headers = [("CURRENT APP", 98), ("ESTIMATED BILL", 430), ("LOWER-COST BUILT FOR SHOPIFY OPTION", 720)]
    for text, hx in headers:
        d.text((hx, top_y + 14), text, font=f_sm, fill=(71, 85, 105))

    rows = [
        ("Gorgias: AI Agent & Helpdesk", "Helpdesk (4.3*, 10% 1-star)", "$360/mo", "Pro plan + ticket overages", "MooseDesk / Chatty AI ($0-$29/mo, BFS)"),
        ("Loop Returns & Exchanges", "Returns (4.5*, no BFS badge)", "$340/mo", "Essential tier minimum", "AfterShip / EditFlow Store Credit ($39/mo, BFS)"),
        ("Cleverific Order Edit & Upsell", "Order editing (4.6*, no BFS)", "$119/mo", "Volume tier at 1,500 orders", "EditFlow Native Order Editing ($39/mo flat, BFS)"),
        ("Triple Whale", "Analytics (4.1*, 18% 1-star)", "$149/mo", "Growth GMV tier", "Littledata Analytics ($99/mo, BFS)"),
    ]

    ry = top_y + 56
    for app_name, sub, price, pnote, alt in rows:
        d.line((77, ry - 8, w - 77, ry - 8), fill=(226, 232, 240))
        d.text((98, ry + 4), app_name, font=f_bold, fill=(15, 23, 42))
        d.text((98, ry + 30), sub, font=f_sm, fill=(100, 116, 139))
        d.text((430, ry + 4), price, font=f_bold, fill=(185, 28, 28))
        d.text((430, ry + 30), pnote, font=f_sm, fill=(100, 116, 139))
        d.rounded_rectangle((716, ry + 4, 1178, ry + 46), radius=8, fill=(236, 253, 245), outline=(167, 243, 208))
        d.text((730, ry + 15), alt, font=f_reg, fill=(6, 95, 70))
        ry += 68

    # Summary strip
    d.rounded_rectangle((76, 544, w - 76, 656), radius=12, fill=(248, 250, 252), outline=(203, 213, 225))
    summary = [
        ("Current monthly bill", "$968/mo", (15, 23, 42), 106),
        ("Replacement stack bill", "$206/mo", (15, 118, 110), 470),
        ("Projected annual difference", "$9,144/yr saved", (6, 95, 70), 830),
    ]
    for lbl, val, col, sx in summary:
        d.text((sx, 564), lbl, font=f_reg, fill=(71, 85, 105))
        d.text((sx, 594), val, font=f_big, fill=col)

    img.save(ASSETS / "stack-audit-preview.png", optimize=True)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    build_favicon()
    build_og_card()
    build_readme_screenshot()
    print("Generated favicon-32.png, og-preview.png, and stack-audit-preview.png")


if __name__ == "__main__":
    main()
