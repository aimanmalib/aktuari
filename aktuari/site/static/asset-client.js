// Aktuari: the one client-rendered asset page, /aset/?id=<id> (ADR 0030). It reads the asset's row from the id index
// and fills the page from <template> parts the build rendered in this language; an asset with a static page is sent
// there. No dependencies.
(function () {
  "use strict";
  var source = document.querySelector(".client-data");
  if (!source) return;
  var data;
  try {
    data = JSON.parse(source.textContent);
  } catch (e) {
    return;
  }
  // Index row: id, symbol, name, status, birth, last, quarter, tag, chain (catalogue.ID_FIELDS).
  var GROUPS = 6;

  function slot(name) {
    return document.querySelector('[data-isi="' + name + '"]');
  }

  function part(attr, value) {
    var found = null;
    document.querySelectorAll("template[" + attr + "]").forEach(function (t) {
      if (!found && t.getAttribute(attr) === value) found = t;
    });
    return found ? found.content.cloneNode(true) : null;
  }

  function fill(template, values) {
    return template.replace(/\{(\w+)\}/g, function (m, name) {
      return name in values ? String(values[name]) : m;
    });
  }

  var lede = slot("lede");
  // An id that is not in the snapshot: say so with the snapshot date and open the search box under it.
  function missing(id) {
    lede.textContent = fill(data.text.missing, { id: id, date: data.date });
    slot("miss").hidden = false;
  }
  var raw = (new URLSearchParams(location.search).get("id") || "").trim();
  if (!/^[0-9]{1,9}$/.test(raw)) {
    missing(raw || "?");
    return;
  }
  var id = Number(raw);

  // The language switch keeps the asset.
  document.querySelectorAll("a[data-lang]").forEach(function (a) {
    a.href = a.getAttribute("href").split("?")[0] + "?id=" + id;
  });

  function show(row) {
    if (data.paged.indexOf(row[3]) !== -1) {
      location.replace(data.asset.replace("{id}", row[0]));
      return;
    }
    var status = part("data-status", row[3]) ? row[3] : "unknown";
    slot("symbol").textContent = row[1];
    slot("name").textContent = row[2];
    slot("cmc").textContent = fill(data.text.cmc_id, { id: row[0] });
    document.title = (row[2] ? row[1] + " · " + row[2] : row[1]) + " · " + data.site;
    lede.textContent = "";
    lede.removeAttribute("role");
    lede.appendChild(part("data-lede", status));
    slot("year").appendChild(part("data-year", row[4] ? row[4].slice(0, 4) : "") || part("data-year", ""));
    slot("status").appendChild(part("data-status", status));
    slot("birth").textContent = row[4] || data.text.no_birth;
    if (row[5]) slot("last").textContent = row[5];
    else slot("last").parentNode.remove(); // a row's display rule would override `hidden`
    var body = document.querySelector('[data-isi="body"] table.odds tbody');
    data.dimensions.forEach(function (dimension, i) {
      var key = row[GROUPS + i];
      var cells = key && part("data-odds", dimension + ":" + key);
      if (cells) body.appendChild(cells);
    });
    if (!body.children.length) {
      var table = body.closest(".scroll");
      table.parentNode.querySelector("p.caption").textContent = data.text.no_groups;
      table.hidden = true;
    }
    var proof = document.querySelector("section.proof[data-proof]");
    if (proof) proof.setAttribute("data-proof", "/api/bukti/" + row[0]);
    slot("body").hidden = false;
    lifeLine(row[0]);
  }

  // Life index row (ADR 0031): id, first ranked, last ranked, months, state (now | recent | gone), 1 if in the
  // first snapshot. The sentence is the same one static pages print (aktuari.site.pages_lifetable.asset_line).
  function lifeLine(id) {
    var life = data.life;
    var target = slot("life");
    if (!life || !target) return;
    fetch(life.index.replace("{bucket}", Math.floor(id / data.bucket)))
      .then(function (r) {
        if (r.status === 404) return { rows: [] };
        if (!r.ok) throw new Error(String(r.status));
        return r.json();
      })
      .then(function (doc) {
        var s = (doc.rows || []).filter(function (r) {
          return r[0] === id;
        })[0];
        likeCard(s);
        if (!s) {
          target.textContent = fill(life.text.asset_never, { first: life.start });
          return;
        }
        var year = s[1].slice(0, 4);
        var first = s[5] ? fill(life.text.or_earlier, { month: s[1] }) : s[1];
        // s[3] counts rankings with both ends included; an asset ranked now prints the months since its first
        // ranking, one fewer, and its cohort is read at that age (pages_lifetable.Life.spell "shown").
        var shown = s[4] === "now" ? s[3] - 1 : s[3];
        var text = fill(life.text["asset_" + s[4]], { first: first, last: s[2], months: shown, missing: life.missing });
        var curve = !s[5] && life.years[year];
        if (curve && shown < curve.length) {
          text +=
            " " +
            fill(life.text.asset_cohort, {
              per: life.per.toLocaleString("en-US"),
              year: year,
              n: curve[shown],
              months: shown,
            });
        }
        target.textContent = text;
        if (s[6]) drawRank(s);
      })
      .catch(function () {
        target.closest("section").hidden = true;
        var card = document.getElementById("coins-like-this");
        if (card) card.hidden = true;
      });
  }

  // Rank chart (ADR 0034): life row s[6] holds the monthly ranks from the first ranked month, 0 where missing. The
  // arithmetic is the same as aktuari.site.rankchart (Frame.x, Frame.y, line_path, marks); the frame comes built.
  function drawRank(s) {
    var rank = data.rank;
    var section = document.querySelector("section.rank-history");
    var series = s[6];
    var first = rank ? rank.dates.indexOf(s[1]) : -1;
    if (!section || first < 0 || !series.length) return;
    var NS = "http://www.w3.org/2000/svg";
    var peak = Math.min.apply(null, series.filter(Boolean));
    var at = first + series.indexOf(peak);
    var lastAt = first + series.length - 1;
    function tag(name, attrs) {
      var el = document.createElementNS(NS, name);
      Object.keys(attrs).forEach(function (k) {
        el.setAttribute(k, attrs[k]);
      });
      return el;
    }
    var svg = section.querySelector("svg.rank");
    function n(name) {
      return Number(svg.getAttribute("data-" + name));
    }
    var x0 = n("x0"), x1 = n("x1"), top = n("top"), bottom = n("bottom"), months = n("months"), max = n("max");
    function x(i) {
      return Math.round(x0 + ((x1 - x0) * i) / Math.max(1, months - 1));
    }
    function y(v) {
      return Math.round(top + ((bottom - top) * Math.log10(Math.min(Math.max(v, 1), max))) / Math.log10(max));
    }
    var d = "", run = [];
    series.concat([0]).forEach(function (v, k) {
      if (v) {
        run.push([x(first + k), y(v)]);
        return;
      }
      if (run.length === 1) d += "M" + (run[0][0] - 2) + " " + run[0][1] + "h4";
      else if (run.length) {
        d += "M" + run[0][0] + " " + run[0][1];
        for (var j = 1; j < run.length; j++) {
          var dx = run[j][0] - run[j - 1][0], dy = run[j][1] - run[j - 1][1];
          d += dy ? "l" + dx + " " + dy : "h" + dx;
        }
      }
      run = [];
    });
    var group = svg.querySelector(".rank-data");
    var px = x(at), py = y(peak), edge = n("edge");
    group.appendChild(tag("path", { class: "rank-line", d: d }));
    group.appendChild(tag("circle", { class: "rank-end", cx: x(lastAt), cy: y(series[series.length - 1]), r: 3.5 }));
    group.appendChild(tag("circle", { class: "life-dot", cx: px, cy: py, r: 4.5 }));
    // Same placement as rankchart.label_at: above the dot; a dot on the top line gets its number in the top margin
    // to the right; anchored at the start or the end near the plot's ends.
    var attrs = { class: "life-label", x: px, y: py - 8, "text-anchor": "middle" };
    if (py - 10 < top) {
      attrs = { class: "life-label", x: px + 8, y: top, dy: "-.35em", "text-anchor": "start" };
      if (px < x0 + edge) attrs.dx = "2em";
    } else if (px < x0 + edge) {
      attrs.x = px - 4;
      attrs["text-anchor"] = "start";
    } else if (px > x1 - edge) {
      attrs.x = px + 4;
      attrs["text-anchor"] = "end";
    }
    var label = tag("text", attrs);
    label.textContent = "#" + peak.toLocaleString("en-US");
    group.appendChild(label);
    function hash(v) {
      return "#" + v.toLocaleString("en-US");
    }
    var text = fill(rank.text.peak, { rank: hash(peak), month: rank.dates[at] });
    var now = lastAt === rank.dates.length - 1;
    text += " " + fill(rank.text[now ? "now" : "last"], { rank: hash(series[series.length - 1]), month: rank.dates[lastAt] });
    slot("rank-facts").textContent = text;
    if (s[4] === "now" && !s[5]) {
      var c = rank.chances[String(s[3])];
      slot("rank-exit").textContent = c
        ? fill(rank.text.exit, { months: s[3] - 1, window: rank.window, q: c[0] + "%", lo: c[1], hi: c[2] + "%" })
        : fill(rank.text.exit_few, { months: s[3] - 1, window: rank.window });
    }
    section.hidden = false;
  }

  // Where coins of the same cell were 12 months later (ADR 0051): shares and widths come from aktuari.site.outcomes.
  function outcomesPart(rb, ab) {
    var o = data.outcomes, box = slot("like-outcomes");
    var key = rb + "," + ab, shares = o && o.cells[key];
    if (!box || !shares) return;
    var kinds = ["gone", "lower", "same", "higher"], classes = ["out-gone", "out-lower", "out-same", "out-higher"];
    box.querySelector(".out-q").textContent = fill(o.text.card, { window: o.window });
    var track = box.querySelector(".out-bar"), list = box.querySelector(".out-key");
    kinds.forEach(function (kind, i) {
      if (o.widths[key][i] > 0) {
        var part = document.createElement("i");
        part.className = classes[i];
        part.style.width = o.widths[key][i] + "%";
        track.appendChild(part);
      }
      if ((i === 3 && rb === 0) || (i === 1 && rb === o.bands - 1)) return;
      var li = document.createElement("li");
      li.innerHTML = '<span class="out-sw" aria-hidden="true"></span><b></b>';
      li.firstChild.className = "out-sw " + classes[i];
      li.insertBefore(document.createTextNode(o.text[kind] + " "), li.lastChild);
      li.lastChild.textContent = shares[i] + "%";
      list.appendChild(li);
    });
    box.hidden = false;
  }

  // "Coins like this one" (ADR 0041): the same card as aktuari.site.likethis. The rate is the cell of the asset's
  // rank today and its months since the first ranking (ADR 0039); without one, the reason and the year-added line.
  function likeCard(s) {
    var like = data.like, b = data.bands, rank = data.rank;
    var card = document.getElementById("coins-like-this");
    if (!like || !card || !b) return;
    card.hidden = false;
    function why(text) {
      slot("like-why").textContent = text;
      var year = document.querySelector('[data-isi="year"] .year-line');
      if (year) {
        slot("like-year").textContent = year.textContent;
        slot("like-year").hidden = false;
      }
    }
    if (!s) return why(fill(like.text.none_never, { first: like.start }));
    var series = s[6] || [];
    var ranked = series.filter(Boolean);
    var now = series[series.length - 1];
    if (s[4] !== "now" || !now) {
      var last = ranked.length ? "#" + ranked[ranked.length - 1].toLocaleString("en-US") : "";
      return why(fill(like.text.none_gone, { month: like.latest, rank: last, last: s[2] }));
    }
    var age = s[3] - 1;
    function at(value, bounds) {
      var found = 0;
      bounds.forEach(function (low, i) {
        if (value >= low) found = i;
      });
      return found;
    }
    function words(bounds, i, range, open) {
      var lo = bounds[i].toLocaleString("en-US");
      return i + 1 < bounds.length
        ? fill(range, { lo: lo, hi: (bounds[i + 1] - 1).toLocaleString("en-US") })
        : fill(open, { lo: lo });
    }
    var rb = at(now, b.ranks), ab = at(age, b.ages);
    var ranks = words(b.ranks, rb, b.text.rank_range, b.text.rank_open);
    var ages = words(b.ages, ab, b.text.age_range, b.text.age_open);
    var c = b.cells[rb + "," + ab];
    if (!c) return why(fill(like.text.none_few, { min: like.min, ranks: ranks, ages: ages }));
    // Ranked in the first monthly ranking: ranked for at least the months since then (ADR 0049); same cell lookup.
    if (s[5]) {
      slot("like-first").textContent = fill(like.text.first_ranking, { first: like.start, months: age.toLocaleString("en-US") });
      slot("like-first").hidden = false;
    }
    var other = rb === 0 ? b.ranks.length - 1 : 0;
    var bars = [[fill(like.text.bar_this, { ranks: ranks, ages: ages }), c[0], "this"]];
    var o = b.cells[other + "," + ab];
    if (o) bars.push([fill(like.text.bar_band, { ranks: words(b.ranks, other, b.text.rank_range, b.text.rank_open) }), o[0]]);
    var chance = rank && rank.chances[String(s[3])];
    if (chance) bars.push([fill(like.text.bar_age, { months: age }), chance[0]]);
    var top = Math.max.apply(null, bars.map(function (x) { return parseFloat(x[1]); }));
    var list = slot("like-bars");
    bars.forEach(function (x) {
      var li = document.createElement("li");
      if (x[2]) li.className = x[2];
      li.innerHTML = '<span class="like-label"></span><span class="like-track" aria-hidden="true"><i></i></span>' +
        '<span class="like-value"></span>';
      li.querySelector(".like-label").textContent = x[0];
      li.querySelector("i").style.width = Math.max((parseFloat(x[1]) / top) * 100, 0.6).toFixed(1) + "%";
      li.querySelector(".like-value").textContent = x[1] + "%";
      list.appendChild(li);
    });
    outcomesPart(rb, ab);
    var q = slot("like-q");
    q.querySelector(".like-num").textContent = c[0] + "%";
    q.querySelector(".like-what").textContent = fill(like.text.what, { window: b.window });
    q.hidden = false;
    slot("like-bars-note").hidden = false;
    var target = slot("rank-band");
    target.textContent = fill(b.text.asset, {
      ranks: ranks,
      ages: ages,
      n: c[3],
      window: b.window,
      q: c[0] + "%",
      lo: c[1],
      hi: c[2] + "%",
      link: "",
    }).trim() + " ";
    var a = document.createElement("a");
    a.href = b.href;
    a.textContent = b.text.asset_link;
    target.appendChild(a);
  }

  fetch(data.index.replace("{bucket}", Math.floor(id / data.bucket)))
    .then(function (r) {
      if (r.status === 404) return { rows: [] };
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    })
    .then(function (doc) {
      var row = (doc.rows || []).filter(function (r) {
        return r[0] === id;
      })[0];
      if (row) show(row);
      else missing(id);
    })
    .catch(function () {
      lede.textContent = data.text.failed;
    });
})();
