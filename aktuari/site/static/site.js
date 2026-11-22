// Aktuari: remember the language choice; read the survival curve at any month. No dependencies.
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

  function init() {
    document.querySelectorAll("figure.plate").forEach(wire);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
