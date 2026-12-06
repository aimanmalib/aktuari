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
  var raw = (new URLSearchParams(location.search).get("id") || "").trim();
  if (!/^[0-9]{1,9}$/.test(raw)) {
    lede.textContent = fill(data.text.missing, { id: raw || "?" });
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
        if (!s) {
          target.textContent = fill(life.text.asset_never, { first: life.start });
          return;
        }
        var year = s[1].slice(0, 4);
        var first = s[5] ? fill(life.text.or_earlier, { month: s[1] }) : s[1];
        var text = fill(life.text["asset_" + s[4]], { first: first, last: s[2], months: s[3], missing: life.missing });
        var curve = !s[5] && life.years[year];
        if (curve && s[3] < curve.length) {
          text +=
            " " +
            fill(life.text.asset_cohort, {
              per: life.per.toLocaleString("en-US"),
              year: year,
              n: curve[s[3]],
              months: s[3],
            });
        }
        target.textContent = text;
      })
      .catch(function () {
        target.closest("section").hidden = true;
      });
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
      else lede.textContent = fill(data.text.missing, { id: id });
    })
    .catch(function () {
      lede.textContent = data.text.failed;
    });
})();
