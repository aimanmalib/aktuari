// Aktuari: remember the language choice; search assets by symbol or name;
// ask the server for the live CoinMarketCap call; re-read the latest snapshot on the home page. No dependencies.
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

  // Theme: follow the system until the reader picks one; the choice is set on <html> before first paint by the layout.
  var root = document.documentElement;
  var themeButton = document.querySelector(".theme");
  function isDark() {
    if (root.dataset.tema) return root.dataset.tema === "gelap";
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  }
  function labelTheme() {
    if (!themeButton) return;
    themeButton.setAttribute("aria-label", isDark() ? themeButton.dataset.toLight : themeButton.dataset.toDark);
  }
  if (themeButton) {
    themeButton.addEventListener("click", function () {
      root.dataset.tema = isDark() ? "terang" : "gelap";
      try {
        localStorage.setItem(themeButton.dataset.key, root.dataset.tema);
      } catch (e) {
        /* storage blocked: the theme holds for this visit */
      }
      labelTheme();
    });
    labelTheme();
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

    // Result order (search-order:begin). Row: [id, symbol, name, status, added, chain, rank now, ranked month].
    // An exact symbol or name first; then active assets; then by the latest monthly rank (unranked last); then
    // symbols that start with the query, then names that do; then by id. "pepe" finds the ranked Pepe first,
    // not the oldest of the many tokens that share its symbol.
    function order(a, b, q) {
      function exact(row) {
        return row[1].toLowerCase() === q || row[2].toLowerCase() === q ? 0 : 1;
      }
      function prefix(row) {
        return row[1].toLowerCase().indexOf(q) === 0 ? 0 : 1;
      }
      function ranked(row) {
        return row[6] > 0 ? row[6] : Infinity;
      }
      var byRank = ranked(a) === ranked(b) ? 0 : ranked(a) < ranked(b) ? -1 : 1;
      return (
        exact(a) - exact(b) ||
        (a[3] === "active" ? 0 : 1) - (b[3] === "active" ? 0 : 1) ||
        byRank ||
        prefix(a) - prefix(b) ||
        a[0] - b[0]
      );
    }
    // search-order:end

    function item(row) {
      var li = document.createElement("li");
      // Assets without a static page open the one client-rendered asset page (ADR 0030).
      var paged = data.paged.indexOf(row[3]) !== -1;
      var link = document.createElement("a");
      link.className = "head";
      link.href = (paged ? data.asset : data.client).replace("{id}", row[0]);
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
      var where = row[6] > 0 ? data.text.rank.replace("{rank}", row[6]).replace("{month}", row[7]) : data.text.id;
      var facts = [born, data.chains[row[5]] || row[5], where.replace("{id}", row[0])];
      // The share of assets at its rank and age that left within a year, as its card prints it (ADR 0041).
      if (row[8]) facts.push(data.text.rate.replace("{q}", row[8] + "%").replace("{window}", data.window));
      meta.textContent = facts.join(" · ");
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
        return order(a, b, q);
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

  // Fill {name} in a locale template.
  function fill(template, values) {
    return template.replace(/\{(\w+)\}/g, function (m, name) {
      return name in values ? String(values[name]) : m;
    });
  }

  // One sentence on what the reply is: a live call, or a cached answer and why no call was made.
  function proofSentence(words, doc, httpStatus) {
    var reason = (words.reasons && words.reasons[doc.reason]) || "";
    if (doc.source === "live" && doc.receipt) {
      return fill(words.live, { status: doc.receipt.http_status, credits: doc.receipt.credit_count });
    }
    if (doc.source === "cached") {
      var minutes = Math.round((doc.age_seconds || 0) / 60);
      var age = minutes < 120 ? fill(words.minutes, { n: minutes }) : fill(words.hours, { n: Math.round(minutes / 60) });
      return fill(words.cached, { age: age, reason: reason });
    }
    return words.failed + " (HTTP " + httpStatus + ")" + (reason ? " " + reason.charAt(0).toUpperCase() + reason.slice(1) : "");
  }

  function wireProof(section) {
    var button = section.querySelector(".proof-run");
    var status = section.querySelector(".proof-status");
    var out = section.querySelector(".proof-out");
    var words;
    try {
      words = JSON.parse(section.querySelector(".proof-words").textContent);
    } catch (e) {
      return;
    }
    if (!button || !status || !out || !words) return;
    button.addEventListener("click", function () {
      button.disabled = true;
      status.textContent = words.loading;
      fetch(section.getAttribute("data-proof"), { headers: { Accept: "application/json" } })
        .then(function (r) {
          return r.json().then(
            function (doc) {
              return { code: r.status, doc: doc };
            },
            function () {
              throw new Error(String(r.status));
            }
          );
        })
        .then(function (reply) {
          status.textContent = proofSentence(words, reply.doc, reply.code);
          out.textContent = JSON.stringify(reply.doc, null, 2);
          out.hidden = false;
        })
        .catch(function (e) {
          var code = /^[0-9]+$/.test(e.message) ? " (HTTP " + e.message + ")" : "";
          status.textContent = words.failed + code;
        })
        .then(function () {
          button.disabled = false;
        });
    });
  }

  // A link to one receipt (#r-<sha>) or one endpoint opens the folded list that holds it.
  function openTarget() {
    var id = decodeURIComponent(location.hash.slice(1));
    var target = id && document.getElementById(id);
    if (!target || !target.closest) return;
    var fold = target.closest("details");
    if (!fold || fold.open) return;
    fold.open = true;
    target.scrollIntoView();
  }

  // Latest snapshot (home): re-read the newest build's summary in case this page is an older cached copy.
  // data-status: muat (loading) | ada (read) | kosong (no summary) | ralat (failed); ?keadaan= forces one for checks.
  function wireLive(slot) {
    var forced = new URLSearchParams(location.search).get("keadaan");
    slot.dataset.status = "muat";
    if (forced === "muat") return;
    fetch(slot.dataset.hidup, { cache: "no-store" })
      .then(function (r) {
        if (!r.ok || forced === "ralat") throw new Error(String(r.status));
        return r.json();
      })
      .then(function (data) {
        if (forced === "kosong" || !data || !data.counts) {
          slot.dataset.status = "kosong";
          return;
        }
        slot.querySelectorAll("[data-medan]").forEach(function (el) {
          var value = el.dataset.medan.split(".").reduce(function (o, k) {
            return o == null ? o : o[k];
          }, data);
          if (typeof value === "number") el.textContent = value.toLocaleString("en-US");
          else if (typeof value === "string") el.textContent = value;
        });
        slot.dataset.status = "ada";
      })
      .catch(function () {
        slot.dataset.status = "ralat";
      });
  }

  function init() {
    document.querySelectorAll("[data-hidup]").forEach(wireLive);
    document.querySelectorAll("section.search").forEach(wireSearch);
    document.querySelectorAll("section.proof[data-proof]").forEach(wireProof);
    openTarget();
    window.addEventListener("hashchange", openTarget);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
