#!/usr/bin/env python3
"""Extract compact JSON catalog and wave queues from local shopify_apps.db.

Reads the local SQLite database and site1_scout_hub_seo_core.csv, resolves every
referenced donor and alternative app, backfills niche categories with missing
recommendations, normalizes punctuation (no em/en dashes or curly quotes), and
writes:
- data/apps_catalog.json
- data/pages_active.json (Wave 1: 126 launch pages)
- data/pages_queue.json  (Wave 2 + Wave 3: 334 queued pages for daily drip)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import pathlib
import re
import sqlite3
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_DB_DIR = pathlib.Path(
    "/Users/alekseykhokhlov/repo/mobileapp/РусторСкачивания/shopify_appstore_db"
)

CATEGORY_FIXES = {
    "Eventendra / Booking": "Event booking",
}

BANNED_WORDS_MAP = {
    r"\bgame[- ]changer\b": "practical option",
    r"\bseamless(?:ly)?\b": "direct",
    r"\brobust\b": "steady",
    r"\bpivotal\b": "important",
    r"\bcrucial\b": "important",
    r"\bdelve(?:s|d)?\b": "look",
    r"\btapestry\b": "mix",
    r"\btestament\b": "proof",
    r"\bunderscore(?:s|d)?\b": "show",
    r"\blandscape\b": "market",
    r"\bempower(?:s|ed|ing)?\b": "let",
    r"\bunlock(?:s|ed|ing)?\b": "enable",
    r"\belevate(?:s|d|ing)?\b": "improve",
    r"\benhance(?:s|d|ing)?\b": "improve",
    r"\bshowcase(?:s|d|ing)?\b": "display",
    r"\badditionally\b": "also",
    r"\bvaluable\b": "useful",
    r"\bvibrant\b": "active",
    r"\bgarner(?:s|ed)?\b": "earn",
    r"\benduring\b": "long-running",
    r"\binterplay\b": "interaction",
    r"\bintricate\b": "detailed",
    r"\balign(?:s|ed)? with\b": "match",
    r"\bbolster(?:s|ed)?\b": "support",
    r"\bmeticulous(?:ly)?\b": "careful",
    r"\bboasts\b": "has",
    r"\bserves as\b": "is",
    r"\bstands as\b": "is",
    r"\bfunctions as\b": "acts as",
    r"\brather than\b": "instead of",
    r"\bnot (?:just|only|merely)\s+": "",
}

ACRONYM_WORDS = {"seo", "ai", "b2b", "b2c", "3pl", "pos", "crm", "erp", "sms", "ugc", "cod", "faq", "vip", "api", "gdpr", "vat"}


def format_cat_title(cat: str) -> str:
    words = cat.split()
    out = []
    for w in words:
        low = w.lower().strip("()")
        if low in ACRONYM_WORDS:
            out.append(w.upper())
        elif low in ("and", "or", "for", "of", "in", "to"):
            out.append(low)
        else:
            out.append(w.capitalize())
    return " ".join(out)


def format_cat_lower(cat: str) -> str:
    words = cat.split()
    out = []
    for w in words:
        low = w.lower().strip("()")
        if low in ACRONYM_WORDS:
            out.append(w.upper())
        else:
            out.append(w.lower())
    return " ".join(out)


def clean_ascii_prose(text: str, for_heading: bool = False) -> str:
    if not text:
        return ""
    s = text.replace("\u2011", "-").replace("\u2010", "-").replace("\u2212", "-")
    if for_heading:
        s = re.sub(r"\s*[\u2014\u2013]\s*", ": ", s)
        s = re.sub(r"\s+--\s+", ": ", s)
    else:
        s = re.sub(r"\s*[\u2014\u2013]\s*", ", ", s)
        s = re.sub(r"\s+--\s+", ", ", s)
    s = (
        s.replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u00a0", " ")
    )
    for pat, repl in BANNED_WORDS_MAP.items():
        s = re.sub(pat, repl, s, flags=re.IGNORECASE)
    # Collapse double colons if heading already had one
    if for_heading and s.count(": ") > 1:
        parts = s.split(": ")
        s = parts[0] + ": " + " - ".join(parts[1:])
    s = re.sub(r"\s+", " ", s).strip()
    return s


def clean_brand_name(full_name: str, dev_name: str = "", slug: str = "") -> str:
    if not full_name:
        return dev_name or slug
    raw = re.sub(r"[✦•★☆⚡💎]", " ", full_name)
    parts = [
        p.strip()
        for p in re.split(r"\s*[:|\u2014\u2013]\s*|\s+[-\u2011]\s+", raw)
        if p.strip()
    ]
    first = parts[0] if parts else raw.strip()
    if (len(first) <= 3 or first.upper() in ("AI", "SEO", "COD", "B2B", "POS")) and len(parts) > 1:
        if dev_name and len(dev_name) <= 22 and dev_name.lower() != "shopify":
            first = dev_name
        else:
            first = f"{first} {parts[1].split()[0]}".strip()
    first = re.sub(r"\s+(App|Apps)$", "", first, flags=re.IGNORECASE).strip()
    return clean_ascii_prose(first or raw.strip())


def parse_order_cap(plan: dict[str, Any]) -> int | None:
    texts = [plan.get("name", ""), plan.get("additional_charges", "") or ""] + list(
        plan.get("features") or []
    )
    blob = " | ".join(str(t) for t in texts)
    patterns = [
        r"(?:up to|includes?|for)\s+([\d,]+)\s+(?:monthly\s+)?(?:orders?|tickets?|shipments?|returns?|emails?|sessions?)",
        r"([\d,]+)\s+(?:monthly\s+)?(?:orders?|tickets?|shipments?|returns?)\s*(?:/|per\s+)?(?:mo|month|included)",
    ]
    for pat in patterns:
        m = re.search(pat, blob, flags=re.IGNORECASE)
        if m:
            try:
                val = int(m.group(1).replace(",", ""))
                if 5 <= val <= 500_000:
                    return val
            except ValueError:
                pass
    return None


def parse_overage_rule(plan: dict[str, Any]) -> dict[str, Any] | None:
    charge = clean_ascii_prose(str(plan.get("additional_charges") or ""))
    if not charge:
        return None
    # e.g. "$0.40 per each additional ticket" or "$15 per 100 additional orders"
    m_batch = re.search(
        r"\$\s*(\d+(?:\.\d+)?)\s*(?:per|/)\s*(?:each\s+|every\s+)?(?:additional\s+)?([\d,]+)?\s*(?:additional\s+)?(ticket|order|shipment|return|resolution|conversation|subscriber|contact)s?",
        charge,
        flags=re.IGNORECASE,
    )
    if m_batch:
        usd = float(m_batch.group(1))
        per_units = int((m_batch.group(2) or "1").replace(",", ""))
        unit = m_batch.group(3).lower()
        return {
            "raw": charge,
            "type": "per_unit",
            "usd": usd,
            "per_units": max(1, per_units),
            "unit": unit,
        }
    m_pct = re.search(r"(\d+(?:\.\d+)?)\s*%", charge)
    if m_pct:
        return {
            "raw": charge,
            "type": "revenue_pct",
            "pct": float(m_pct.group(1)),
        }
    return {"raw": charge, "type": "note"}


def serialize_app(row: sqlite3.Row) -> dict[str, Any]:
    raw_plans = json.loads(row["pricing_plans_json"] or "[]")
    plans = []
    has_overage = False
    for p in raw_plans[:6]:
        overage = parse_overage_rule(p)
        if overage:
            has_overage = True
        feats = [
            clean_ascii_prose(str(f))
            for f in (p.get("features") or [])[:4]
            if str(f).strip()
        ]
        plans.append(
            {
                "name": clean_ascii_prose(str(p.get("name") or "Plan")),
                "price_label": clean_ascii_prose(str(p.get("price_label") or "Free")),
                "monthly_price_usd": float(p.get("monthly_price_usd") or 0.0),
                "annual_price_usd": (
                    float(p["annual_price_usd"])
                    if p.get("annual_price_usd") is not None
                    else None
                ),
                "is_free": bool(p.get("is_free")),
                "is_dev_only_free": bool(p.get("is_dev_only_free")),
                "trial_days": int(p.get("trial_days") or 0),
                "order_cap": parse_order_cap(p),
                "additional_charges": clean_ascii_prose(
                    str(p.get("additional_charges") or "")
                ),
                "overage_rule": overage,
                "features": feats,
            }
        )

    highlights = [
        clean_ascii_prose(str(h))
        for h in json.loads(row["highlights_json"] or "[]")[:4]
        if str(h).strip()
    ]
    works_with = [
        clean_ascii_prose(str(w))
        for w in json.loads(row["works_with_json"] or "[]")[:8]
        if str(w).strip()
    ]
    languages = [
        clean_ascii_prose(str(lang))
        for lang in json.loads(row["languages_json"] or "[]")[:8]
        if str(lang).strip()
    ]

    name = clean_ascii_prose(row["name"] or row["slug"])
    dev = clean_ascii_prose(row["developer_name"] or "")
    return {
        "slug": row["slug"],
        "name": name,
        "brand": clean_brand_name(row["name"] or "", dev, row["slug"]),
        "url": row["url"] or f"https://apps.shopify.com/{row['slug']}",
        "developer_name": dev,
        "primary_category": clean_ascii_prose(row["primary_category"] or "Store tools"),
        "parent_category": clean_ascii_prose(row["parent_category"] or ""),
        "tagline": clean_ascii_prose(row["tagline"] or row["short_description"] or ""),
        "built_for_shopify": bool(row["built_for_shopify"]),
        "rating": round(float(row["rating"] or 0.0), 2),
        "reviews_count": int(row["reviews_count"] or 0),
        "stars_5_pct": int(row["stars_5_pct"] or 0),
        "stars_4_pct": int(row["stars_4_pct"] or 0),
        "stars_3_pct": int(row["stars_3_pct"] or 0),
        "stars_2_pct": int(row["stars_2_pct"] or 0),
        "stars_1_pct": int(row["stars_1_pct"] or 0),
        "stars_1_count": int(row["stars_1_count"] or 0),
        "pricing_summary": clean_ascii_prose(row["pricing_summary"] or "Free to install"),
        "pricing_model": row["pricing_model"] or "freemium",
        "has_free_plan": bool(row["has_free_plan"]),
        "free_trial_days": int(row["free_trial_days"] or 0),
        "min_paid_price_usd": round(float(row["min_paid_price_usd"] or 0.0), 2),
        "median_paid_price_usd": round(float(row["median_paid_price_usd"] or 0.0), 2),
        "max_paid_price_usd": round(float(row["max_paid_price_usd"] or 0.0), 2),
        "has_overage": has_overage,
        "launched_date": row["launched_date"] or "",
        "highlights": highlights,
        "works_with": works_with,
        "languages": languages,
        "pricing_plans": plans,
    }


def pick_fallback_alternatives(
    conn: sqlite3.Connection, category: str, exclude_slug: str = "", limit: int = 5
) -> list[str]:
    rows = conn.execute(
        """
        SELECT slug FROM apps
        WHERE status = 'scraped'
          AND primary_category = ?
          AND slug != ?
          AND reviews_count >= 10
          AND rating >= 4.5
        ORDER BY built_for_shopify DESC, (COALESCE(est_mrr_mid_usd, 0) * 0.4 + reviews_count * 25) DESC
        LIMIT ?
        """,
        (category, exclude_slug, limit),
    ).fetchall()
    if len(rows) < 3:
        rows = conn.execute(
            """
            SELECT slug FROM apps
            WHERE status = 'scraped'
              AND slug != ?
              AND reviews_count >= 25
              AND rating >= 4.7
              AND built_for_shopify = 1
            ORDER BY reviews_count DESC
            LIMIT ?
            """,
            (exclude_slug, limit),
        ).fetchall()
    return [r["slug"] for r in rows]


def sanitize_page_row(
    row: dict[str, str], conn: sqlite3.Connection
) -> tuple[dict[str, Any], set[str]]:
    cat = CATEGORY_FIXES.get(row["category"], row["category"])
    donor = (row["donor_app_slug"] or "").strip()
    recs = [s.strip() for s in (row["recommended_top_slugs"] or "").split(",") if s.strip()]

    if not recs and row["page_type"] != "00_homepage_tool":
        exclude = donor if " vs " not in donor else ""
        recs = pick_fallback_alternatives(conn, cat, exclude_slug=exclude, limit=5)

    referenced: set[str] = set(recs)
    if " vs " in donor:
        for part in donor.split(" vs "):
            if part.strip():
                referenced.add(part.strip())
    elif donor and row["page_type"] in (
        "03_brand_alternative_bofu",
        "05_pricing_calculator",
    ):
        referenced.add(donor)

    title = clean_ascii_prose(row["title_tag"], for_heading=True)
    h1 = clean_ascii_prose(row["h1"], for_heading=True)

    # Humanize formulaic headings from raw CSV
    ptype = row["page_type"]
    if ptype == "00_homepage_tool":
        h1 = "Compare Shopify app pricing, overage fees, and Built for Shopify alternatives"
        title = "Shopify App Alternatives & True Cost Calculator (29,115 Apps Analyzed)"
    elif ptype == "01_category_pillar":
        tcat = format_cat_title(cat)
        lcat = format_cat_lower(cat)
        title = f"7 Best {tcat} Apps for Shopify in 2026 (Real Pricing & Speed)"
        h1 = f"Best {lcat} apps for Shopify: real pricing and speed"
    elif ptype == "02_external_tool_for_shopify":
        m = re.match(r"^Looking for (.+?) for Shopify\?", h1)
        ext_label = m.group(1) if m else donor.replace("-", " ").title()
        title = f"{ext_label} for Shopify: Native Alternatives & Connectors (2026)"
        h1 = f"{ext_label} for Shopify: native alternatives and connectors"
    elif ptype == "03_brand_alternative_bofu":
        d_row = conn.execute("SELECT name, developer_name FROM apps WHERE slug = ?", (donor,)).fetchone()
        b_clean = clean_brand_name(d_row["name"], d_row["developer_name"] or "", donor) if d_row else donor.replace("-", " ").title()
        title = f"5 Best {b_clean} Alternatives for Shopify in 2026 (Lower Cost & Speed)"
        h1 = f"Best {b_clean} alternatives for Shopify: pricing and overage breakdown"
    elif ptype == "04_head_to_head_vs":
        parts = [s.strip() for s in donor.split(" vs ") if s.strip()]
        if len(parts) == 2:
            ra = conn.execute("SELECT name, developer_name FROM apps WHERE slug = ?", (parts[0],)).fetchone()
            rb = conn.execute("SELECT name, developer_name FROM apps WHERE slug = ?", (parts[1],)).fetchone()
            ba = clean_brand_name(ra["name"], ra["developer_name"] or "", parts[0]) if ra else parts[0]
            bb = clean_brand_name(rb["name"], rb["developer_name"] or "", parts[1]) if rb else parts[1]
            title = f"{ba} vs {bb} for Shopify (2026): Real Pricing, Speed & Verdict"
            h1 = f"{ba} vs {bb}: Shopify {format_cat_lower(cat)} pricing and speed compared"
    elif ptype == "05_pricing_calculator":
        d_row = conn.execute("SELECT name, developer_name FROM apps WHERE slug = ?", (donor,)).fetchone()
        b_clean = clean_brand_name(d_row["name"], d_row["developer_name"] or "", donor) if d_row else donor.replace("-", " ").title()
        title = f"{b_clean} Pricing for Shopify (2026): Monthly Cost & Overage Calculator"
        h1 = f"{b_clean} pricing calculator for Shopify: estimate monthly bill by order volume"

    url_path = row["url_path"].strip()
    if url_path == "/":
        rel_html = "index.html"
    else:
        rel_html = url_path.lstrip("/") + ".html"

    page_obj = {
        "wave": row["wave"],
        "page_type": row["page_type"],
        "url_path": url_path,
        "rel_html": rel_html,
        "primary_keyword": clean_ascii_prose(row["primary_keyword"]),
        "secondary_keywords": [
            clean_ascii_prose(k)
            for k in (row["secondary_keywords"] or "").split(",")
            if k.strip()
        ],
        "title": title,
        "h1": h1,
        "category": clean_ascii_prose(cat),
        "donor_app_slug": donor,
        "recommended_slugs": recs,
        "est_category_mrr_usd": int(float(row.get("est_category_mrr_usd") or 0)),
    }
    return page_obj, referenced


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db-dir", type=pathlib.Path, default=DEFAULT_DB_DIR)
    args = ap.parse_args()

    db_path = args.db_dir / "shopify_apps.db"
    csv_path = args.db_dir / "exports" / "site1_scout_hub_seo_core.csv"
    if not db_path.exists() or not csv_path.exists():
        print(f"Local SQLite DB not present at {db_path}; using committed JSON in data/.")
        return

    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    raw_rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
    active_pages: list[dict[str, Any]] = []
    queued_pages: list[dict[str, Any]] = []
    needed_slugs: set[str] = set()

    for r in raw_rows:
        p_obj, slugs = sanitize_page_row(r, conn)
        needed_slugs.update(slugs)
        if p_obj["wave"].startswith("Wave 1"):
            active_pages.append(p_obj)
        else:
            queued_pages.append(p_obj)

    # Also add top 120 most-reviewed apps so the homepage Stack Cost Calculator covers every major app
    top_global = conn.execute(
        """
        SELECT slug FROM apps
        WHERE status = 'scraped' AND reviews_count >= 150
        ORDER BY (COALESCE(est_mrr_mid_usd, 0) * 0.5 + reviews_count * 20) DESC
        LIMIT 140
        """
    ).fetchall()
    for r in top_global:
        needed_slugs.add(r["slug"])

    apps_map: dict[str, dict[str, Any]] = {}
    for slug in sorted(needed_slugs):
        row = conn.execute("SELECT * FROM apps WHERE slug = ?", (slug,)).fetchone()
        if row and row["status"] == "scraped":
            apps_map[slug] = serialize_app(row)

    stats_row = conn.execute(
        """
        SELECT
            COUNT(*) AS total_catalog,
            SUM(CASE WHEN status = 'scraped' THEN 1 ELSE 0 END) AS total_scraped,
            SUM(CASE WHEN built_for_shopify = 1 THEN 1 ELSE 0 END) AS total_bfs,
            SUM(CASE WHEN pricing_plans_json LIKE '%additional_charges": "%_%' THEN 1 ELSE 0 END) AS total_overage
        FROM apps
        WHERE status != 'not_found'
        """
    ).fetchone()

    catalog = {
        "siteName": "StackAudit",
        "siteTagline": "Shopify App Alternatives & True Pricing Calculator",
        "repoUrl": "https://github.com/shopping-tools/shopify-app-alternatives",
        "siteBaseUrl": "https://shopping-tools.github.io/shopify-app-alternatives",
        "companionOrderEditUrl": "https://application-lifecycle.github.io/shopify-order-editing/",
        "companionOrderEditRepo": "https://github.com/application-lifecycle/shopify-order-editing",
        "lastVerified": dt.date.today().isoformat(),
        "storeStats": {
            "totalCatalogApps": int(stats_row["total_catalog"] or 29115),
            "deeplyAnalyzedApps": int(stats_row["total_scraped"] or 23541),
            "builtForShopifyApps": int(stats_row["total_bfs"] or 0),
            "appsWithOverageFees": int(stats_row["total_overage"] or 0),
            "indexedComparisonApps": len(apps_map),
        },
        "apps": apps_map,
    }

    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "apps_catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (data_dir / "pages_active.json").write_text(
        json.dumps(active_pages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (data_dir / "pages_queue.json").write_text(
        json.dumps(queued_pages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Extracted {len(apps_map)} apps, {len(active_pages)} Wave 1 active pages, "
        f"and {len(queued_pages)} queued pages."
    )


if __name__ == "__main__":
    main()
