(function () {
  "use strict";

  function estimateCost(app, orders, tickets) {
    var plans = (app.plans || []).filter(function (p) {
      return !p.devOnly;
    });
    if (!plans.length) {
      var minP = Number(app.minPrice || 0);
      return { plan: "Published tier", base: minP, overage: 0, total: minP, note: app.summary || "Free to install" };
    }
    plans.sort(function (a, b) {
      return a.price - b.price;
    });
    var thresholds = [150, 800, 2500, 7500, 20000, 100000];
    var best = null;

    for (var i = 0; i < plans.length; i++) {
      var p = plans[i];
      var base = Number(p.price || 0);
      var overage = 0;
      var notes = [];
      var rule = p.rule;

      if (rule && rule.type === "per_unit") {
        var isTicket = rule.unit === "ticket" || rule.unit === "resolution" || rule.unit === "conversation";
        var vol = isTicket ? tickets : orders;
        var inc = p.cap ? p.cap : (base <= 20 ? 50 : Math.round(base * 5));
        var extra = Math.max(0, vol - inc);
        if (extra > 0) {
          var batches = Math.ceil(extra / Math.max(1, rule.per_units || 1));
          overage = Math.round(batches * rule.usd * 100) / 100;
          notes.push("+$" + Math.round(overage) + " overage");
        }
      } else if (p.cap && orders > p.cap && i < plans.length - 1) {
        continue;
      } else if (!p.cap && plans.length > 1) {
        var lim = thresholds[Math.min(i, thresholds.length - 1)];
        if (orders > lim && i < plans.length - 1) {
          continue;
        }
      }

      if (rule && rule.type === "revenue_pct") {
        var cut = Math.round(orders * 0.05 * 65 * (rule.pct / 100) * 100) / 100;
        overage += cut;
        notes.push("~$" + Math.round(cut) + " rev share");
      }

      var total = Math.round((base + overage) * 100) / 100;
      var cand = {
        plan: p.name || "Standard",
        base: base,
        overage: overage,
        total: total,
        note: notes.length ? notes.join(", ") : "Flat monthly tier"
      };
      if (!best || cand.total < best.total) {
        best = cand;
      }
    }

    if (!best) {
      var last = plans[plans.length - 1];
      best = { plan: last.name, base: last.price, overage: 0, total: last.price, note: "High-volume tier" };
    }
    return best;
  }

  function fmtUsd(n) {
    return "$" + Math.round(n).toLocaleString("en-US");
  }

  // 1. Single-page order volume calculator (on /alternatives/, /pricing/, /compare/)
  var pageCalc = document.getElementById("page-volume-calc");
  if (pageCalc && window.PAGE_CALC_APPS) {
    var orderSlider = document.getElementById("calc-orders-range");
    var orderOut = document.getElementById("calc-orders-val");
    var ticketOut = document.getElementById("calc-tickets-val");
    var tbody = document.getElementById("calc-comparison-body");
    var savingBanner = document.getElementById("calc-annual-diff");

    var renderPageCalc = function () {
      var orders = Number(orderSlider.value || 1500);
      var tickets = Math.max(30, Math.round(orders * 0.18));
      if (orderOut) orderOut.textContent = orders.toLocaleString("en-US") + " orders/mo";
      if (ticketOut) ticketOut.textContent = tickets.toLocaleString("en-US") + " tickets/mo";

      var apps = window.PAGE_CALC_APPS;
      if (!apps.length || !tbody) return;

      var donorEst = estimateCost(apps[0], orders, tickets);
      var lowestAlt = donorEst.total;
      var rowsHtml = "";

      for (var i = 0; i < apps.length; i++) {
        var a = apps[i];
        var est = estimateCost(a, orders, tickets);
        if (i > 0 && est.total < lowestAlt) {
          lowestAlt = est.total;
        }
        var diffYr = Math.round((donorEst.total - est.total) * 12);
        var diffCell = i === 0
          ? "Baseline"
          : (diffYr > 0 ? '<span class="savings-positive">Save ' + fmtUsd(diffYr) + "/yr</span>" : "+" + fmtUsd(Math.abs(diffYr)) + "/yr");
        var bfsBadge = a.bfs
          ? '<span class="badge badge--bfs">Built for Shopify</span>'
          : '<span class="badge badge--standard">Standard</span>';

        rowsHtml += "<tr>" +
          "<td><strong>" + a.name + "</strong><div class=\"app-meta\">" + bfsBadge + "</div></td>" +
          "<td>" + est.plan + "<div class=\"app-meta\">" + est.note + "</div></td>" +
          "<td><strong>" + fmtUsd(est.total) + "/mo</strong></td>" +
          "<td>" + diffCell + "</td>" +
          "</tr>";
      }
      tbody.innerHTML = rowsHtml;
      if (savingBanner) {
        var maxSave = Math.max(0, Math.round((donorEst.total - lowestAlt) * 12));
        savingBanner.textContent = maxSave > 0
          ? fmtUsd(maxSave) + "/year lower than " + apps[0].brand + " at " + orders.toLocaleString("en-US") + " orders/mo"
          : "Flat tier comparison at " + orders.toLocaleString("en-US") + " orders/mo";
      }
    };

    orderSlider.addEventListener("input", renderPageCalc);
    renderPageCalc();
  }

  // 2. Homepage full App Stack Cost Calculator
  var stackRoot = document.getElementById("stack-calculator-app");
  if (stackRoot && window.STACK_CATALOG) {
    var catalog = window.STACK_CATALOG;
    var activeSlugs = ["helpdesk", "loop-returns", "edit-order", "triple-whale"].filter(function (s) {
      return Boolean(catalog[s]);
    });
    if (activeSlugs.length < 3) {
      activeSlugs = Object.keys(catalog).slice(0, 4);
    }

    var sOrders = document.getElementById("stack-orders");
    var sOrdersVal = document.getElementById("stack-orders-val");
    var sSelect = document.getElementById("stack-app-select");
    var sAddBtn = document.getElementById("stack-add-btn");
    var sBody = document.getElementById("stack-rows-body");
    var sCurrTotal = document.getElementById("stack-current-total");
    var sOptTotal = document.getElementById("stack-opt-total");
    var sYrSave = document.getElementById("stack-annual-savings");

    var sortedSlugs = Object.keys(catalog).sort(function (a, b) {
      return catalog[a].name.localeCompare(catalog[b].name);
    });
    if (sSelect) {
      var opts = "";
      for (var k = 0; k < sortedSlugs.length; k++) {
        var item = catalog[sortedSlugs[k]];
        opts += '<option value="' + sortedSlugs[k] + '">' + item.name + " (" + item.cat + ")</option>";
      }
      sSelect.innerHTML = opts;
    }

    var findBestReplacement = function (app, slug, orders, tickets) {
      var bestSlug = null;
      var bestEst = null;
      for (var key in catalog) {
        if (key === slug) continue;
        var cand = catalog[key];
        if (cand.cat !== app.cat || cand.rating < 4.6) continue;
        var est = estimateCost(cand, orders, tickets);
        if (!bestEst || (cand.bfs && !catalog[bestSlug].bfs && est.total <= bestEst.total + 15) || est.total < bestEst.total) {
          bestSlug = key;
          bestEst = est;
        }
      }
      return bestSlug ? { app: catalog[bestSlug], est: bestEst } : null;
    };

    var renderStack = function () {
      var orders = Number(sOrders.value || 1500);
      var tickets = Math.max(30, Math.round(orders * 0.18));
      if (sOrdersVal) sOrdersVal.textContent = orders.toLocaleString("en-US") + " orders/mo";

      var curSum = 0;
      var optSum = 0;
      var html = "";

      activeSlugs.forEach(function (slug) {
        var app = catalog[slug];
        if (!app) return;
        var est = estimateCost(app, orders, tickets);
        var rep = findBestReplacement(app, slug, orders, tickets);
        var useRep = rep && rep.est.total < est.total;
        var newCost = useRep ? rep.est.total : est.total;
        curSum += est.total;
        optSum += newCost;

        var repHtml = useRep
          ? "<strong>" + rep.app.name + "</strong> (" + fmtUsd(rep.est.total) + "/mo" + (rep.app.bfs ? ", BFS" : "") + ")"
          : "Current tier is already low cost";

        html += "<tr>" +
          "<td><strong>" + app.name + "</strong><div class=\"app-meta\">" + app.cat + "</div></td>" +
          "<td>" + fmtUsd(est.total) + "/mo<div class=\"app-meta\">" + est.plan + " (" + est.note + ")</div></td>" +
          "<td>" + repHtml + "</td>" +
          '<td><button type="button" class="btn btn--outline btn--sm" data-remove="' + slug + '">Remove</button></td>' +
          "</tr>";
      });

      sBody.innerHTML = html || '<tr><td colspan="4">Select an app above to calculate stack costs.</td></tr>';
      if (sCurrTotal) sCurrTotal.textContent = fmtUsd(curSum) + "/mo";
      if (sOptTotal) sOptTotal.textContent = fmtUsd(optSum) + "/mo";
      if (sYrSave) sYrSave.textContent = fmtUsd(Math.max(0, (curSum - optSum) * 12)) + "/yr";

      var btns = sBody.querySelectorAll("[data-remove]");
      for (var b = 0; b < btns.length; b++) {
        btns[b].addEventListener("click", function (ev) {
          var target = ev.currentTarget.getAttribute("data-remove");
          activeSlugs = activeSlugs.filter(function (s) {
            return s !== target;
          });
          renderStack();
        });
      }
    };

    if (sAddBtn && sSelect) {
      sAddBtn.addEventListener("click", function () {
        var val = sSelect.value;
        if (val && activeSlugs.indexOf(val) === -1) {
          activeSlugs.push(val);
          renderStack();
        }
      });
    }
    sOrders.addEventListener("input", renderStack);
    renderStack();
  }
})();
