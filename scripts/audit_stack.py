#!/usr/bin/env python3
"""CLI auditor for Shopify app stack costs, overage fees, and Built for Shopify alternatives.

Examples:
  python3 scripts/audit_stack.py --apps helpdesk loop-returns edit-order --orders 1500
  python3 scripts/audit_stack.py --alternatives helpdesk --orders 2000
  python3 scripts/audit_stack.py --category "Subscriptions" --bfs-only
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "apps_catalog.json"


def load_catalog() -> dict[str, Any]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def estimate_monthly_cost(app: dict[str, Any], orders: int, tickets: int | None = None) -> dict[str, Any]:
    """Estimate monthly cost for an app at a given monthly order and ticket volume."""
    if tickets is None:
        tickets = max(30, int(round(orders * 0.18)))

    plans = [
        p
        for p in (app.get("pricing_plans") or [])
        if not p.get("is_dev_only_free")
    ]
    if not plans:
        base = float(app.get("min_paid_price_usd") or 0.0)
        return {
            "plan_name": "Published minimum",
            "base_usd": base,
            "overage_usd": 0.0,
            "total_usd": base,
            "note": app.get("pricing_summary") or "Free to install",
        }

    # Sort plans by monthly price ascending
    sorted_plans = sorted(plans, key=lambda p: float(p.get("monthly_price_usd") or 0.0))

    best_choice: dict[str, Any] | None = None
    for idx, plan in enumerate(sorted_plans):
        base = float(plan.get("monthly_price_usd") or 0.0)
        cap = plan.get("order_cap")
        rule = plan.get("overage_rule")
        overage = 0.0
        note_parts = []

        if rule and rule.get("type") == "per_unit":
            unit = rule.get("unit", "order")
            volume = tickets if unit in ("ticket", "resolution", "conversation") else orders
            included = cap if cap is not None else (50 if base <= 20 else int(base * 5))
            extra_units = max(0, volume - included)
            if extra_units > 0:
                batches = math.ceil(extra_units / max(1, int(rule.get("per_units", 1))))
                overage = round(batches * float(rule["usd"]), 2)
                note_parts.append(f"+${overage:.0f} overage ({rule['raw']})")
        elif cap is not None and orders > cap and idx < len(sorted_plans) - 1:
            # Store outgrows hard cap without per-unit overage; move to next tier
            continue
        elif cap is None and len(sorted_plans) > 1:
            # Heuristic tier selection by store order volume when explicit cap is unlisted
            thresholds = [150, 800, 2500, 7500, 20000, 100000]
            tier_limit = thresholds[min(idx, len(thresholds) - 1)]
            if orders > tier_limit and idx < len(sorted_plans) - 1:
                continue

        if rule and rule.get("type") == "revenue_pct":
            pct = float(rule["pct"])
            # Conservative estimate: 5% of orders interact with upsell/subscription flow at $65 AOV
            est_rev_cut = round(orders * 0.05 * 65.0 * (pct / 100.0), 2)
            overage += est_rev_cut
            note_parts.append(f"~${est_rev_cut:.0f} revenue fee ({rule['raw']})")
        elif rule and rule.get("type") == "note" and not note_parts:
            note_parts.append(rule["raw"])

        total = round(base + overage, 2)
        candidate = {
            "plan_name": plan.get("name") or "Standard",
            "base_usd": base,
            "overage_usd": round(overage, 2),
            "total_usd": total,
            "note": "; ".join(note_parts) if note_parts else "Flat monthly tier",
        }
        if best_choice is None or candidate["total_usd"] < best_choice["total_usd"]:
            best_choice = candidate

    if best_choice is None:
        top_plan = sorted_plans[-1]
        base = float(top_plan.get("monthly_price_usd") or 0.0)
        return {
            "plan_name": top_plan.get("name") or "Top tier",
            "base_usd": base,
            "overage_usd": 0.0,
            "total_usd": base,
            "note": top_plan.get("additional_charges") or "High-volume tier",
        }
    return best_choice


def find_alternatives(
    apps_map: dict[str, dict[str, Any]],
    target: dict[str, Any],
    orders: int,
    bfs_only: bool = False,
    limit: int = 5,
) -> list[dict[str, Any]]:
    cat = target.get("primary_category", "")
    candidates = []
    for slug, app in apps_map.items():
        if slug == target["slug"]:
            continue
        if app.get("primary_category") != cat:
            continue
        if bfs_only and not app.get("built_for_shopify"):
            continue
        if float(app.get("rating") or 0) < 4.5 or int(app.get("reviews_count") or 0) < 15:
            continue
        est = estimate_monthly_cost(app, orders)
        candidates.append((app, est))

    candidates.sort(
        key=lambda item: (
            0 if item[0].get("built_for_shopify") else 1,
            item[1]["total_usd"],
            -float(item[0].get("rating") or 0),
        )
    )
    return [
        {
            "slug": a["slug"],
            "name": a["name"],
            "brand": a["brand"],
            "built_for_shopify": a["built_for_shopify"],
            "rating": a["rating"],
            "reviews_count": a["reviews_count"],
            "stars_1_pct": a["stars_1_pct"],
            "estimated_monthly_usd": e["total_usd"],
            "plan_name": e["plan_name"],
            "note": e["note"],
        }
        for a, e in candidates[:limit]
    ]


def resolve_app(apps_map: dict[str, dict[str, Any]], query: str) -> dict[str, Any] | None:
    q = query.strip().lower()
    if q in apps_map:
        return apps_map[q]
    for app in apps_map.values():
        if app["brand"].lower() == q or app["name"].lower() == q:
            return app
    for app in apps_map.values():
        if q in app["slug"] or q in app["name"].lower():
            return app
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apps", nargs="+", help="App slugs or brand names in your stack")
    ap.add_argument("--alternatives", help="Find lower-cost alternatives for a single app slug or brand")
    ap.add_argument("--category", help="List top apps in a Shopify App Store category")
    ap.add_argument("--orders", type=int, default=1500, help="Monthly store order volume (default: 1500)")
    ap.add_argument("--tickets", type=int, default=None, help="Monthly support tickets (default: 18%% of orders)")
    ap.add_argument("--bfs-only", action="store_true", help="Filter for Built for Shopify certified apps only")
    ap.add_argument("--format", choices=["table", "json", "markdown"], default="table")
    args = ap.parse_args()

    catalog = load_catalog()
    apps_map: dict[str, dict[str, Any]] = catalog["apps"]

    if args.alternatives:
        target = resolve_app(apps_map, args.alternatives)
        if not target:
            print(f"App not found in catalog: {args.alternatives}", file=sys.stderr)
            return 1
        donor_est = estimate_monthly_cost(target, args.orders, args.tickets)
        alts = find_alternatives(apps_map, target, args.orders, bfs_only=args.bfs_only, limit=6)
        payload = {
            "orders_per_month": args.orders,
            "current_app": {
                "slug": target["slug"],
                "name": target["name"],
                "category": target["primary_category"],
                "rating": target["rating"],
                "stars_1_pct": target["stars_1_pct"],
                "built_for_shopify": target["built_for_shopify"],
                "estimated_monthly_usd": donor_est["total_usd"],
                "plan_name": donor_est["plan_name"],
                "note": donor_est["note"],
            },
            "alternatives": alts,
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2))
            return 0
        print(
            f"Current: {target['name']} ({target['primary_category']}) -> "
            f"${donor_est['total_usd']:.2f}/mo on {donor_est['plan_name']} [{donor_est['note']}]"
        )
        print(f"Rating: {target['rating']} ({target['reviews_count']} reviews, {target['stars_1_pct']}% 1-star)")
        print(f"\nAlternatives at {args.orders:,} orders/mo:")
        print(f"{'App':<34} {'BFS':<5} {'Rating':<8} {'Est/mo':<10} {'Annual diff':<13} {'Plan'}")
        for alt in alts:
            diff_yr = (donor_est["total_usd"] - alt["estimated_monthly_usd"]) * 12
            bfs = "Yes" if alt["built_for_shopify"] else "No"
            diff_str = f"-${diff_yr:,.0f}/yr" if diff_yr >= 0 else f"+${abs(diff_yr):,.0f}/yr"
            print(
                f"{alt['name'][:33]:<34} {bfs:<5} {alt['rating']:<8} "
                f"${alt['estimated_monthly_usd']:<9.2f} {diff_str:<13} {alt['plan_name']}"
            )
        return 0

    if args.category:
        qcat = args.category.strip().lower()
        matches = [
            a
            for a in apps_map.values()
            if qcat in a["primary_category"].lower()
            and (not args.bfs_only or a["built_for_shopify"])
        ]
        matches.sort(
            key=lambda a: (0 if a["built_for_shopify"] else 1, -a["reviews_count"])
        )
        if args.format == "json":
            print(json.dumps(matches[:15], indent=2))
            return 0
        print(f"Category match '{args.category}' ({len(matches)} indexed apps):")
        for a in matches[:12]:
            est = estimate_monthly_cost(a, args.orders, args.tickets)
            bfs = "BFS" if a["built_for_shopify"] else "---"
            print(
                f"  [{bfs}] {a['name'][:36]:<36} | {a['rating']:.1f}* ({a['reviews_count']} rev) | "
                f"~${est['total_usd']:.2f}/mo at {args.orders} orders"
            )
        return 0

    stack_queries = args.apps or ["helpdesk", "loop-returns", "edit-order", "vitals"]
    rows = []
    total_current = 0.0
    total_optimized = 0.0
    for q in stack_queries:
        app = resolve_app(apps_map, q)
        if not app:
            print(f"Skipping unknown app '{q}'", file=sys.stderr)
            continue
        est = estimate_monthly_cost(app, args.orders, args.tickets)
        alts = find_alternatives(apps_map, app, args.orders, bfs_only=args.bfs_only, limit=1)
        best_alt = alts[0] if alts else None
        alt_cost = (
            best_alt["estimated_monthly_usd"]
            if best_alt and best_alt["estimated_monthly_usd"] < est["total_usd"]
            else est["total_usd"]
        )
        total_current += est["total_usd"]
        total_optimized += alt_cost
        rows.append(
            {
                "app": app["name"],
                "slug": app["slug"],
                "category": app["primary_category"],
                "built_for_shopify": app["built_for_shopify"],
                "current_monthly_usd": est["total_usd"],
                "plan": est["plan_name"],
                "note": est["note"],
                "suggested_alternative": (
                    best_alt["name"]
                    if best_alt and best_alt["estimated_monthly_usd"] < est["total_usd"]
                    else "Keep current"
                ),
                "alternative_monthly_usd": alt_cost,
            }
        )

    summary = {
        "orders_per_month": args.orders,
        "current_monthly_usd": round(total_current, 2),
        "optimized_monthly_usd": round(total_optimized, 2),
        "annual_savings_usd": round((total_current - total_optimized) * 12, 2),
        "items": rows,
    }
    if args.format == "json":
        print(json.dumps(summary, indent=2))
        return 0
    if args.format == "markdown":
        print("| Current App | Category | Est. Monthly | Suggested Switch | New Monthly |")
        print("| :--- | :--- | ---: | :--- | ---: |")
        for r in rows:
            print(
                f"| {r['app']} | {r['category']} | ${r['current_monthly_usd']:.2f} | "
                f"{r['suggested_alternative']} | ${r['alternative_monthly_usd']:.2f} |"
            )
        print(
            f"\nEstimated annual savings at {args.orders:,} orders/month: "
            f"${summary['annual_savings_usd']:,.2f}/year"
        )
        return 0

    print(f"Shopify App Stack Audit at {args.orders:,} monthly orders:")
    print("-" * 92)
    for r in rows:
        bfs = "BFS" if r["built_for_shopify"] else "No BFS"
        print(
            f"{r['app'][:30]:<31} [{bfs:<6}] ${r['current_monthly_usd']:>7.2f}/mo ({r['plan']}) "
            f"-> {r['suggested_alternative'][:26]:<26} (${r['alternative_monthly_usd']:.2f}/mo)"
        )
    print("-" * 92)
    print(
        f"Current bill: ${total_current:,.2f}/mo | Lower-cost BFS stack: ${total_optimized:,.2f}/mo | "
        f"Annual difference: ${summary['annual_savings_usd']:,.2f}/yr"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
