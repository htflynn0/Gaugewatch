// Gaugewatch: small enhancements on top of complete pages (ADR-0003).
//
// Every page shows all its information without this script. It only adds:
// - a tooltip on the map's flagged dots, on hover and on keyboard focus;
// - highlighting: a flagged-gauge table row and its map dot light up together;
// - a filter box above each flagged-gauge table.
// Plain JavaScript, no libraries, loaded with `defer`.
(function () {
  "use strict";

  // Words for each health, matching the map key on the overview page.
  var HEALTH_WORDS = {
    healthy: "Healthy",
    late: "Late",
    stale: "Flagged as silent",
    "out-of-range": "Far outside its record",
    unknown: "No reading"
  };
  var ACTIVE = "gw-is-active";
  var DIMMED = "gw-is-dimmed";

  // Map dots by the gauge page they link to; table rows use the same link.
  var dotsByHref = {};
  var rowsByHref = {};
  var tooltip = null;

  function hrefOf(element) {
    var link = element.closest ? element.closest("a") : null;
    return link ? link.getAttribute("href") : null;
  }

  function describe(dot) {
    var words = HEALTH_WORDS[dot.getAttribute("data-health")] || "";
    var label = dot.getAttribute("data-label") || "";
    return words ? label + ": " + words.toLowerCase() : label;
  }

  // Tooltip

  function showTooltip(dot) {
    var figure = dot.closest("figure");
    if (!figure) {
      return;
    }
    if (!tooltip) {
      tooltip = document.createElement("div");
      tooltip.className = "gw-tooltip";
      tooltip.setAttribute("aria-hidden", "true"); // the link's name says it already
    }
    if (tooltip.parentNode !== figure) {
      figure.style.position = "relative"; // the tooltip is placed within the figure
      figure.appendChild(tooltip);
    }
    tooltip.textContent = describe(dot);
    tooltip.hidden = false;
    var box = figure.getBoundingClientRect();
    var spot = dot.getBoundingClientRect();
    var x = spot.left + spot.width / 2 - box.left;
    var y = spot.top - box.top;
    // Centre it above the dot, but keep it inside the figure's edges.
    var maxLeft = Math.max(0, box.width - tooltip.offsetWidth);
    tooltip.style.left = Math.min(Math.max(0, x - tooltip.offsetWidth / 2), maxLeft) + "px";
    tooltip.style.top = Math.max(0, y - tooltip.offsetHeight - 6) + "px";
  }

  function hideTooltip() {
    if (tooltip) {
      tooltip.hidden = true;
    }
  }

  // Highlighting

  function setActive(href, on) {
    var dot = dotsByHref[href];
    var row = rowsByHref[href];
    if (dot) {
      dot.classList.toggle(ACTIVE, on);
    }
    if (row) {
      row.classList.toggle(ACTIVE, on);
    }
  }

  function clearActive() {
    var found = document.querySelectorAll("." + ACTIVE);
    for (var i = 0; i < found.length; i++) {
      found[i].classList.remove(ACTIVE);
    }
  }

  // The map

  function enhanceMap(svg) {
    var dots = svg.querySelectorAll("circle.gw-map-dot");
    var linked = 0;
    for (var i = 0; i < dots.length; i++) {
      var dot = dots[i];
      var link = dot.parentNode;
      if (link && link.tagName.toLowerCase() === "a") {
        dotsByHref[link.getAttribute("href")] = dot;
        // Name each link for screen readers: the gauge and its flag.
        link.setAttribute("aria-label", describe(dot) + ". Open its gauge page.");
        linked++;
      }
    }
    // A role="img" hides its children from screen readers. Once the dot links have
    // names, expose them by making the map a named group instead.
    if (linked) {
      svg.setAttribute("role", "group");
    }

    function onEnter(event) {
      var dot = event.target.closest ? event.target.closest("circle.gw-map-dot") : null;
      if (!dot) {
        dot = event.target.querySelector ? event.target.querySelector("circle.gw-map-dot") : null;
      }
      clearActive();
      if (!dot || !svg.contains(dot)) {
        hideTooltip(); // over empty map or an unflagged dot
        return;
      }
      showTooltip(dot);
      var href = hrefOf(dot);
      if (href) {
        setActive(href, true);
      }
    }

    function onLeave() {
      hideTooltip();
      clearActive();
    }

    svg.addEventListener("mouseover", onEnter);
    svg.addEventListener("focusin", onEnter);
    svg.addEventListener("mouseleave", onLeave);
    svg.addEventListener("focusout", onLeave);
  }

  // The tables

  function enhanceRow(row) {
    var href = hrefOf(row.querySelector("a[href]") || row);
    if (!href) {
      return;
    }
    rowsByHref[href] = row;
    function on() {
      clearActive();
      setActive(href, true);
    }
    function off() {
      setActive(href, false);
    }
    row.addEventListener("mouseenter", on);
    row.addEventListener("mouseleave", off);
    row.addEventListener("focusin", on);
    row.addEventListener("focusout", off);
  }

  var filterCount = 0;

  function rowText(row) {
    // The station (row header) and the river (first data cell).
    var station = row.querySelector("th");
    var river = row.querySelector("td");
    return ((station ? station.textContent : "") + " " + (river ? river.textContent : ""))
      .replace(/\s+/g, " ")
      .toLowerCase();
  }

  function addFilter(wrap, rows) {
    filterCount++;
    var id = "gw-filter-" + filterCount;
    var box = document.createElement("p");
    box.className = "gw-filter";
    var label = document.createElement("label");
    label.setAttribute("for", id);
    label.textContent = "Filter by station or river";
    var input = document.createElement("input");
    input.type = "search";
    input.id = id;
    input.autocomplete = "off";
    var status = document.createElement("span");
    status.className = "gw-filter-status";
    status.setAttribute("role", "status");
    box.appendChild(label);
    box.appendChild(input);
    box.appendChild(status);
    wrap.parentNode.insertBefore(box, wrap);

    var texts = [];
    for (var i = 0; i < rows.length; i++) {
      texts.push(rowText(rows[i]));
    }

    var timer = null;
    function apply() {
      var query = input.value.replace(/\s+/g, " ").trim().toLowerCase();
      var shown = 0;
      for (var j = 0; j < rows.length; j++) {
        var match = !query || texts[j].indexOf(query) !== -1;
        rows[j].hidden = !match;
        var dot = dotsByHref[hrefOf(rows[j].querySelector("a[href]") || rows[j])];
        if (dot) {
          dot.classList.toggle(DIMMED, !match);
        }
        if (match) {
          shown++;
        }
      }
      var noun = rows.length === 1 ? "gauge" : "gauges";
      if (!query) {
        status.textContent = "";
      } else if (shown === 0) {
        status.textContent = "No gauges match.";
      } else {
        status.textContent = "Showing " + shown + " of " + rows.length + " " + noun + ".";
      }
    }

    // Wait for a pause in typing so screen readers announce one count, not each key.
    input.addEventListener("input", function () {
      window.clearTimeout(timer);
      timer = window.setTimeout(apply, 250);
    });
  }

  function enhanceTables() {
    var wraps = document.querySelectorAll(".gw-table-wrap");
    for (var i = 0; i < wraps.length; i++) {
      var rows = wraps[i].querySelectorAll("tbody tr[data-health]");
      if (!rows.length) {
        continue;
      }
      for (var j = 0; j < rows.length; j++) {
        enhanceRow(rows[j]);
      }
      // A filter only helps once a table is long enough to scan.
      if (rows.length >= 5) {
        addFilter(wraps[i], rows);
      }
    }
  }

  function start() {
    var maps = document.querySelectorAll("svg.gw-map");
    for (var i = 0; i < maps.length; i++) {
      enhanceMap(maps[i]);
    }
    enhanceTables();
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        hideTooltip();
        clearActive();
      }
    });
  }

  start();
})();
