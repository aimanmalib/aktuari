// Aktuari: remember the language choice; read the survival curve at any month; search assets by symbol or name;
// ask the server for the live CoinMarketCap call. No dependencies.
(function () {
  "use strict";
  var KEY = "aktuari.lang";

  document.addEventListener("click", function (event) {
    var link = event.target.closest && event.target.closest("a[data-lang]");
    if (!link) return;
    try {
      localStorage.setItem(KEY, link.getAttribute("data-lang"));
    } catch (e) {
      /* storage blocked: the link still works */
    }
  });

  function pct(v) {
    return (v * 100).toFixed(1) + "%";
  }

  // Last point with time <= t (the curve is a right-continuous step function).
  function stepAt(points, t) {
    var lo = 0, hi = points.length - 1;
    if (t < points[0][0]) return null;
    while (lo < hi) {
      var mid = (lo + hi + 1) >> 1;
      if (points[mid][0] <= t) lo = mid;
      else hi = mid - 1;
    }
    return points[lo];
  }

  function wire(figure) {
    var source = figure.querySelector(".curve-data");
    var readout = figure.querySelector(".readout");
    if (!source || !readout) return;
    var data;
    try {
      data = JSON.parse(source.textContent);
    } catch (e) {
      return;
    }
    var points = data.points;
    var last = points[points.length - 1][0];
    var hint = readout.getAttribute("data-hint");

    figure.querySelectorAll("svg.km").forEach(function (svg) {
      var x0 = +svg.dataset.x0, x1 = +svg.dataset.x1, y0 = +svg.dataset.y0, y1 = +svg.dataset.y1;
      var tmax = +svg.dataset.tmax;
      var cross = svg.querySelector(".km-cross");
      var dot = svg.querySelector(".km-cross-dot");
      var hit = svg.querySelector(".km-hit");

      function show(event) {
        var matrix = svg.getScreenCTM();
        if (!matrix) return;
        var pt = svg.createSVGPoint();
        pt.x = event.clientX;
        pt.y = event.clientY;
        var x = pt.matrixTransform(matrix.inverse()).x;
        var t = Math.max(0, Math.min(last, ((x - x0) / (x1 - x0)) * tmax));
        var p = stepAt(points, t);
        if (!p) return;
        var cx = x0 + ((x1 - x0) * t) / tmax;
        var cy = y0 - (y0 - y1) * p[1];
        cross.setAttribute("x1", cx);
        cross.setAttribute("x2", cx);
        dot.setAttribute("cx", cx);
        dot.setAttribute("cy", cy);
        cross.setAttribute("visibility", "visible");
        dot.setAttribute("visibility", "visible");
        readout.textContent = data.readout
          .replace("{m}", Math.floor(t))
          .replace("{s}", pct(p[1]))
          .replace("{lo}", (p[2] * 100).toFixed(1) + "–" + pct(p[3]));
      }

      function hide() {
        cross.setAttribute("visibility", "hidden");
        dot.setAttribute("visibility", "hidden");
        readout.textContent = hint;
      }

      hit.addEventListener("pointermove", show);
      hit.addEventListener("pointerdown", show);
      hit.addEventListener("click", show);
      hit.addEventListener("pointerleave", hide);
    });
  }

  // Search: one index file per first character, fetched the first time a query starts with it (PRD K10).
  function shardKey(q) {
    var first = q.charAt(0).toLowerCase();
    return /^[a-z0-9]$/.test(first) ? first : "other";
  }

  function wireSearch(box) {
    var source = box.querySelector(".search-data");
    var form = box.querySelector("form");
    var input = form && form.querySelector("input");
    var status = box.querySelector(".search-status");
    var list = box.querySelector(".results");
    if (!source || !input || !status || !list) return;
    var data;
    try {
      data = JSON.parse(source.textContent);
    } catch (e) {
      return;
    }
    var shards = {};
    var asked = 0;
    var timer = null;

    function load(key) {
      if (!shards[key]) {
        shards[key] = fetch(data.index.replace("{key}", key)).then(function (r) {
          if (!r.ok) throw new Error("HTTP " + r.status);
          return r.json();
        });
        shards[key].catch(function () {
          delete shards[key];
        });
      }
      return shards[key];
    }

    function rank(row, q) {
      var symbol = row[1].toLowerCase();
      if (symbol === q) return 0;
      return symbol.indexOf(q) === 0 ? 1 : 2;
    }

    function item(row) {
      var li = document.createElement("li");
      var link = document.createElement("a");
      link.href = data.asset.replace("{id}", row[0]);
      var sym = document.createElement("span");
      sym.className = "sym";
      sym.textContent = row[1];
      var name = document.createElement("span");
      name.className = "name";
      name.textContent = row[2];
      link.appendChild(sym);
      link.appendChild(document.createTextNode(" "));
      link.appendChild(name);
      var meta = document.createElement("span");
      meta.className = "meta";
      var born = row[4] ? data.text.born.replace("{date}", row[4]) : data.text.no_birth;
      meta.textContent = [born, data.chains[row[5]] || row[5], "#" + row[0]].join(" · ");
      var state = document.createElement("span");
      state.className = "status status-" + (data.status[row[3]] ? row[3] : "unknown");
      var dot = document.createElement("span");
      dot.className = "dot";
      dot.setAttribute("aria-hidden", "true");
      state.appendChild(dot);
      state.appendChild(document.createTextNode(data.status[row[3]] || row[3]));
      li.appendChild(link);
      li.appendChild(meta);
      li.appendChild(state);
      return li;
    }

    function show(q, rows, raw) {
      var found = rows.filter(function (row) {
        return row[1].toLowerCase().indexOf(q) === 0 || row[2].toLowerCase().indexOf(q) === 0;
      });
      found.sort(function (a, b) {
        return rank(a, q) - rank(b, q) || (a[4] || "9").localeCompare(b[4] || "9") || a[0] - b[0];
      });
      list.textContent = "";
      found.slice(0, data.max).forEach(function (row) {
        list.appendChild(item(row));
      });
      var text = found.length ? data.text.found.replace("{n}", found.length) : data.text.none;
      if (found.length > data.max) {
        text += " " + data.text.more.replace("{shown}", data.max).replace("{n}", found.length);
      }
      status.textContent = text.replace("{q}", raw);
    }

    function run() {
      var raw = input.value.trim();
      var q = raw.toLowerCase();
      var ticket = ++asked;
      try {
        history.replaceState(null, "", raw ? "?q=" + encodeURIComponent(raw) : location.pathname);
      } catch (e) {
        /* history blocked: the search still works */
      }
      if (!q) {
        list.textContent = "";
        status.textContent = "";
        return;
      }
      status.textContent = data.text.loading;
      load(shardKey(q)).then(
        function (doc) {
          if (ticket === asked) show(q, doc.rows, raw);
        },
        function () {
          if (ticket === asked) status.textContent = data.text.failed;
        }
      );
    }

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      run();
    });
    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(run, 120);
    });
    var start = new URLSearchParams(location.search).get("q");
    if (start) {
      input.value = start;
      run();
    }
  }

  function wireProof(section) {
    var button = section.querySelector(".proof-run");
    var status = section.querySelector(".proof-status");
    var out = section.querySelector(".proof-out");
    if (!button || !status || !out) return;
    button.addEventListener("click", function () {
      button.disabled = true;
      status.textContent = status.getAttribute("data-loading");
      fetch(section.getAttribute("data-proof"), { headers: { Accept: "application/json" } })
        .then(function (r) {
          if (!r.ok) throw new Error(String(r.status));
          return r.json();
        })
        .then(function (doc) {
          out.textContent = JSON.stringify(doc, null, 2);
          out.hidden = false;
          status.textContent = "";
        })
        .catch(function (e) {
          var code = /^[0-9]+$/.test(e.message) ? " (HTTP " + e.message + ")" : "";
          status.textContent = status.getAttribute("data-failed") + code;
        })
        .then(function () {
          button.disabled = false;
        });
    });
  }

  function init() {
    document.querySelectorAll("figure.plate").forEach(wire);
    document.querySelectorAll("section.search").forEach(wireSearch);
    document.querySelectorAll("section.proof[data-proof]").forEach(wireProof);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
