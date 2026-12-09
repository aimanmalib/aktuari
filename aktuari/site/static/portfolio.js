// Aktuari /semak/ (ADR 0048): check a list of symbols or CoinMarketCap ids. Each entry is matched in the search index
// (the same files the search reads) and shown with its CoinMarketCap status, its latest monthly rank and the share
// of assets of its rank and age that left the ranking within a year, as its "Coins like this one" card prints it.
// Everything runs in the browser from static files; no API call. No dependencies.
(function () {
  "use strict";
  var box = document.getElementById("portfolio");
  var source = box && box.querySelector(".portfolio-data");
  if (!source) return;
  var data = JSON.parse(source.textContent);
  var form = box.querySelector("form");
  var input = box.querySelector("textarea");
  var status = box.querySelector(".pf-said");
  var wrap = box.querySelector(".pf-scroll");
  var body = box.querySelector("tbody");
  var rateHead = box.querySelector("thead .pf-rate");
  var files = {};

  function load(url) {
    if (!files[url]) {
      files[url] = fetch(url).then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      });
      files[url].catch(function () {
        delete files[url];
      });
    }
    return files[url];
  }
  function shardKey(text) {
    var first = text.charAt(0).toLowerCase();
    return /^[a-z0-9]$/.test(first) ? first : "other";
  }
  function fill(text, values) {
    return text.replace(/\{(\w+)\}/g, function (m, k) {
      return k in values ? values[k] : m;
    });
  }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  // Entries: split on spaces, commas, semicolons and new lines; case-insensitive duplicates dropped.
  function entries(text) {
    var seen = {};
    return text.split(/[\s,;]+/).filter(function (token) {
      var key = token.toLowerCase();
      if (!token || seen[key]) return false;
      seen[key] = true;
      return true;
    });
  }

  // Which asset an entry names (portfolio-pick:begin). Row: [id, symbol, name, status, added, chain, rank now,
  // ranked month, rate]. An exact symbol, else an exact name; of several, the one the search lists first: active
  // first, then by the latest monthly rank (unranked last), then by id. `others` = how many more share the match.
  function pick(rows, token) {
    var q = token.toLowerCase();
    var same = rows.filter(function (r) {
      return r[1].toLowerCase() === q;
    });
    if (!same.length) {
      same = rows.filter(function (r) {
        return r[2].toLowerCase() === q;
      });
    }
    function ranked(r) {
      return r[6] > 0 ? r[6] : Infinity;
    }
    same.sort(function (a, b) {
      var byRank = ranked(a) === ranked(b) ? 0 : ranked(a) < ranked(b) ? -1 : 1;
      return (a[3] === "active" ? 0 : 1) - (b[3] === "active" ? 0 : 1) || byRank || a[0] - b[0];
    });
    return { row: same[0] || null, others: Math.max(same.length - 1, 0) };
  }
  // portfolio-pick:end

  // An all-digit entry is a CoinMarketCap id when the catalogue has it; its search row is found under its symbol.
  function byId(token) {
    var id = parseInt(token, 10);
    return load(data.ids.replace("{bucket}", Math.floor(id / data.bucket)))
      .then(function (doc) {
        var hit = doc.rows.filter(function (r) {
          return r[0] === id;
        })[0];
        if (!hit) return null;
        return load(data.index.replace("{key}", shardKey(hit[1] || hit[2]))).then(function (shard) {
          var row = shard.rows.filter(function (r) {
            return r[0] === id;
          })[0];
          return row ? { token: token, row: row, others: 0, byId: true } : null;
        });
      })
      .catch(function () {
        return null;
      });
  }
  function bySymbol(token) {
    return load(data.index.replace("{key}", shardKey(token))).then(function (shard) {
      var found = pick(shard.rows, token);
      return { token: token, row: found.row, others: found.others };
    });
  }
  function match(token) {
    if (!/^\d+$/.test(token)) return bySymbol(token);
    return byId(token).then(function (hit) {
      return hit || bySymbol(token);
    });
  }

  function assetCell(hit) {
    var td = el("td", "pf-asset");
    var row = hit.row;
    var link = el("a", "head");
    var paged = data.paged.indexOf(row[3]) !== -1;
    link.href = (paged ? data.asset : data.client).replace("{id}", row[0]);
    link.appendChild(el("span", "sym", row[1]));
    link.appendChild(document.createTextNode(" "));
    link.appendChild(el("span", "name", row[2]));
    td.appendChild(link);
    if (hit.others) {
      var more = el("a", "pf-more", fill(data.text.shared, { n: hit.others + 1 }));
      more.href = data.search.replace("{q}", encodeURIComponent(hit.token));
      td.appendChild(more);
    } else if (hit.byId) {
      td.appendChild(el("span", "pf-more", fill(data.text.id_note, { id: row[0] })));
    }
    return td;
  }
  function statusCell(row) {
    var td = el("td", "pf-status-cell");
    var state = el("span", "status status-" + (data.status[row[3]] ? row[3] : "unknown"));
    var dot = el("span", "dot");
    dot.setAttribute("aria-hidden", "true");
    state.appendChild(dot);
    state.appendChild(document.createTextNode(data.status[row[3]] || row[3]));
    td.appendChild(state);
    return td;
  }
  // Bar width on an absolute scale, ADR 0050 (portfolio-bar:begin): the track is 0-100 %, so a 9.6 % rate fills 9.6 % of it
  // whatever else is in the list; a sliver stays visible for rates under the minimum.
  function barWidth(rate) {
    var value = parseFloat(rate);
    if (!(value > 0)) return "0%";
    return Math.min(Math.max(value, 1.5), 100).toFixed(1) + "%";
  }
  // portfolio-bar:end
  function rateCell(row) {
    var td = el("td", "pf-rate");
    if (rateHead) td.setAttribute("data-label", rateHead.textContent);
    if (!row[8]) {
      td.appendChild(el("span", "pf-why", row[6] > 0 ? data.text.no_rate_other : data.text.no_rate_gone));
      return td;
    }
    var line = el("span", "pf-bar");
    var track = el("span", "like-track");
    track.setAttribute("aria-hidden", "true");
    var bar = el("i");
    bar.style.width = barWidth(row[8]);
    track.appendChild(bar);
    line.appendChild(track);
    line.appendChild(el("span", "like-value", row[8] + "%"));
    td.appendChild(line);
    return td;
  }

  function show(hits, cut) {
    body.textContent = "";
    var found = hits.filter(function (h) {
      return h.row;
    });
    var rates = found
      .map(function (h) {
        return h.row[8];
      })
      .filter(Boolean);
    var values = rates.map(parseFloat);
    hits.forEach(function (hit) {
      var tr = el("tr");
      if (!hit.row) {
        tr.className = "pf-missing";
        var td = el("td", "pf-asset");
        td.appendChild(el("span", "sym", hit.token));
        tr.appendChild(td);
        var why = el("td", "pf-why", data.text.missing);
        why.colSpan = 3;
        tr.appendChild(why);
      } else {
        var row = hit.row;
        tr.appendChild(assetCell(hit));
        tr.appendChild(statusCell(row));
        var rank = row[6] > 0 ? fill(data.text.rank, { rank: row[6].toLocaleString("en"), month: row[7] }) : "";
        tr.appendChild(el("td", "pf-rank", rank || data.text.unranked));
        tr.appendChild(rateCell(row));
      }
      body.appendChild(tr);
    });
    var words = [fill(data.text.summary, { n: hits.length, found: found.length, rated: rates.length })];
    if (rates.length > 1) {
      var lo = rates[values.indexOf(Math.min.apply(null, values))];
      var hi = rates[values.indexOf(Math.max.apply(null, values))];
      words.push(fill(data.text.range, { low: lo + "%", high: hi + "%" }));
    }
    if (cut) words.push(fill(data.text.cut, { max: data.max }));
    status.textContent = words.join(" ");
    wrap.hidden = false;
  }

  function run(text, keepUrl) {
    var all = entries(text);
    if (!all.length) {
      status.textContent = data.text.empty;
      wrap.hidden = true;
      return;
    }
    var list = all.slice(0, data.max);
    status.textContent = data.text.loading;
    if (!keepUrl && window.history.replaceState) {
      window.history.replaceState(null, "", "?q=" + list.map(encodeURIComponent).join("+"));
    }
    Promise.all(list.map(match)).then(
      function (hits) {
        show(hits, all.length > list.length);
      },
      function () {
        status.textContent = data.text.failed;
      }
    );
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    run(input.value, false);
  });
  var asked = new URLSearchParams(window.location.search).get("q");
  if (asked) {
    input.value = entries(asked).join(" ");
    run(asked, true);
  }
})();
