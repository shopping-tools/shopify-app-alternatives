#!/usr/bin/env python3
"""Static site generator for StackAudit (shopping-tools/shopify-app-alternatives).

Builds all active Wave pages from data/pages_active.json and data/apps_catalog.json:
- docs/index.html
- docs/best/*.html
- docs/for-shopify/*.html
- docs/alternatives/*.html
- docs/pricing/*.html
- docs/compare/*.html
- docs/sitemap.xml, docs/robots.txt, docs/.nojekyll
- docs/llms.txt, docs/llms-full.txt, and root llms.txt
"""

from __future__ import annotations

import html
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from audit_stack import estimate_monthly_cost  # noqa: E402

CATALOG_PATH = ROOT / "data" / "apps_catalog.json"
ACTIVE_PATH = ROOT / "data" / "pages_active.json"
QUEUE_PATH = ROOT / "data" / "pages_queue.json"
DOCS = ROOT / "docs"

GSC_META_CONTENT = "HqgfQrEQATXaycciOAu8GzuJP8BSRHtaR1JrgBtnApU"

ORDER_EDIT_CATEGORIES = {
    "Order editing",
    "Returns and exchanges",
    "Helpdesk",
    "Chat",
    "Upsell and cross-sell",
    "Shipping",
    "Customer accounts",
}

EXTERNAL_TOOL_CONTEXT: dict[str, dict[str, str]] = {
    "manychat": {
        "name": "ManyChat",
        "reality": "ManyChat focuses on general Instagram and Messenger creators instead of native Shopify cart line items, discount codes, or cash-on-delivery confirmation webhooks.",
        "what_to_pick": "Shopify stores usually get better cart recovery rates from native WhatsApp and DM apps that read Shopify checkout tokens directly.",
    },
    "calendly": {
        "name": "Calendly",
        "reality": "Embedding a standard Calendly iframe on a Shopify product page does not lock inventory per time slot or tie bookings to Shopify Checkout line items.",
        "what_to_pick": "Native Shopify booking apps attach date and time slots directly to variants and sync cancellations with Shopify orders.",
    },
    "typeform": {
        "name": "Typeform",
        "reality": "Typeform charges steep monthly response tiers and cannot add recommended variants straight into the Shopify cart drawer without custom webhook glue.",
        "what_to_pick": "Dedicated Shopify product quiz apps push recommended SKUs to cart in one click and pass zero-party tags to Klaviyo or Shopify customer profiles.",
    },
    "elementor": {
        "name": "Elementor",
        "reality": "Elementor is a WordPress PHP plugin and does not run on Shopify Liquid or Online Store 2.0 JSON templates.",
        "what_to_pick": "Merchants moving from WooCommerce use visual section builders that compile clean Liquid without slowing Largest Contentful Paint.",
    },
    "webflow": {
        "name": "Webflow",
        "reality": "Hosting a storefront on Webflow forces either headless complexity or theme export steps whenever product merchandising changes.",
        "what_to_pick": "Online Store 2.0 visual page builders give Webflow-style flexbox control right inside Shopify themes.",
    },
    "intercom": {
        "name": "Intercom",
        "reality": "Intercom is priced for B2B SaaS seat counts and lacks native buttons to edit unfulfilled Shopify orders, refund line items, or trigger store credit inside chat.",
        "what_to_pick": "Ecommerce helpdesks connect directly to Shopify Admin APIs so agents and AI bots can check tracking or update addresses without switching tabs.",
    },
    "zendesk": {
        "name": "Zendesk",
        "reality": "Zendesk's Shopify sidebar integration shows basic order history, while modifying orders or automating WISMO replies often requires paid add-ons.",
        "what_to_pick": "Shopify-native helpdesks bundle order lookup, live chat, and self-service order status actions at lower flat rates.",
    },
    "freshdesk": {
        "name": "Freshdesk",
        "reality": "Freshdesk handles generic ticket queues well, though merchants still have to jump back into Shopify Admin to process exchanges or address fixes.",
        "what_to_pick": "Purpose-built Shopify support apps read live fulfillment holds, carrier tracking, and customer lifetime value automatically.",
    },
    "yoast-seo": {
        "name": "Yoast SEO",
        "reality": "Yoast's Shopify port carries a recurring monthly subscription and injects heavy theme snippets compared with lean Online Store 2.0 apps.",
        "what_to_pick": "Modern Shopify SEO and GEO apps generate clean Product JSON-LD, compress images, and publish llms.txt feeds at a fraction of the price.",
    },
    "rankmath": {
        "name": "RankMath",
        "reality": "RankMath only exists for WordPress and has no official app in the Shopify App Store.",
        "what_to_pick": "Shopify merchants transferring from WordPress use schema, meta-template, and broken-link apps built for Shopify's URL structure.",
    },
    "ahrefs": {
        "name": "Ahrefs",
        "reality": "Ahrefs audits backlinks externally from $129/month and cannot automatically fix Shopify meta tags, alt text, or structured data inside your theme.",
        "what_to_pick": "Pair external keyword research with an on-store Shopify SEO app that automates JSON-LD, redirects, and AI search feeds.",
    },
    "quickbooks": {
        "name": "QuickBooks",
        "reality": "Free or basic QuickBooks connectors frequently misclassify Shopify Payments payout fees, gift cards, multi-currency taxes, and refunds.",
        "what_to_pick": "Payout-reconciliation connectors post clean summary journals that match bank deposits to the cent.",
    },
    "xero": {
        "name": "Xero",
        "reality": "Dumping individual Shopify orders straight into Xero hits invoice volume limits and muddies clearing accounts for PayPal, Klarna, and Shop Pay.",
        "what_to_pick": "Dedicated Xero bridge apps group daily payouts, tax jurisdictions, and COGS entries cleanly.",
    },
    "lexoffice-datev": {
        "name": "Lexoffice & DATEV",
        "reality": "German and EU Shopify stores need OSS VAT splits and GoBD-compliant invoice numbering that US accounting connectors ignore.",
        "what_to_pick": "Specialized EU accounting apps sync Shopify payouts and tax rates directly to Lexware Office and DATEV.",
    },
    "airtable": {
        "name": "Airtable",
        "reality": "Zapier glue between Airtable and Shopify breaks on GraphQL rate limits once a catalog passes a few thousand variants or metafields.",
        "what_to_pick": "Two-way spreadsheet and bulk data apps batch-sync Shopify products, inventory, and metafields without hitting API throttling.",
    },
    "google-sheets": {
        "name": "Google Sheets",
        "reality": "Exporting and re-importing CSVs manually wipes metafields or image ordering if one column shifts.",
        "what_to_pick": "Live Google Sheets and bulk import connectors validate Shopify GraphQL fields before applying catalog edits.",
    },
    "notion": {
        "name": "Notion",
        "reality": "Notion has no native Shopify trigger for low-stock alerts, B2B orders, or fulfillment exceptions.",
        "what_to_pick": "Workflow automation apps push filtered Shopify events straight into Notion databases, Slack, or Google Sheets.",
    },
    "hotjar": {
        "name": "Hotjar",
        "reality": "Hotjar has no native app built for Shopify's sandboxed Web Pixels API and prices session recordings aggressively as traffic grows.",
        "what_to_pick": "Shopify-native replay and heatmap apps track add-to-cart drop-offs and checkout steps without blocking main-thread scripts.",
    },
    "vwo-optimizely": {
        "name": "VWO & Optimizely",
        "reality": "Enterprise A/B suites cost $10,000+ per year and flicker client-side DOM elements instead of testing real Shopify prices or shipping thresholds.",
        "what_to_pick": "Shopify split-testing apps test real variant prices, free-shipping bars, and templates cleanly.",
    },
    "server-side-gtm": {
        "name": "Google Tag Manager Server-Side",
        "reality": "Maintaining your own cloud GTM container on Shopify Checkout Extensibility requires custom Customer Events pixel code and ongoing maintenance.",
        "what_to_pick": "Turnkey server-side pixel apps send deduplicated Meta CAPI, TikTok, and Google Ads purchase events in minutes.",
    },
    "patreon": {
        "name": "Patreon",
        "reality": "Patreon takes a platform cut of creator revenue and keeps member profiles disconnected from your Shopify store's physical merch and customer accounts.",
        "what_to_pick": "Native Shopify membership and subscription apps bill through Shopify Payments with 0% extra platform commission.",
    },
    "kajabi-skool": {
        "name": "Kajabi & Skool",
        "reality": "Running courses on a separate subdomain forces buyers to maintain two logins and prevents one-click upsells between digital lessons and physical kits.",
        "what_to_pick": "Digital download and course apps deliver gated video and files inside the buyer's existing Shopify account.",
    },
    "stripe-billing": {
        "name": "Stripe Billing",
        "reality": "Shopify terms require recurring apps to use the official Shopify Subscription APIs instead of redirecting buyers to external Stripe Checkout links.",
        "what_to_pick": "Low-fee Shopify subscription apps use native Selling Plans on Shopify Payments with zero transaction percentage.",
    },
    "cartflows": {
        "name": "CartFlows",
        "reality": "CartFlows is built for WooCommerce and cannot hook into Shopify's native post-purchase checkout extension slot.",
        "what_to_pick": "Native Shopify post-purchase upsell and slide-cart apps add one-click offers between payment and the Thank You page.",
    },
    "funnelish": {
        "name": "Funnelish",
        "reality": "External funnel cloners duplicate order management and often trigger payment gateway reviews when billing outside Shopify Checkout.",
        "what_to_pick": "Fast landing page builders paired with native Shopify bundle and post-purchase extensions keep payments 100% compliant.",
    },
    "linktree": {
        "name": "Linktree & Stan Store",
        "reality": "Sending social traffic to a third-party bio link adds an extra domain hop and loses first-party Meta/TikTok attribution pixels.",
        "what_to_pick": "Shoppable social feed and bio-page apps host fast product grids on your own Shopify domain.",
    },
    "trustpilot": {
        "name": "Trustpilot",
        "reality": "Trustpilot locks Google Seller Ratings and rich product review widgets behind multi-hundred-dollar annual contracts.",
        "what_to_pick": "Shopify review apps include photo/video UGC, automatic Google Shopping XML feeds, and Product rating JSON-LD from $0-$15/month.",
    },
    "weglot-wpml": {
        "name": "Weglot & WPML",
        "reality": "Weglot charges steep tiers by translated word count, so a 2,000-SKU catalog across four languages quickly jumps to hundreds of dollars monthly.",
        "what_to_pick": "Apps built on Shopify Markets Translation API translate unlimited or high-volume catalogs without per-word billing traps.",
    },
    "docusign-rfq": {
        "name": "DocuSign & B2B Quotes",
        "reality": "Emailing PDF quotes manually leaves wholesale buyers waiting and forces staff to re-key line items into Shopify Draft Orders.",
        "what_to_pick": "Request-a-quote and B2B wholesale apps turn cart quote submissions directly into payable Shopify Draft Orders with net terms.",
    },
    "zapier-n8n": {
        "name": "Zapier, Make & n8n",
        "reality": "Paying Zapier per task on every Shopify order webhook gets expensive fast during Q4 flash sales.",
        "what_to_pick": "Combine free native Shopify Flow triggers with specialized Shopify automation apps that offer flat monthly execution.",
    },
}


def esc(text: Any) -> str:
    return html.escape(str(text or ""), quote=True)


def json_ld_script(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    raw = raw.replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>'


def depth_prefix(rel_html: str) -> str:
    parts = rel_html.split("/")
    return "../" * (len(parts) - 1)


def app_for_js(app: dict[str, Any]) -> dict[str, Any]:
    return {
        "slug": app["slug"],
        "name": app["name"],
        "brand": app["brand"],
        "cat": app["primary_category"],
        "bfs": bool(app["built_for_shopify"]),
        "rating": float(app["rating"]),
        "minPrice": float(app["min_paid_price_usd"]),
        "summary": app["pricing_summary"],
        "plans": [
            {
                "name": p["name"],
                "price": float(p["monthly_price_usd"]),
                "devOnly": bool(p["is_dev_only_free"]),
                "cap": p["order_cap"],
                "rule": p["overage_rule"],
            }
            for p in app.get("pricing_plans", [])
        ],
    }


def render_shell(
    *,
    title: str,
    description: str,
    canonical: str,
    prefix: str,
    body_html: str,
    schemas: list[dict[str, Any]],
    catalog: dict[str, Any],
    inline_js: str = "",
) -> str:
    schema_block = "\n  ".join(json_ld_script(s) for s in schemas)
    og_img = f"{catalog['siteBaseUrl']}/assets/og-preview.png"
    js_block = f"\n<script>{inline_js}</script>" if inline_js else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <meta name="google-site-verification" content="{GSC_META_CONTENT}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <link rel="icon" type="image/png" href="{prefix}assets/favicon-32.png" />
  <meta name="theme-color" content="#0f766e" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:image" content="{esc(og_img)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(og_img)}" />
  <link rel="stylesheet" href="{prefix}assets/style.css" />
  {schema_block}
</head>
<body>
<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="{prefix}index.html">
      <span>StackAudit</span>
      <span class="brand-tag">{catalog['storeStats']['totalCatalogApps']:,} Apps Tracked</span>
    </a>
    <nav class="nav-links" aria-label="Primary">
      <a href="{prefix}index.html#calculator">Cost calculator</a>
      <a href="{prefix}index.html#categories">Categories</a>
      <a href="{prefix}index.html#bridges">External tools</a>
      <a href="{prefix}index.html#alternatives">Brand alternatives</a>
      <a href="{esc(catalog['companionOrderEditUrl'])}" target="_blank" rel="noopener">EditFlow Order Editing</a>
      <a class="btn btn--outline btn--sm" href="{esc(catalog['repoUrl'])}" target="_blank" rel="noopener">GitHub CLI</a>
    </nav>
  </div>
</header>
<main>
{body_html}
</main>
<footer class="site-footer">
  <div class="container footer-inner">
    <div>
      StackAudit independent Shopify App Store pricing directory. Data verified {esc(catalog['lastVerified'])}. Not affiliated with Shopify Inc.
    </div>
    <div class="footer-links">
      <a href="{prefix}index.html">Calculator</a>
      <a href="{esc(catalog['repoUrl'])}" target="_blank" rel="noopener">GitHub Repository</a>
      <a href="{esc(catalog['companionOrderEditUrl'])}" target="_blank" rel="noopener">Self-Service Order Editing</a>
      <a href="{prefix}llms.txt">llms.txt</a>
      <a href="{prefix}sitemap.xml">Sitemap</a>
    </div>
  </div>
</footer>{js_block}
<script src="{prefix}assets/calculator.js"></script>
</body>
</html>
"""


def render_editflow_spotlight(category: str, catalog: dict[str, Any]) -> str:
    if category not in ORDER_EDIT_CATEGORIES:
        return ""
    url = catalog["companionOrderEditUrl"]
    return f"""
      <div class="spotlight-box">
        <h3>Flat-rate post-checkout order editing &amp; ticket deflection</h3>
        <p>Stores in {esc(category)} cut 25% to 35% of manual "wrong shipping address" and variant-change tickets by letting buyers edit unfulfilled orders themselves on the Thank You and Customer Account pages. See <a href="{esc(url)}" target="_blank" rel="noopener"><strong>EditFlow for Shopify</strong></a> ($39/mo flat rate, 0% upsell commission, native 30-minute 3PL fulfillment hold).</p>
      </div>"""


def render_app_cards(apps: list[dict[str, Any]], orders: int = 1500) -> str:
    cards = []
    for idx, a in enumerate(apps, 1):
        est = estimate_monthly_cost(a, orders)
        bfs = (
            '<span class="badge badge--bfs">Built for Shopify</span>'
            if a["built_for_shopify"]
            else '<span class="badge badge--standard">Standard listing</span>'
        )
        over = (
            '<span class="badge badge--warn">Usage overages apply</span>'
            if a["has_overage"]
            else '<span class="badge badge--bfs">Predictable tiers</span>'
        )
        feats = a.get("highlights") or []
        if not feats and a.get("pricing_plans"):
            feats = a["pricing_plans"][0].get("features") or []
        feat_items = "".join(f"<li>{esc(f)}</li>" for f in feats[:3])
        feat_ul = f'<ul class="app-list">{feat_items}</ul>' if feat_items else ""
        works = ", ".join(a.get("works_with", [])[:5])
        works_line = f'<div class="app-meta">Integrates with: {esc(works)}</div>' if works else ""

        cards.append(
            f"""        <article class="app-card">
          <div>
            <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;flex-wrap:wrap;">
              <h3>{idx}. {esc(a['name'])}</h3>
              {bfs}
            </div>
            <div class="app-meta">
              Rating: <strong>{a['rating']:.1f} / 5</strong> ({a['reviews_count']:,} reviews, {a['stars_1_pct']}% 1-star) &middot; {over}
            </div>
            <p style="margin:10px 0 8px;font-size:0.93rem;">{esc(a['tagline'] or a['pricing_summary'])}</p>
            <div class="app-meta"><strong>Est. at {orders:,} orders/mo:</strong> ${est['total_usd']:.0f}/mo ({esc(est['plan_name'])}: {esc(est['note'])})</div>
            {works_line}
            {feat_ul}
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:8px;">
            <a class="btn btn--primary btn--sm" href="{esc(a['url'])}" target="_blank" rel="nofollow noopener">View on Shopify App Store</a>
          </div>
        </article>"""
        )
    return '<div class="cards-grid">\n' + "\n".join(cards) + "\n      </div>"


def render_related_links(
    current: dict[str, Any], all_pages: list[dict[str, Any]], prefix: str
) -> str:
    same_cat = [
        p
        for p in all_pages
        if p["url_path"] != current["url_path"]
        and p["url_path"] != "/"
        and p["category"] == current["category"]
    ]
    others = [
        p
        for p in all_pages
        if p["url_path"] != current["url_path"]
        and p["url_path"] != "/"
        and p["category"] != current["category"]
    ]
    picked = (same_cat[:6] + others[:6])[:8]
    if not picked:
        return ""
    items = "\n".join(
        f"""        <a class="dir-link" href="{prefix}{esc(p['rel_html'])}">
          <span class="dir-title">{esc(p['h1'])}</span>
          <span class="dir-sub">{esc(p['category'])} &middot; {esc(p['primary_keyword'])}</span>
        </a>"""
        for p in picked
    )
    return f"""  <section class="section">
    <div class="container">
      <h2>Related Shopify app comparisons</h2>
      <div class="directory-grid">
{items}
      </div>
    </div>
  </section>"""


def faq_schema(faqs: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f["q"],
                "acceptedAnswer": {"@type": "Answer", "text": f["a"]},
            }
            for f in faqs
        ],
    }


def breadcrumb_schema(site_base: str, items: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": i,
                "name": name,
                "item": f"{site_base}/{rel}".rstrip("/") if rel else f"{site_base}/",
            }
            for i, (name, rel) in enumerate(items, 1)
        ],
    }


def build_homepage(
    page: dict[str, Any],
    active_pages: list[dict[str, Any]],
    catalog: dict[str, Any],
) -> str:
    stats = catalog["storeStats"]
    apps_map = catalog["apps"]

    pillars = [p for p in active_pages if p["page_type"] == "01_category_pillar"]
    bridges = [p for p in active_pages if p["page_type"] == "02_external_tool_for_shopify"]
    alts = [p for p in active_pages if p["page_type"] == "03_brand_alternative_bofu"]
    calcs = [p for p in active_pages if p["page_type"] == "05_pricing_calculator"]
    compares = [p for p in active_pages if p["page_type"] == "04_head_to_head_vs"]

    def dir_cards(items: list[dict[str, Any]]) -> str:
        return "\n".join(
            f"""        <a class="dir-link" href="{esc(p['rel_html'])}">
          <span class="dir-title">{esc(p['h1'])}</span>
          <span class="dir-sub">{esc(p['category'])}</span>
        </a>"""
            for p in items
        )

    comp_section = ""
    if compares:
        comp_section = f"""  <section class="section" id="comparisons">
    <div class="container">
      <h2>Head-to-head Shopify app comparisons</h2>
      <p class="section-lead">Side-by-side tier, overage, and Built for Shopify speed breakdowns.</p>
      <div class="directory-grid">
{dir_cards(compares)}
      </div>
    </div>
  </section>"""

    faqs = [
        {
            "q": "How does StackAudit calculate true monthly Shopify app costs?",
            "a": f"StackAudit parses published plan tiers and additional usage charge clauses across {stats['deeplyAnalyzedApps']:,} Shopify App Store listings. When you adjust monthly orders, the calculator applies each plan's order cap, per-ticket fee, or revenue percentage.",
        },
        {
            "q": "Why filter for Built for Shopify apps when replacing legacy tools?",
            "a": "Built for Shopify apps pass Shopify's Core Web Vitals storefront speed checks, use native Admin and Checkout UI Extensions instead of theme code injections, and render directly inside Shopify Admin.",
        },
        {
            "q": "Can I audit my store's app stack from the command line?",
            "a": "Yes. Clone shopping-tools/shopify-app-alternatives from GitHub and run python3 scripts/audit_stack.py --apps helpdesk loop-returns edit-order --orders 1500 to output a full cost and replacement report in table, JSON, or Markdown format.",
        },
        {
            "q": "How do I cut Gorgias ticket bills and returns portal costs at the same time?",
            "a": "Address fixes, variant swaps, and pre-shipment order edits account for 25% to 35% of post-checkout support tickets. Adding a flat-rate self-service extension such as EditFlow lets buyers update unfulfilled orders before your 3PL prints the label.",
        },
    ]
    faq_html = "\n".join(
        f"""        <div class="faq-item">
          <h3>{esc(f['q'])}</h3>
          <p>{esc(f['a'])}</p>
        </div>"""
        for f in faqs
    )

    js_catalog = {slug: app_for_js(a) for slug, a in apps_map.items()}
    inline_js = "window.STACK_CATALOG=" + json.dumps(js_catalog, separators=(",", ":")) + ";"

    body = f"""  <section class="hero">
    <div class="container">
      <h1>{esc(page['h1'])}</h1>
      <div class="answer-box">
        StackAudit tracks published pricing tiers, hidden overage fees, 1-star complaint rates, and Built for Shopify status across <strong>{stats['totalCatalogApps']:,}</strong> Shopify App Store listings. Use the interactive stack calculator below to model your real monthly bill by order volume and find lower-cost replacements.
      </div>
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">Cataloged Shopify apps</div>
          <div class="stat-value">{stats['totalCatalogApps']:,}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Pricing tables parsed</div>
          <div class="stat-value">{stats['deeplyAnalyzedApps']:,}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Built for Shopify certified</div>
          <div class="stat-value">{stats['builtForShopifyApps']:,}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Listings with usage overages</div>
          <div class="stat-value">{stats['appsWithOverageFees']:,}</div>
        </div>
      </div>
    </div>
  </section>

  <section class="section" id="calculator">
    <div class="container">
      <h2>Interactive Shopify app stack cost calculator</h2>
      <p class="section-lead">Add your store's current apps and slide your monthly order volume to see where per-ticket and per-order overages trigger tier jumps.</p>
      <div class="calc-panel" id="stack-calculator-app">
        <div class="calc-controls">
          <div class="control-group">
            <label for="stack-orders">
              <span>Monthly store orders</span>
              <span id="stack-orders-val">1,500 orders/mo</span>
            </label>
            <input type="range" id="stack-orders" min="100" max="10000" step="100" value="1500" />
          </div>
        </div>
        <div class="stack-picker">
          <select id="stack-app-select" aria-label="Choose a Shopify app to add"></select>
          <button type="button" class="btn btn--primary" id="stack-add-btn">Add app to audit</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Current app</th>
                <th>Estimated monthly cost</th>
                <th>Lower-cost Built for Shopify option</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody id="stack-rows-body"></tbody>
          </table>
        </div>
        <div class="calc-summary">
          <div>
            <div class="stat-label">Current monthly bill</div>
            <div class="stat-value" id="stack-current-total">$0/mo</div>
          </div>
          <div>
            <div class="stat-label">Replacement stack bill</div>
            <div class="stat-value" id="stack-opt-total">$0/mo</div>
          </div>
          <div>
            <div class="stat-label">Estimated annual difference</div>
            <div class="stat-value savings-positive" id="stack-annual-savings">$0/yr</div>
          </div>
        </div>
      </div>
      {render_editflow_spotlight("Order editing", catalog)}
    </div>
  </section>

  <section class="section section--white" id="categories">
    <div class="container">
      <h2>Category rankings by real cost and speed ({len(pillars)} hubs)</h2>
      <p class="section-lead">Top-rated apps (4.6+ stars) in high-spend Shopify categories, ranked with priority given to Built for Shopify certification and predictable monthly tiers.</p>
      <div class="directory-grid">
{dir_cards(pillars)}
      </div>
    </div>
  </section>

  <section class="section" id="bridges">
    <div class="container">
      <h2>External SaaS tools for Shopify ({len(bridges)} guides)</h2>
      <p class="section-lead">Moving from WordPress, Webflow, or general B2B tools? Check whether an official connector exists and compare native Shopify replacements.</p>
      <div class="directory-grid">
{dir_cards(bridges)}
      </div>
    </div>
  </section>

  <section class="section section--white" id="alternatives">
    <div class="container">
      <h2>High-cost brand alternatives ({len(alts)} breakdowns)</h2>
      <p class="section-lead">Side-by-side pricing, 1-star complaint ratios, and flat-rate replacements for expensive incumbents.</p>
      <div class="directory-grid">
{dir_cards(alts)}
      </div>
    </div>
  </section>

  <section class="section" id="pricing-calculators">
    <div class="container">
      <h2>Interactive app pricing &amp; overage calculators ({len(calcs)} tools)</h2>
      <p class="section-lead">Simulate monthly bills at 100 to 10,000 orders for multi-tier apps with ticket, order, or revenue fees.</p>
      <div class="directory-grid">
{dir_cards(calcs)}
      </div>
    </div>
  </section>
{comp_section}
  <section class="section section--white" id="faq">
    <div class="container">
      <h2>Frequently asked questions</h2>
      <div class="faq-list">
{faq_html}
      </div>
    </div>
  </section>"""

    app_schema = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "StackAudit Shopify App Cost Calculator",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web, macOS, Linux, Windows (Python 3 CLI)",
        "url": f"{catalog['siteBaseUrl']}/",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        "description": "Free interactive calculator and CLI auditor comparing published tiers, overage fees, and Built for Shopify alternatives across 29,115 Shopify apps.",
    }
    description = (
        f"Compare real pricing tiers, hidden overages, 1-star complaint rates, and Built for Shopify "
        f"alternatives across {stats['totalCatalogApps']:,} Shopify apps."
    )
    return render_shell(
        title=page["title"],
        description=description,
        canonical=f"{catalog['siteBaseUrl']}/",
        prefix="",
        body_html=body,
        schemas=[app_schema, faq_schema(faqs)],
        catalog=catalog,
        inline_js=inline_js,
    )


def build_subpage(
    page: dict[str, Any],
    all_pages: list[dict[str, Any]],
    catalog: dict[str, Any],
) -> str:
    ptype = page["page_type"]
    apps_map = catalog["apps"]
    prefix = depth_prefix(page["rel_html"])
    canonical = f"{catalog['siteBaseUrl']}/{page['rel_html']}"
    recs = [apps_map[s] for s in page["recommended_slugs"] if s in apps_map]

    donor: dict[str, Any] | None = None
    vs_pair: list[dict[str, Any]] = []
    if ptype in ("03_brand_alternative_bofu", "05_pricing_calculator"):
        donor = apps_map.get(page["donor_app_slug"])
    elif ptype == "04_head_to_head_vs":
        parts = [s.strip() for s in page["donor_app_slug"].split(" vs ") if s.strip()]
        vs_pair = [apps_map[s] for s in parts if s in apps_map]

    # Direct 50-word self-contained answer block + description
    top1 = recs[0] if recs else None
    top2 = recs[1] if len(recs) > 1 else None
    inline_js = ""
    calc_section = ""
    fairness_html = ""
    extra_table_html = ""

    if ptype == "01_category_pillar":
        cat = page["category"]
        t1_desc = (
            f"{top1['name']} (${top1['min_paid_price_usd']:.0f}/mo minimum, {top1['rating']:.1f}/5 across {top1['reviews_count']:,} reviews)"
            if top1
            else "native Built for Shopify apps"
        )
        t2_desc = (
            f" and {top2['name']} (${top2['min_paid_price_usd']:.0f}/mo minimum)"
            if top2
            else ""
        )
        answer = (
            f"The top-rated {cat.lower()} apps for Shopify in 2026 based on published tier pricing, low 1-star complaint ratios, "
            f"and Built for Shopify speed certification are {t1_desc}{t2_desc}. "
            f"Stores processing 1,000+ monthly orders save the most by choosing flat monthly tiers without per-order overage charges."
        )
        description = f"Compare the top {cat} apps for Shopify by real monthly cost at 1,500 orders, overage fees, 1-star ratio, and Built for Shopify certification."
        rows_tr = "\n".join(
            f"<tr><td><strong>{esc(a['name'])}</strong></td>"
            f"<td>{'Built for Shopify' if a['built_for_shopify'] else 'Standard'}</td>"
            f"<td>{a['rating']:.1f} ({a['reviews_count']:,})</td>"
            f"<td>{a['stars_1_pct']}%</td>"
            f"<td>${estimate_monthly_cost(a, 500)['total_usd']:.0f}/mo</td>"
            f"<td>${estimate_monthly_cost(a, 2000)['total_usd']:.0f}/mo</td></tr>"
            for a in recs
        )
        extra_table_html = f"""  <section class="section">
    <div class="container">
      <h2>{esc(cat)} pricing &amp; complaint comparison</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>App</th>
              <th>Certification</th>
              <th>Rating (Reviews)</th>
              <th>1-Star Share</th>
              <th>Est. at 500 orders</th>
              <th>Est. at 2,000 orders</th>
            </tr>
          </thead>
          <tbody>
{rows_tr}
          </tbody>
        </table>
      </div>
      {render_editflow_spotlight(cat, catalog)}
    </div>
  </section>"""
        faqs = [
            {
                "q": f"Which {cat.lower()} app for Shopify has the lowest total cost at 1,500 orders?",
                "a": (
                    f"Among high-rated {cat.lower()} listings, {top1['name']} estimates around ${estimate_monthly_cost(top1, 1500)['total_usd']:.0f}/month at 1,500 monthly orders."
                    if top1
                    else f"Compare each {cat.lower()} tier's order limit before installing."
                ),
            },
            {
                "q": f"Do {cat.lower()} apps slow down Shopify storefront Core Web Vitals?",
                "a": f"Apps carrying the Built for Shopify badge use lightweight App Blocks and native extensions instead of injecting blocking legacy scripts into theme.liquid.",
            },
            {
                "q": f"What hidden fees appear in {cat.lower()} Shopify apps?",
                "a": "Watch the additional charges line under each published plan for per-order overages, automated ticket charges, or percentage cuts on upsell revenue.",
            },
        ]

    elif ptype == "02_external_tool_for_shopify":
        ext_slug = page["donor_app_slug"]
        ctx = EXTERNAL_TOOL_CONTEXT.get(
            ext_slug,
            {
                "name": ext_slug.replace("-", " ").title(),
                "reality": "Generic external SaaS connectors often lack native access to Shopify Checkout Extensibility, cart tokens, and Admin metafields.",
                "what_to_pick": "Shopify-native apps in this category connect directly to orders, variants, and Shopify Flow without brittle webhook glue.",
            },
        )
        ename = ctx["name"]
        pick_txt = (
            f"The strongest native Shopify replacements are {top1['name']} ({top1['rating']:.1f}/5, from ${top1['min_paid_price_usd']:.0f}/mo)"
            + (f" and {top2['name']} ({top2['rating']:.1f}/5)." if top2 else ".")
            if top1
            else "See the native Shopify apps ranked below."
        )
        answer = f"{ctx['reality']} {ctx['what_to_pick']} {pick_txt}"
        description = f"Compare {ename} connectors and native Built for Shopify {page['category'].lower()} replacements by real monthly pricing, checkout integration, and speed."
        extra_table_html = f"""  <section class="section">
    <div class="container">
      <h2>Why {esc(ename)} behaves differently on Shopify</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Check</th>
              <th>External {esc(ename)} + Webhook Glue</th>
              <th>Native Shopify {esc(page['category'])} Apps</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Billing &amp; seats</strong></td>
              <td>Separate external invoice + connector subscription</td>
              <td>Unified on your monthly Shopify bill</td>
            </tr>
            <tr>
              <td><strong>Checkout &amp; order data</strong></td>
              <td>Delayed sync or iframe embeds</td>
              <td>Direct GraphQL Admin, Cart, and UI Extensions access</td>
            </tr>
            <tr>
              <td><strong>Storefront speed</strong></td>
              <td>Third-party external JS bundle</td>
              <td>Shopify CDN App Embeds (Built for Shopify tested)</td>
            </tr>
          </tbody>
        </table>
      </div>
      {render_editflow_spotlight(page['category'], catalog)}
    </div>
  </section>"""
        faqs = [
            {
                "q": f"Is there an official {ename} app for Shopify?",
                "a": f"{ctx['reality']} Most growing stores choose a purpose-built Shopify {page['category'].lower()} app instead of maintaining Zapier bridges.",
            },
            {
                "q": f"What is the best {ename} alternative built specifically for Shopify?",
                "a": (
                    f"{top1['name']} ({top1['rating']:.1f}/5 across {top1['reviews_count']:,} reviews) is the top-ranked native option in {page['category']}."
                    if top1
                    else f"Choose a Built for Shopify certified app in {page['category']}."
                ),
            },
        ]

    elif ptype in ("03_brand_alternative_bofu", "05_pricing_calculator") and donor:
        bname = donor["brand"]
        d_est = estimate_monthly_cost(donor, 1500)
        bfs_note = (
            "carries Built for Shopify certification"
            if donor["built_for_shopify"]
            else "does not currently hold the Built for Shopify badge"
        )
        alt_line = (
            f"The top lower-cost alternative is {top1['name']} (~${estimate_monthly_cost(top1, 1500)['total_usd']:.0f}/mo at 1,500 orders, {top1['rating']:.1f}/5)."
            if top1
            else ""
        )
        answer = (
            f"{donor['name']} ({donor['rating']:.1f}/5 across {donor['reviews_count']:,} reviews, {donor['stars_1_pct']}% 1-star complaints) "
            f"{bfs_note} and estimates around ${d_est['total_usd']:.0f}/month at 1,500 monthly orders ({d_est['plan_name']}: {d_est['note']}). "
            f"{alt_line}"
        )
        description = (
            f"Compare {bname} Shopify pricing, overage charges, and {donor['stars_1_pct']}% 1-star complaints against faster flat-rate {page['category'].lower()} alternatives."
        )

        calc_apps = [app_for_js(donor)] + [app_for_js(a) for a in recs[:4]]
        inline_js = "window.PAGE_CALC_APPS=" + json.dumps(calc_apps, separators=(",", ":")) + ";"

        plan_rows = "\n".join(
            f"<tr><td><strong>{esc(p['name'])}</strong></td>"
            f"<td>{esc(p['price_label'])}</td>"
            f"<td>{p['trial_days']} days</td>"
            f"<td>{esc(p['additional_charges'] or 'None listed')}</td>"
            f"<td>{esc('; '.join(p['features'][:3]) or 'Standard tier features')}</td></tr>"
            for p in donor.get("pricing_plans", [])
        )
        if not plan_rows:
            plan_rows = f"<tr><td>Published summary</td><td>{esc(donor['pricing_summary'])}</td><td>{donor['free_trial_days']} days</td><td>See listing</td><td>{esc(donor['tagline'])}</td></tr>"

        calc_section = f"""  <section class="section" id="volume-calculator">
    <div class="container">
      <h2>{esc(bname)} cost vs alternatives by monthly order volume</h2>
      <p class="section-lead">Drag the slider to compare {esc(bname)}'s published tiers and usage overages against top {esc(page['category'].lower())} replacements.</p>
      <div class="calc-panel" id="page-volume-calc">
        <div class="calc-controls">
          <div class="control-group">
            <label for="calc-orders-range">
              <span>Monthly store orders (<span id="calc-tickets-val">270 tickets/mo</span>)</span>
              <span id="calc-orders-val">1,500 orders/mo</span>
            </label>
            <input type="range" id="calc-orders-range" min="100" max="10000" step="100" value="1500" />
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>App</th>
                <th>Matched tier &amp; overage note</th>
                <th>Estimated monthly</th>
                <th>Annual difference</th>
              </tr>
            </thead>
            <tbody id="calc-comparison-body"></tbody>
          </table>
        </div>
        <p style="margin:14px 0 0;font-weight:600;" id="calc-annual-diff"></p>
      </div>

      <h3 style="margin:28px 0 12px;">Published {esc(donor['name'])} pricing tiers</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Tier</th>
              <th>Published price</th>
              <th>Free trial</th>
              <th>Additional usage charges</th>
              <th>Included limits</th>
            </tr>
          </thead>
          <tbody>
{plan_rows}
          </tbody>
        </table>
      </div>
      {render_editflow_spotlight(page['category'], catalog)}
    </div>
  </section>"""

        works_txt = ", ".join(donor.get("works_with", [])[:5]) or "existing enterprise workflows"
        fairness_html = f"""      <div class="fairness-box">
        <h3>When to stay with {esc(bname)}</h3>
        <p>Keep {esc(donor['name'])} if your operations team already relies heavily on its native integrations ({esc(works_txt)}) or multi-seat enterprise workflows that justify paying ${donor['max_paid_price_usd']:.0f}/month at scale. Switching pays off fastest when you are paying overage fees for volume caps you do not need.</p>
      </div>"""

        faqs = [
            {
                "q": f"How much does {bname} actually cost on Shopify at 1,500 orders per month?",
                "a": f"Based on published Shopify App Store plans verified on {catalog['lastVerified']}, {donor['name']} estimates around ${d_est['total_usd']:.0f}/month on the {d_est['plan_name']} ({d_est['note']}).",
            },
            {
                "q": f"Is {bname} Built for Shopify certified?",
                "a": (
                    f"Yes, {donor['name']} currently holds the Built for Shopify badge."
                    if donor["built_for_shopify"]
                    else f"No, {donor['name']} does not currently carry the Built for Shopify badge on its public App Store listing."
                ),
            },
            {
                "q": f"What is the best lower-cost {bname} alternative for Shopify?",
                "a": (
                    f"{top1['name']} ({top1['rating']:.1f}/5, {top1['reviews_count']:,} reviews) is the top-ranked replacement in {page['category']}, estimating ${estimate_monthly_cost(top1, 1500)['total_usd']:.0f}/month at 1,500 orders."
                    if top1
                    else f"Compare flat-rate {page['category'].lower()} apps in the table above."
                ),
            },
        ]

    elif ptype == "04_head_to_head_vs" and len(vs_pair) == 2:
        a, b = vs_pair[0], vs_pair[1]
        ea, eb = estimate_monthly_cost(a, 1500), estimate_monthly_cost(b, 1500)
        cheaper = a if ea["total_usd"] <= eb["total_usd"] else b
        answer = (
            f"Comparing {a['name']} ({a['rating']:.1f}/5, {a['reviews_count']:,} reviews) against {b['name']} "
            f"({b['rating']:.1f}/5, {b['reviews_count']:,} reviews): at 1,500 monthly orders, {a['brand']} estimates "
            f"${ea['total_usd']:.0f}/month while {b['brand']} estimates ${eb['total_usd']:.0f}/month, making {cheaper['brand']} lower cost at mid-market volume."
        )
        description = f"Side-by-side comparison of {a['brand']} vs {b['brand']} for Shopify: real pricing at 1,500 orders, overage rules, 1-star complaints, and Built for Shopify speed."
        calc_apps = [app_for_js(a), app_for_js(b)]
        inline_js = "window.PAGE_CALC_APPS=" + json.dumps(calc_apps, separators=(",", ":")) + ";"
        recs = [a, b]
        calc_section = f"""  <section class="section">
    <div class="container">
      <h2>{esc(a['brand'])} vs {esc(b['brand'])} side-by-side metrics</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Metric</th>
              <th>{esc(a['name'])}</th>
              <th>{esc(b['name'])}</th>
            </tr>
          </thead>
          <tbody>
            <tr><td><strong>Built for Shopify</strong></td><td>{'Yes' if a['built_for_shopify'] else 'No'}</td><td>{'Yes' if b['built_for_shopify'] else 'No'}</td></tr>
            <tr><td><strong>Rating &amp; reviews</strong></td><td>{a['rating']:.1f} / 5 ({a['reviews_count']:,} reviews)</td><td>{b['rating']:.1f} / 5 ({b['reviews_count']:,} reviews)</td></tr>
            <tr><td><strong>1-star complaint share</strong></td><td>{a['stars_1_pct']}%</td><td>{b['stars_1_pct']}%</td></tr>
            <tr><td><strong>Free plan / trial</strong></td><td>{'Free plan' if a['has_free_plan'] else f"{a['free_trial_days']}-day trial"}</td><td>{'Free plan' if b['has_free_plan'] else f"{b['free_trial_days']}-day trial"}</td></tr>
            <tr><td><strong>Est. bill at 1,500 orders</strong></td><td><strong>${ea['total_usd']:.0f}/mo</strong> ({esc(ea['plan_name'])})</td><td><strong>${eb['total_usd']:.0f}/mo</strong> ({esc(eb['plan_name'])})</td></tr>
            <tr><td><strong>Works with</strong></td><td>{esc(', '.join(a.get('works_with', [])[:5]) or 'Shopify Admin')}</td><td>{esc(', '.join(b.get('works_with', [])[:5]) or 'Shopify Admin')}</td></tr>
          </tbody>
        </table>
      </div>
      <div class="calc-panel" id="page-volume-calc" style="margin-top:22px;">
        <div class="control-group">
          <label for="calc-orders-range">
            <span>Simulate monthly order volume (<span id="calc-tickets-val">270 tickets/mo</span>)</span>
            <span id="calc-orders-val">1,500 orders/mo</span>
          </label>
          <input type="range" id="calc-orders-range" min="100" max="10000" step="100" value="1500" />
        </div>
        <div class="table-wrap" style="margin-top:14px;">
          <table>
            <thead><tr><th>App</th><th>Matched tier</th><th>Est. monthly</th><th>Annual difference</th></tr></thead>
            <tbody id="calc-comparison-body"></tbody>
          </table>
        </div>
      </div>
      {render_editflow_spotlight(page['category'], catalog)}
    </div>
  </section>"""
        faqs = [
            {
                "q": f"Is {a['brand']} cheaper than {b['brand']} on Shopify?",
                "a": f"At 1,500 monthly orders, {a['brand']} estimates ${ea['total_usd']:.0f}/month compared with ${eb['total_usd']:.0f}/month for {b['brand']}.",
            },
            {
                "q": f"Which has higher merchant ratings, {a['brand']} or {b['brand']}?",
                "a": f"{a['brand']} holds a {a['rating']:.1f}/5 rating ({a['stars_1_pct']}% 1-star reviews), while {b['brand']} holds {b['rating']:.1f}/5 ({b['stars_1_pct']}% 1-star reviews).",
            },
        ]
    else:
        answer = f"Compare published pricing tiers, usage overage rules, and Built for Shopify replacements in {page['category']}."
        description = answer
        faqs = [
            {
                "q": f"How often is {page['category']} pricing updated?",
                "a": f"All plan tiers and usage fees were verified from public Shopify App Store listings on {catalog['lastVerified']}.",
            }
        ]

    faq_html = "\n".join(
        f"""        <div class="faq-item">
          <h3>{esc(f['q'])}</h3>
          <p>{esc(f['a'])}</p>
        </div>"""
        for f in faqs
    )

    body = f"""  <section class="hero">
    <div class="container">
      <div class="breadcrumbs">
        <a href="{prefix}index.html">StackAudit</a> / <span>{esc(page['category'])}</span>
      </div>
      <h1>{esc(page['h1'])}</h1>
      <div class="answer-box">{esc(answer)}</div>
      <div class="meta-strip">
        <span>Category: <strong>{esc(page['category'])}</strong></span>
        <span>Pricing verified: <strong>{esc(catalog['lastVerified'])}</strong></span>
        <span>Dataset: <strong>29,115 Shopify apps</strong></span>
      </div>
    </div>
  </section>
{calc_section}
{extra_table_html}
  <section class="section section--white">
    <div class="container">
      <h2>Top {esc(page['category'])} apps compared</h2>
      <p class="section-lead">Ranked by Built for Shopify certification, low 1-star complaint share, and predictable monthly cost at 1,500 orders.</p>
      {render_app_cards(recs, orders=1500)}
{fairness_html}
    </div>
  </section>
{render_related_links(page, all_pages, prefix)}
  <section class="section section--white">
    <div class="container">
      <h2>Frequently asked questions</h2>
      <div class="faq-list">
{faq_html}
      </div>
    </div>
  </section>"""

    item_list_schema = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": page["h1"],
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "item": {
                    "@type": "SoftwareApplication",
                    "name": a["name"],
                    "applicationCategory": "EcommerceApplication",
                    "operatingSystem": "Shopify",
                    "url": a["url"],
                    "offers": {
                        "@type": "Offer",
                        "price": f"{a['min_paid_price_usd']:.2f}",
                        "priceCurrency": "USD",
                    },
                    **(
                        {
                            "aggregateRating": {
                                "@type": "AggregateRating",
                                "ratingValue": f"{a['rating']:.1f}",
                                "reviewCount": str(max(1, a["reviews_count"])),
                            }
                        }
                        if a["reviews_count"] > 0 and a["rating"] > 0
                        else {}
                    ),
                },
            }
            for idx, a in enumerate(recs, 1)
        ],
    }
    crumbs = breadcrumb_schema(
        catalog["siteBaseUrl"],
        [("StackAudit", ""), (page["category"], "index.html#categories"), (page["h1"], page["rel_html"])],
    )
    return render_shell(
        title=page["title"],
        description=description,
        canonical=canonical,
        prefix=prefix,
        body_html=body,
        schemas=[item_list_schema, faq_schema(faqs), crumbs],
        catalog=catalog,
        inline_js=inline_js,
    )


def write_llms_and_seo_files(active_pages: list[dict[str, Any]], catalog: dict[str, Any]) -> None:
    base = catalog["siteBaseUrl"]
    lastmod = catalog["lastVerified"]

    # 1. .nojekyll & robots.txt (open to all search and AI citation crawlers)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    robots = "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "",
            "User-agent: OAI-SearchBot",
            "Allow: /",
            "",
            "User-agent: ChatGPT-User",
            "Allow: /",
            "",
            "User-agent: PerplexityBot",
            "Allow: /",
            "",
            "User-agent: Claude-SearchBot",
            "Allow: /",
            "",
            f"Sitemap: {base}/sitemap.xml",
            "",
        ]
    )
    (DOCS / "robots.txt").write_text(robots, encoding="utf-8")

    # 2. sitemap.xml
    urls_xml = []
    for p in active_pages:
        loc = f"{base}/" if p["rel_html"] == "index.html" else f"{base}/{p['rel_html']}"
        prio = "1.0" if p["rel_html"] == "index.html" else "0.8"
        urls_xml.append(
            f"  <url>\n    <loc>{esc(loc)}</loc>\n    <lastmod>{lastmod}</lastmod>\n    <priority>{prio}</priority>\n  </url>"
        )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls_xml)
        + "\n</urlset>\n"
    )
    (DOCS / "sitemap.xml").write_text(sitemap, encoding="utf-8")

    # 3. llms.txt & llms-full.txt
    stats = catalog["storeStats"]
    lines = [
        "# StackAudit: Shopify App Alternatives & True Pricing Calculator",
        "",
        f"> Independent pricing, overage fee, 1-star complaint, and Built for Shopify speed directory covering {stats['totalCatalogApps']:,} Shopify App Store listings.",
        "",
        "## Summary",
        f"StackAudit parses {stats['deeplyAnalyzedApps']:,} public Shopify App Store pricing tables to help merchants and developers calculate true monthly bills at 100 to 10,000 monthly orders, spot per-ticket and per-order overage traps, and switch to Built for Shopify certified replacements.",
        "",
        "## CLI Usage",
        "- Audit a full app stack: `python3 scripts/audit_stack.py --apps helpdesk loop-returns edit-order --orders 1500`",
        "- Find cheaper alternatives for one app: `python3 scripts/audit_stack.py --alternatives helpdesk --orders 2000`",
        "- Filter category by Built for Shopify: `python3 scripts/audit_stack.py --category Subscriptions --bfs-only`",
        "",
        "## Companion Native Extension",
        f"- [EditFlow Self-Service Order Editing & Post-Purchase Upsells]({catalog['companionOrderEditUrl']}): Flat-rate ($39/mo, 0% revenue cut) Shopify Customer Account UI Extension for address fixes, size swaps, 30-minute 3PL holds, and native Store Credit exchanges.",
        "",
        "## Published Guides & Calculators",
    ]
    for p in active_pages:
        loc = f"{base}/" if p["rel_html"] == "index.html" else f"{base}/{p['rel_html']}"
        lines.append(f"- [{p['h1']}]({loc}): {p['category']} ({p['primary_keyword']})")

    llms_txt = "\n".join(lines) + "\n"
    (DOCS / "llms.txt").write_text(llms_txt, encoding="utf-8")
    (ROOT / "llms.txt").write_text(llms_txt, encoding="utf-8")

    # llms-full.txt includes top 80 app pricing & overage facts
    apps_list = sorted(
        catalog["apps"].values(),
        key=lambda a: a["reviews_count"],
        reverse=True,
    )[:80]
    full_lines = list(lines) + ["", "## Verified Pricing & Complaint Snapshots (Top 80 Apps)"]
    for a in apps_list:
        est = estimate_monthly_cost(a, 1500)
        bfs = "Built for Shopify" if a["built_for_shopify"] else "Standard"
        full_lines.append(
            f"- {a['name']} ({a['primary_category']}, {bfs}): {a['rating']:.1f}/5 ({a['reviews_count']} reviews, "
            f"{a['stars_1_pct']}% 1-star). Est. ${est['total_usd']:.0f}/mo at 1,500 orders ({est['plan_name']}: {est['note']})."
        )
    (DOCS / "llms-full.txt").write_text("\n".join(full_lines) + "\n", encoding="utf-8")


def main() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    active_pages = json.loads(ACTIVE_PATH.read_text(encoding="utf-8"))

    # Clean old HTML pages before writing active set
    for old_html in DOCS.rglob("*.html"):
        old_html.unlink()

    for page in active_pages:
        out_path = DOCS / page["rel_html"]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if page["rel_html"] == "index.html":
            html_out = build_homepage(page, active_pages, catalog)
        else:
            html_out = build_subpage(page, active_pages, catalog)
        out_path.write_text(html_out, encoding="utf-8")

    write_llms_and_seo_files(active_pages, catalog)
    print(f"Built {len(active_pages)} HTML pages, sitemap.xml, robots.txt, and llms.txt in {DOCS}")


if __name__ == "__main__":
    main()
