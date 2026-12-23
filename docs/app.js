"use strict";
(function () {
  const $ = (id) => document.getElementById(id);
  const NS = "http://www.w3.org/2000/svg";
  const num = new Intl.NumberFormat("en-US");
  const pct = (v) => Math.round(100 * v) + "%";
  let data, agency = "HPD";

  function el(tag, text, cls) {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (cls) e.className = cls;
    return e;
  }
  function svg(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.append(e);
    return e;
  }
  function frame(box) {
    const w = box.clientWidth || 600, h = box.clientHeight || 230;
    box.replaceChildren();
    box.setAttribute("viewBox", `0 0 ${w} ${h}`);
    return [w, h];
  }
  function span(days) {
    if (days === null || days === undefined) return "not reached";
    if (days < 1 / 24) return "under an hour";
    if (days < 1) { const h = Math.round(days * 24); return h === 1 ? "an hour" : h + " hours"; }
    return (days < 10 ? days.toFixed(1) : Math.round(days)) + " days";
  }
  function tick(d) { return d === 0 ? "0" : d < 1 ? Math.round(d * 24) + "h" : d + "d"; }

  function tiles() {
    const c = data.cleaning, o = data.overall;
    $("t-requests").textContent = num.format(c.usable);
    $("t-requests-note").textContent = `timed of ${num.format(c.usable + c.flags["closed before opened"])}; ${num.format(c.flags["closed before opened"])} were closed before they were opened`;
    $("t-open").textContent = pct(c.still_open / c.usable);
    $("t-open-note").textContent = `${num.format(c.still_open)} requests when the file was taken, ${data.file_taken.slice(0, 16)}`;
    $("t-median").textContent = span(o.median_days);
    $("t-median-note").textContent = `ignoring open requests, it looks like ${span(o.naive_median_days)}`;
    $("t-due").textContent = pct(data.due_dates.closed_by_due_date);
    $("t-due-note").textContent = `of ${num.format(data.due_dates.requests_with_a_passed_due_date)} requests whose due date had come`;
  }

  function chips() {
    $("agencies").replaceChildren(...data.agencies.slice(0, 11).map((a) => {
      const b = el("button", a.name);
      b.type = "button";
      b.setAttribute("aria-pressed", String(a.name === agency));
      b.addEventListener("click", () => { agency = a.name; show(); });
      return b;
    }));
  }

  function curve() {
    const a = data.agencies.find((x) => x.name === agency);
    $("c-title").textContent = `Chance a request to ${a.name} is still open`;
    const box = $("curve"), [w, h] = frame(box), m = { l: 44, r: 12, t: 10, b: 26 };
    const n = data.grid.length;
    const X = (i) => m.l + i * (w - m.l - m.r) / (n - 1), Y = (v) => h - m.b - v * (h - m.t - m.b);
    [0, 0.25, 0.5, 0.75, 1].forEach((v) => {
      svg("line", { class: "grid", x1: m.l, x2: w - m.r, y1: Y(v), y2: Y(v) }, box);
      svg("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, box).textContent = pct(v);
    });
    data.grid.forEach((d, i) => { if (w > 560 || i % 2 === 0) svg("text", { x: X(i), y: h - 6, "text-anchor": i === 0 ? "start" : i === n - 1 ? "end" : "middle" }, box).textContent = tick(d); });
    const line = (values, cls) => svg("polyline", { class: cls, points: values.map((v, i) => `${X(i)},${Y(v)}`).join(" ") }, box);
    const up = a.band[1].map((v, i) => `${X(i)},${Y(v)}`), down = a.band[0].map((v, i) => `${X(i)},${Y(v)}`).reverse();
    svg("polygon", { class: "ci", points: up.concat(down).join(" ") }, box);
    line(data.overall.curve, "l3");
    line(a.closed_only, "raw");
    line(a.curve, "l1");
    a.curve.forEach((v, i) => { const c = svg("circle", { class: "dot", cx: X(i), cy: Y(v), r: 3.5 }, box); svg("title", {}, c).textContent = `${pct(v)} still open after ${tick(data.grid[i])}`; });
  }

  function agencyTable() {
    const due = data.due_dates.by_agency;
    $("agency-rows").replaceChildren(...data.agencies.map((a) => {
      const tr = el("tr"), th = el("th", a.name);
      th.scope = "row";
      tr.append(th, el("td", num.format(a.requests)), el("td", pct(a.closed)), el("td", span(a.naive_median_days)),
                el("td", span(a.median_days)), el("td", pct(a.open_after["7"])), el("td", due[a.name] ? pct(due[a.name].closed_by_due_date) : "–"));
      return tr;
    }));
  }

  function fillKinds() {
    const kinds = Object.keys(data.estimates);
    $("kind").replaceChildren(...kinds.map((k) => { const o = el("option", k[0] + k.slice(1).toLowerCase()); o.value = k; return o; }));
    $("kind").value = kinds.includes("HEATING") ? "HEATING" : kinds[0];
    fillBoroughs();
  }
  function fillBoroughs() {
    const keep = $("borough").value;
    const list = Object.keys(data.estimates[$("kind").value]);
    $("borough").replaceChildren(...list.map((b) => { const o = el("option", b[0] + b.slice(1).toLowerCase()); o.value = b; return o; }));
    $("borough").value = list.includes(keep) ? keep : list[0];
  }

  function estimate() {
    const e = data.estimates[$("kind").value][$("borough").value], f = e.forecast, b = data.breaks;
    const within = (share) => { const i = f.findIndex((v) => v <= 1 - share); return i < 0 ? null : b[i]; };
    const half = within(0.5), most = within(0.8);
    const answer = $("answer");
    answer.replaceChildren(el("b", half === null ? "Over two weeks" : "Within " + span(half)), document.createTextNode(
      half === null ? "for half of such requests, by the forecast" : "half of such requests are expected to close"));
    $("estimate-note").textContent = `${most === null ? "Fewer than 8 in 10 close within two weeks." : "8 in 10 within " + span(most) + "."} Average forecast for ${e.requests} requests made 17–23 October.`;
    const box = $("estimate-chart"), [w, h] = frame(box), m = { l: 40, r: 8, t: 8, b: 22 };
    const X = (i) => m.l + i * (w - m.l - m.r) / (b.length - 1), Y = (v) => h - m.b - v * (h - m.t - m.b);
    [0, 0.5, 1].forEach((v) => { svg("line", { class: "grid", x1: m.l, x2: w - m.r, y1: Y(v), y2: Y(v) }, box); svg("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, box).textContent = pct(v); });
    [0, 3, 6, b.length - 1].forEach((i) => svg("text", { x: X(i), y: h - 5, "text-anchor": i === 0 ? "start" : i === b.length - 1 ? "end" : "middle" }, box).textContent = tick(b[i]));
    svg("polyline", { class: "l1", points: f.map((v, i) => `${X(i)},${Y(v)}`).join(" ") }, box);
  }

  function flow() {
    const box = $("flow"), [w, h] = frame(box), m = { l: 44, r: 10, t: 10, b: 24 };
    const rows = data.flow, top = Math.max(...rows.map((r) => Math.max(r.made, r.closed)));
    const X = (i) => m.l + i * (w - m.l - m.r) / (rows.length - 1), Y = (v) => h - m.b - v / top * (h - m.t - m.b);
    [0, 2000, 4000, 6000].filter((v) => v <= top).forEach((v) => { svg("line", { class: "grid", x1: m.l, x2: w - m.r, y1: Y(v), y2: Y(v) }, box); svg("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, box).textContent = num.format(v); });
    rows.forEach((r, i) => { if (i % 7 === 0) svg("text", { x: X(i), y: h - 6, "text-anchor": i === 0 ? "start" : "middle" }, box).textContent = r.day.slice(5); });
    svg("polyline", { class: "l1", points: rows.map((r, i) => `${X(i)},${Y(r.made)}`).join(" ") }, box);
    svg("polyline", { class: "l2", points: rows.map((r, i) => `${X(i)},${Y(r.closed)}`).join(" ") }, box);
  }

  function quality() {
    const c = data.cleaning;
    const hw = c.housing_closed_by_week;
    const day = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
    const items = [
      ["Closed before opened", num.format(c.flags["closed before opened"]), "cannot be timed, set aside; three were closed in 1900"],
      ["Closed the second they opened", num.format(c.flags["closed instantly"]), "kept as instant closures, mostly street lights"],
      ["A date but no time", num.format(c.date_without_time), "every housing request and half the health ones, known only to the day"],
      ["Still open", num.format(c.still_open), "counted as waits of at least their age, not left out"],
      ["Housing closures", "4 days at most", "no housing request was recorded closed more than 4 days after opening, while 72% of those a week old were open"],
      ["Housing record", `${pct(hw[1].closed)} → ${pct(hw[3].closed)}`, `share closed of housing requests made the week of ${day(hw[1].week)} against the week of ${day(hw[3].week)}: older requests should be closed more often, not less, so the file is missing housing closures and their waits here are too long`],
    ];
    $("quality").replaceChildren(...items.map(([a, b, s]) => { const li = el("li"); li.append(el("span", a), el("b", b), el("small", s)); return li; }));
  }

  function equityBars() {
    const e = data.boroughs, top = 0.8;
    $("equity-note").textContent = `chance still open after ${e.days} days; ${e.complaint_types} complaint types common in all five boroughs, ${pct(e.share_of_requests_covered)} of requests. For ${e.complaints_where_boroughs_differ} of them the boroughs' curves differ (log-rank, p < 0.01).`;
    $("equity").replaceChildren(...Object.entries(e.boroughs).map(([name, b]) => {
      const row = el("div", undefined, "bar"), tracks = el("div", undefined, "tracks");
      for (const [cls, v] of [["crude", b.open_after_crude], ["same", b.open_after_same_mix]]) {
        const t = el("span", undefined, "track " + cls), fill = el("b");
        fill.style.width = (100 * v / top).toFixed(1) + "%";
        t.append(fill);
        tracks.append(t);
      }
      row.append(el("span", name[0] + name.slice(1).toLowerCase()), tracks, el("span", `${pct(b.open_after_crude)} → ${pct(b.open_after_same_mix)}`));
      return row;
    }));
  }

  function model() {
    const f = data.test.forecasters;
    $("model-rows").replaceChildren(...Object.entries(f).map(([name, s]) => {
      const tr = el("tr", undefined, name === "Hazard trees" ? "chosen" : ""), th = el("th", name);
      th.scope = "row";
      tr.append(th, el("td", s.concordance_at_3_days.toFixed(3)), ...["1", "3", "7"].map((t) => el("td", s.brier[t].toFixed(3))));
      return tr;
    }));
    const o = data.test.observed_open_after, mo = f["Hazard trees"].mean_open_forecast;
    $("model-note").textContent = `Tested on ${num.format(data.split.test)} requests made 17–23 October, trained only on what was known by the 17th. Lower Brier is better. The trees rank requests best, but forecast too many still open: ${pct(mo["7"])} after a week against ${pct(o["7"])} observed, because closings sped up late in the month.`;
    const box = $("calib"), [w, h] = frame(box), m = { l: 40, r: 10, t: 10, b: 24 };
    const X = (v) => m.l + v * (w - m.l - m.r), Y = (v) => h - m.b - v * (h - m.t - m.b);
    [0, 0.5, 1].forEach((v) => { svg("line", { class: "grid", x1: m.l, x2: w - m.r, y1: Y(v), y2: Y(v) }, box); svg("text", { x: m.l - 6, y: Y(v) + 4, "text-anchor": "end" }, box).textContent = pct(v); svg("text", { x: X(v), y: h - 6, "text-anchor": v === 0 ? "start" : v === 1 ? "end" : "middle" }, box).textContent = pct(v); });
    svg("line", { class: "now", x1: X(0), y1: Y(0), x2: X(1), y2: Y(1) }, box);
    data.test.calibration_at_3_days.forEach((d) => { const c = svg("circle", { class: "dot", cx: X(d.forecast), cy: Y(d.observed), r: 5 }, box); svg("title", {}, c).textContent = `forecast ${pct(d.forecast)}, observed ${pct(d.observed)}`; });
  }

  function remember() {
    const hash = "#" + agency;
    if (location.hash !== hash) history.replaceState(null, "", hash);
  }
  function fromAddress() {
    const a = decodeURIComponent(location.hash.slice(1));
    if (data.agencies.some((x) => x.name === a)) agency = a;
  }
  function show() { chips(); curve(); remember(); }

  async function start() {
    const r = await fetch("data.json");
    if (!r.ok) throw new Error("data.json");
    data = await r.json();
    fromAddress();
    tiles(); agencyTable(); quality(); fillKinds(); estimate(); equityBars(); model(); flow(); show();
    $("kind").addEventListener("change", () => { fillBoroughs(); estimate(); });
    $("borough").addEventListener("change", estimate);
    window.addEventListener("hashchange", () => { fromAddress(); show(); });
    new ResizeObserver(() => { curve(); estimate(); flow(); model(); }).observe($("curves"));
  }

  start().catch((e) => { $("c-title").textContent = "The data could not be loaded (" + e.message + ")."; });
})();
