/* The table engine of the linkage pages and the case page (export/grid.py).
 *
 * The rows arrive as compact data (the <script id="grid-data"> block) and only
 * the page of rows being looked at is drawn.  Filtering, searching and sorting
 * run over every row; drawing runs over a hundred or so.  That is what lets
 * the 50,301-row principal linkage open in a couple of seconds where the
 * page that drew every row as a <tr> took more than thirty.
 *
 * Two views of the same rows: "table" (one row per pair, every column) and
 * "compare" (the two records one above the other in shared columns, the
 * pair's own columns as a line of chips above them).  Everything else --
 * filters, column groups, search, paging, coloring, export -- is shared.
 *
 * Colors: agreement is blue and difference pale yellow, never green and red.
 * That pair would tell a reader which side to believe, and nothing in this
 * package adjudicates (export/review_tool.py says so in writing).
 *
 * Nothing here writes anywhere but the reader's own preferences in this
 * browser (localStorage, wrapped) and the files the reader asks to export.
 */
(function () {
  "use strict";

  var D = JSON.parse(document.getElementById("grid-data").textContent);
  var root = document.documentElement;
  var DEFAULT = root.getAttribute("data-default-lang") || "en";
  var lang = DEFAULT;
  var bundle = I18N[DEFAULT];
  var PAGE = D.page || "grid";

  // ------------------------------------------------------------ preferences
  var remember = function (key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* no matter */ }
  };
  var recall = function (key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  };

  // ------------------------------------------------------------------ text
  var fold = function (s) { return s.toLowerCase(); };
  try {
    var probe = new RegExp("\\p{Diacritic}", "gu");
    if ("Čuro".normalize("NFD").replace(probe, "") === "Curo") {
      fold = function (s) {
        return s.normalize("NFD").replace(probe, "").toLowerCase()
                .replace(/đ/g, "d").replace(/ß/g, "ss");
      };
    }
  } catch (e) { /* keep the plain lower-casing */ }
  if (fold("Đ") !== "d") {
    var base = fold;
    fold = function (s) { return base(s).replace(/đ/g, "d"); };
  }

  var esc = function (s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;");
  };
  var attr = function (s) { return esc(s).replace(/"/g, "&quot;"); };
  var ui = function (key) {
    var text = bundle.ui[key];
    return text === undefined ? (I18N[DEFAULT].ui[key] || key) : text;
  };
  var number = function (n) { return Number(n).toLocaleString(lang); };

  // A web address inside a value, made a link: the same pattern and the same
  // trailing-punctuation rule as export/htmlkit.linkify.
  var URL_RE = /https?:\/\/[^\s<>"]+/g;
  var linkify = function (text) {
    var out = "", at = 0, m;
    URL_RE.lastIndex = 0;
    while ((m = URL_RE.exec(text)) !== null) {
      var url = m[0], trail = "";
      while (url && ".,;:)]'".indexOf(url.charAt(url.length - 1)) !== -1) {
        trail = url.charAt(url.length - 1) + trail;
        url = url.slice(0, -1);
      }
      out += esc(text.slice(at, m.index));
      out += '<a class="open" href="' + attr(url) + '" target="_blank" '
           + 'rel="noopener noreferrer">' + esc(url) + "</a>" + esc(trail);
      at = m.index + m[0].length;
    }
    return out + esc(text.slice(at));
  };
  var textHtml = function (s) {
    return s.indexOf("\n") === -1 && s.indexOf("http") === -1
      ? esc(s) : s.split("\n").map(linkify).join("<br>");
  };

  var linkLabel = function (key, args) {
    var text = (bundle.links || {})[key];
    if (text === undefined) { return null; }
    var a = {};
    for (var k in (args || {})) { a[k] = args[k]; }
    if (a.column !== undefined) {
      a.column = (bundle.link_columns || {})[a.column] || a.column;
    }
    return text.replace(/\{(\w+)\}/g, function (m, name) {
      return a[name] !== undefined ? a[name] : m;
    });
  };
  var fieldList = function (raw) {
    if (!raw) { return ""; }
    return raw.split(",").map(function (f) {
      return bundle.fields[f] || f.replace(/_/g, " ");
    }).join(", ");
  };
  var says = function (v) {
    var phrase = bundle.phrases[v[1]];
    if (phrase === undefined) { return ""; }
    var text = phrase.replace("{place}", v[2] || "");
    if (v[3]) { text += bundle.phrases.list_camp_marked; }
    return text;
  };
  var oneSided = function (raw) {
    return raw.split(",").map(function (part) {
      var cut = part.lastIndexOf(":");
      var field = part.slice(0, cut), code = part.slice(cut + 1);
      var name = bundle.fields[field] || field.replace(/_/g, " ");
      var key = { L: "one_sided_list", R: "one_sided_register",
                  "*": "one_sided_initial" }[code] || "one_sided_source";
      return ui(key).replace("{field}", name).replace("{source}", code);
    }).join("; ");
  };
  var relation = function (phrase) {
    return (bundle.relations || {})[phrase] || phrase;
  };

  // One value as markup, in the language being read.  The attributes are the
  // ones the server-rendered pages carried, so a cell reads the same in the
  // page source as it did before the rows became data.
  var cellHtml = function (v) {
    if (v === "" || v === null || v === undefined) { return ""; }
    if (typeof v === "string") { return textHtml(v); }
    switch (v[0]) {
      case "L":
        var label = (v[2] && linkLabel(v[2], v[3])) || v[4];
        var h = '<a class="open' + (v[5] ? "" : " inexact") + '" href="'
              + attr(v[1]) + '" target="_blank" rel="noopener noreferrer"'
              + (v[2] ? ' data-lk="' + attr(v[2]) + '" data-la="'
                        + attr(JSON.stringify(v[3] || {})) + '"' : "")
              + ">" + esc(label) + "</a>";
        if (v[6]) {
          h += ' <a class="here" href="' + attr(v[6]) + '" target="scan" '
             + 'rel="noopener noreferrer" data-i18n="read_here">'
             + esc(ui("read_here")) + "</a>";
        }
        return h;
      case "N":
        return '<span class="none" data-i18n="' + attr(v[1]) + '">'
             + esc(ui(v[1])) + "</span>";
      case "S":
        return '<span class="says" data-k="' + attr(v[1]) + '" data-p="'
             + attr(v[2] || "") + '"' + (v[3] ? ' data-m="1"' : "") + ">"
             + esc(says(v)) + "</span>";
      case "K":
        return '<span data-kind="' + attr(v[1]) + '">'
             + esc((bundle.place_kind || {})[v[1]] || v[1]) + "</span>";
      case "R":
        return '<span data-rel="' + attr(v[1]) + '">' + esc(relation(v[1]))
             + "</span>";
      case "F":
        return '<span data-fields="' + attr(v[1]) + '">' + esc(fieldList(v[1]))
             + "</span>";
      case "FA":
        if (!v[1]) {
          return '<span class="agreed" data-i18n="name_only">'
               + esc(ui("name_only")) + "</span>";
        }
        return '<span class="agreed" data-fields="' + attr(v[1]) + '">'
             + esc(ui("agreed_on").replace("{fields}", fieldList(v[1])))
             + "</span>";
      case "O":
        return '<span data-one="' + attr(v[1]) + '">' + esc(oneSided(v[1]))
             + "</span>";
      case "Y":
        return '<span data-i18n="yes">' + esc(ui("yes")) + "</span>";
      case "B":
        return '<span data-label="' + attr(v[1]) + '">'
             + esc(bundle.labels[v[1]] || v[1]) + "</span>";
      case "V":
        return v[1].map(function (line) {
          return '<div class="ev"><span class="tag">' + esc(line[0])
               + "</span> " + line.slice(1).map(cellHtml).join(" ")
               + "</div>";
        }).join("");
    }
    return esc(String(v));
  };

  // The same value as plain text: what is searched, sorted on and exported.
  // An address exports as the address; it is searched by what it opens.
  var cellText = function (v, exporting) {
    if (v === "" || v === null || v === undefined) { return ""; }
    if (typeof v === "string") { return v; }
    switch (v[0]) {
      case "L":
        if (exporting) { return v[1]; }
        return (v[2] && linkLabel(v[2], v[3])) || v[4];
      case "N": return ui(v[1]);
      case "S": return says(v);
      case "K": return (bundle.place_kind || {})[v[1]] || v[1];
      case "R": return relation(v[1]);
      case "F": return fieldList(v[1]);
      case "FA": return v[1] ? ui("agreed_on").replace("{fields}",
                                                       fieldList(v[1]))
                             : ui("name_only");
      case "O": return oneSided(v[1]);
      case "Y": return ui("yes");
      case "B": return bundle.labels[v[1]] || v[1];
      case "V":
        return v[1].map(function (line) {
          return line[0] + " " + line.slice(1).map(function (part) {
            return cellText(part, exporting);
          }).join(" ");
        }).join("\n");
    }
    return String(v);
  };

  // ------------------------------------------------------------------ data
  var COLS = D.cols;
  var DICT = D.dict || {};
  var ATTR = {};
  var DISP = [];
  COLS.forEach(function (col, c) {
    if (col.a) { ATTR[col.a] = c; } else { DISP.push(c); }
  });
  var NUMBER = D.number;
  var value = function (row, c) {
    var d = DICT[c];
    return d ? d[row[c]] : row[c];
  };

  // Per-language caches of the text of an interned value, so that a column
  // of six relation phrases is rendered six times and not fifty thousand.
  var textCache = {}, htmlCache = {};
  var resetCaches = function () {
    textCache = {}; htmlCache = {};
    TABLES.forEach(function (t) { t.search = null; t.ctext = {}; t.sortKeys = {}; });
  };
  var text = function (row, c) {
    var d = DICT[c];
    if (!d) { return cellText(row[c], false); }
    var cache = textCache[c] || (textCache[c] = []);
    var i = row[c];
    var hit = cache[i];
    if (hit === undefined) { hit = cache[i] = cellText(d[i], false); }
    return hit;
  };
  // A page may make its row number a link (the case page: into the review
  // tool beside it).  The number is still what is searched and exported.
  var numberHtml = function (row) {
    var n = esc(text(row, NUMBER));
    return D.numlink ? '<a class="open" href="' + attr(D.numlink) + n + '">' + n + "</a>" : n;
  };
  var html = function (row, c) {
    if (c === NUMBER && D.numlink) { return numberHtml(row); }
    var d = DICT[c];
    if (!d) { return cellHtml(row[c]); }
    var cache = htmlCache[c] || (htmlCache[c] = []);
    var i = row[c];
    var hit = cache[i];
    if (hit === undefined) { hit = cache[i] = cellHtml(d[i]); }
    return hit;
  };

  var TABLES = D.tables.map(function (t) {
    var section = document.getElementById("sec-" + t.id);
    return {
      id: t.id, rows: t.rows, view: [], order: null, sortCol: -1, desc: false,
      page: 0, search: null, ctext: {}, sortKeys: {},
      section: section,
      grid: section ? section.querySelector("table.grid") : null,
      cmp: section ? section.querySelector("table.cmp") : null,
      pager: section ? section.querySelector(".pager") : null,
      tally: document.getElementById("tally-" + t.id),
      heading: section ? section.querySelector("h2 [data-i18n]") : null
    };
  });
  var TOTAL = TABLES.reduce(function (n, t) { return n + t.rows.length; }, 0);

  // ------------------------------------------------------------- controls
  var $ = function (id) { return document.getElementById(id); };
  var box = $("q");
  var count = $("count");
  var countKey = (count && count.getAttribute("data-count-key")) || "count_rows_shown";
  var titleKey = root.getAttribute("data-title-key") || "title";
  var selects = Array.prototype.slice.call(
        document.querySelectorAll("select.rowfilter"));
  var colInputs = function () {
    return Array.prototype.slice.call(
      document.querySelectorAll("input.colfilter"));
  };
  var tintBox = $("tint");
  var sizeBox = $("psize");
  var viewButtons = Array.prototype.slice.call(
        document.querySelectorAll("button[data-view]"));
  var view = "compare";
  var hidden = {};

  // ------------------------------------------------------------- filtering
  var parseColFilter = function (raw) {
    var s = raw.trim();
    if (!s) { return null; }
    var m = /^(\d+(?:\.\d+)?)?\s*(?:\.\.|-|–)\s*(\d+(?:\.\d+)?)?$/.exec(s);
    if (m && (m[1] || m[2])) {
      return { num: true, lo: m[1] ? parseFloat(m[1]) : -Infinity,
               hi: m[2] ? parseFloat(m[2]) : Infinity };
    }
    m = /^([<>]=?)\s*(\d+(?:\.\d+)?)$/.exec(s);
    if (m) {
      var x = parseFloat(m[2]);
      return { num: true,
               lo: m[1] === ">" ? x + 1e-9 : (m[1] === ">=" ? x : -Infinity),
               hi: m[1] === "<" ? x - 1e-9 : (m[1] === "<=" ? x : Infinity) };
    }
    m = /^=\s*(.*)$/.exec(s);
    if (m) { return { exact: fold(m[1].trim()) }; }
    if (s === "∅" || s === "(empty)") { return { empty: true }; }
    return { sub: fold(s) };
  };
  var colTextOf = function (t, r, c) {
    var cache = t.ctext[c] || (t.ctext[c] = []);
    var hit = cache[r];
    if (hit === undefined) { hit = cache[r] = fold(text(t.rows[r], c)); }
    return hit;
  };
  var testCol = function (f, s) {
    if (f.empty) { return s === ""; }
    if (f.sub !== undefined) { return s.indexOf(f.sub) !== -1; }
    if (f.exact !== undefined) { return s === f.exact; }
    var m = /-?\d+(?:\.\d+)?/.exec(s);
    if (!m) { return false; }
    var x = parseFloat(m[0]);
    return x >= f.lo && x <= f.hi;
  };
  var searchText = function (t, r) {
    if (!t.search) { t.search = []; }
    var hit = t.search[r];
    if (hit === undefined) {
      var row = t.rows[r], parts = [];
      for (var i = 0; i < DISP.length; i++) { parts.push(text(row, DISP[i])); }
      hit = t.search[r] = fold(parts.join("\u0001"));
    }
    return hit;
  };

  var active = function (keepOnly) {
    var out = { selects: [], cols: [], pairs: [],
                q: keepOnly ? "" : fold((box ? box.value : "").trim()) };
    selects.forEach(function (s) {
      if (!s.value) { return; }
      if (keepOnly && !s.hasAttribute("data-keep")) { return; }
      var name = (s.getAttribute("data-attr") || "").replace(/^data-/, "");
      if (ATTR[name] === undefined) { return; }
      out.selects.push({ c: ATTR[name], has: s.getAttribute("data-mode") === "has",
                         want: s.value, list: s.value.split(",") });
    });
    if (keepOnly) { return out; }
    colInputs().forEach(function (input) {
      var f = parseColFilter(input.value);
      if (!f) { return; }
      if (input.hasAttribute("data-c")) {
        f.c = Number(input.getAttribute("data-c"));
        out.cols.push(f);
      } else {
        f.l = Number(input.getAttribute("data-l"));
        f.r = Number(input.getAttribute("data-r"));
        out.pairs.push(f);
      }
    });
    return out;
  };
  var passes = function (t, r, a) {
    var row = t.rows[r];
    for (var i = 0; i < a.selects.length; i++) {
      var s = a.selects[i];
      var have = value(row, s.c) || "";
      if (s.has) { if (have.indexOf(s.want) === -1) { return false; } }
      else if (s.list.indexOf(have) === -1) { return false; }
    }
    for (var j = 0; j < a.cols.length; j++) {
      if (!testCol(a.cols[j], colTextOf(t, r, a.cols[j].c))) { return false; }
    }
    for (var k = 0; k < a.pairs.length; k++) {
      var p = a.pairs[k];
      if (!testCol(p, colTextOf(t, r, p.l)) && !testCol(p, colTextOf(t, r, p.r))) {
        return false;
      }
    }
    if (a.q && searchText(t, r).indexOf(a.q) === -1) { return false; }
    return true;
  };

  // A table can be switched off as a whole: the pairs a linkage declined are
  // not reported unless the reader asks for them, and the pairs formed only at a wider birth-year
  // tolerance are not there at the published setting.  A table switched off
  // is hidden, and its rows are in no count, chip or export.
  var gated = function (t) {
    if (t.id === "misses" || t.id === "review") {
      var opt = $("show-declined");
      return !!opt && !opt.checked;
    }
    if (t.id === "wider") {
      var w = $("f-ftolw");
      return !!w && (w.value === "0" || w.value === "");
    }
    return false;
  };
  var controls = function () {
    var opt = $("show-declined");
    var state = [box ? box.value : "", opt && opt.checked ? "1" : "0"];
    selects.forEach(function (s) { state.push(s.value); });
    colInputs().forEach(function (i) { state.push(i.value); });
    return state.join("\u0001");
  };
  var applied = null;

  // A filter marked data-keep is the page's own choice of what the table is
  // about (compare.html's pair of sources); the totals count within it.
  var keepTotals = function () {
    var k = active(true);
    TABLES.forEach(function (t) {
      if (!k.selects.length) { t.total = t.rows.length; return; }
      var n = 0;
      for (var r = 0; r < t.rows.length; r++) { if (passes(t, r, k)) { n++; } }
      t.total = n;
    });
  };
  var filter = function () {
    applied = controls();
    var a = active();
    keepTotals();
    TABLES.forEach(function (t) {
      var n = t.rows.length, out = [];
      if (t.order) {
        for (var i = 0; i < n; i++) { if (passes(t, t.order[i], a)) { out.push(t.order[i]); } }
      } else {
        for (var r = 0; r < n; r++) { if (passes(t, r, a)) { out.push(r); } }
      }
      t.view = gated(t) ? [] : out;
      t.page = 0;
    });
  };

  // --------------------------------------------------------------- sorting
  var collator = null;
  try { collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true }); }
  catch (e) { /* plain comparison below */ }
  var asNumber = function (s) {
    var bare = s.replace(/[\s ,]/g, "").replace(/%$/, "");
    return /^[-+]?(\d+(\.\d*)?|\.\d+)$/.test(bare) ? parseFloat(bare) : null;
  };
  var sortTable = function (t, c, down) {
    var n = t.rows.length, keyed = new Array(n), numeric = true, any = false;
    for (var r = 0; r < n; r++) {
      var s = text(t.rows[r], c).trim();
      var x = s === "" ? null : asNumber(s);
      if (s !== "") { any = true; if (x === null) { numeric = false; } }
      keyed[r] = { r: r, s: s, x: x };
    }
    numeric = numeric && any;
    keyed.sort(function (a, b) {
      if ((a.s === "") !== (b.s === "")) { return a.s === "" ? 1 : -1; }
      var side = 0;
      if (a.s !== "") {
        side = numeric ? a.x - b.x
             : (collator ? collator.compare(a.s, b.s) : (a.s < b.s ? -1 : a.s > b.s ? 1 : 0));
        if (down) { side = -side; }
      }
      return side || a.r - b.r;
    });
    t.order = keyed.map(function (k) { return k.r; });
  };
  var clickSort = function (t, c) {
    if (t.sortCol !== c) { t.sortCol = c; t.desc = false; }
    else if (!t.desc) { t.desc = true; }
    else { t.sortCol = -1; t.desc = false; }
    var work = function () {
      if (t.sortCol === -1) { t.order = null; } else { sortTable(t, c, t.desc); }
      var keep = t.view;
      filterOne(t);
      draw(t);
      markSort(t);
      return keep;
    };
    if (t.rows.length > 5000 && window.WORKING) { window.WORKING("busy_working", work); }
    else { work(); }
  };
  var filterOne = function (t) {
    var a = active(), out = [];
    var src = t.order || null, n = t.rows.length;
    for (var i = 0; i < n; i++) {
      var r = src ? src[i] : i;
      if (passes(t, r, a)) { out.push(r); }
    }
    t.view = gated(t) ? [] : out; t.page = 0;
  };
  var markSort = function (t) {
    [t.grid, t.cmp].forEach(function (table) {
      if (!table) { return; }
      var ths = table.querySelectorAll("thead th[data-c]");
      for (var i = 0; i < ths.length; i++) {
        var c = Number(ths[i].getAttribute("data-c"));
        if (c === t.sortCol) {
          ths[i].setAttribute("aria-sort", t.desc ? "descending" : "ascending");
        } else { ths[i].removeAttribute("aria-sort"); }
      }
    });
  };

  // --------------------------------------------------------------- tinting
  // Whether the two records agree on a compared field: "a" agree, "d" differ,
  // "" neither (one or both silent).  Text fields are compared as printed,
  // capitals and accents ignored; the death place by the relation column.
  var AGREE_REL = D.agree_rel || [], DIFFER_REL = D.differ_rel || [];
  var status = function (row, cmp) {
    var mode = cmp[2];
    if (mode === "rel") {
      var code = value(row, ATTR[cmp[3]]);
      return AGREE_REL.indexOf(code) !== -1 ? "a"
           : DIFFER_REL.indexOf(code) !== -1 ? "d" : "";
    }
    var lv = value(row, cmp[0]), rv = value(row, cmp[1]);
    var ls, rs;
    if (mode === "says") {
      ls = lv && lv[0] === "S" ? (lv[2] || "") : "";
      rs = rv && rv[0] === "S" ? (rv[2] || "") : "";
    } else {
      ls = typeof lv === "string" ? lv : cellText(lv, true);
      rs = typeof rv === "string" ? rv : cellText(rv, true);
    }
    ls = fold(ls).replace(/\s+/g, " ").trim();
    rs = fold(rs).replace(/\s+/g, " ").trim();
    if (!ls || !rs) { return ""; }
    return ls === rs ? "a" : "d";
  };
  var tintFor = function (row) {
    var mode = tintBox ? tintBox.value : "";
    var out = {};
    if (!mode) { return out; }
    (D.compare || []).forEach(function (cmp) {
      if (mode === "death" && !cmp[4]) { return; }
      var s = status(row, cmp);
      if (s) { out[cmp[0]] = s; out[cmp[1]] = s; }
    });
    return out;
  };

  // --------------------------------------------------------------- drawing
  // 0 means every row on one page.
  var size = function () {
    var v = Number(sizeBox ? sizeBox.value : 100);
    return v === 0 ? Infinity : (v || 100);
  };
  var slice = function (t) {
    var per = size(), pages = Math.max(1, Math.ceil(t.view.length / per));
    if (t.page >= pages) { t.page = pages - 1; }
    if (t.page < 0) { t.page = 0; }
    if (per === Infinity) { return { from: 0, to: t.view.length, pages: 1 }; }
    return { from: t.page * per, to: Math.min(t.view.length, (t.page + 1) * per),
             pages: pages };
  };
  var TINT_CLASS = { a: " ta", d: " td" };

  // Rows are drawn a slice at a time.  A page of 100 is one slice, drawn at
  // once.  "All" on the principal linkage is up to 73,522 rows, and putting
  // them all into the page at once took one to two minutes (measured: the
  // browser lays the whole table out again), so "all" is one continuous page
  // drawn as it is read: the first slice at once, the next whenever the reader
  // scrolls near the end of what is drawn.  Every row is reachable by
  // scrolling, "Go to #" draws up to the row it is asked for, and the search,
  // filters, counts and exports work on all the rows, drawn or not.
  var SLICE = 1000;
  var stopMore = function (t) {
    if (t.observer) { t.observer.disconnect(); t.observer = null; }
    if (t.sentinel && t.sentinel.parentNode) { t.sentinel.parentNode.removeChild(t.sentinel); }
    t.sentinel = null; t.more = null;
  };
  var stopEarlier = function (t) {
    if (t.earlier && t.earlier.parentNode) { t.earlier.parentNode.removeChild(t.earlier); }
    t.earlier = null;
  };
  // ``t.startAt`` (set by "Go to #" for a row far below what is drawn) starts
  // the drawing at that row's slice instead of the top; a button above the
  // rows then draws the earlier ones, a slice per click, keeping the place.
  var inSlices = function (t, s, build, put, holder, prepend) {
    var token = t.drawToken = (t.drawToken || 0) + 1;
    stopMore(t); stopEarlier(t);
    var startAt = t.startAt; t.startAt = null;
    t.drawn = null;
    if (s.to - s.from <= SLICE) { put(build(s).join("")); return; }
    var first = s.from;
    if (startAt !== null && startAt !== undefined && startAt > s.from) {
      first = Math.max(s.from, startAt - (startAt - s.from) % SLICE);
    }
    var at = first, back = first;
    t.drawn = function (i) { return i >= back && i < at; };
    var label = function () {
      return ui("grid_earlier_rows").replace("{n}", number(Math.min(SLICE, back - s.from)))
        .replace("{left}", number(back - s.from));
    };
    if (back > s.from) {
      t.earlier = document.createElement("button");
      t.earlier.type = "button";
      t.earlier.className = "jrl-btn earlier";
      t.earlier.textContent = label();
      t.earlier.addEventListener("click", function () {
        if (t.drawToken !== token) { return; }
        var from = Math.max(s.from, back - SLICE), h0 = holder.scrollHeight;
        prepend(build({ from: from, to: back }).join(""));
        back = from;
        holder.scrollTop += holder.scrollHeight - h0;
        if (back <= s.from) { stopEarlier(t); } else { t.earlier.textContent = label(); }
      });
      holder.insertBefore(t.earlier, holder.firstChild);
    }
    // The table scrolls in its own pane, so "near the end" is measured there.
    var near = function () {
      if (!t.sentinel || holder.hidden) { return false; }
      return holder.scrollHeight - holder.scrollTop - holder.clientHeight < 1200;
    };
    var more = function (upTo) {
      if (t.drawToken !== token || at >= s.to) { return; }
      var stop = Math.min(s.to, Math.max(at + SLICE, upTo || 0));
      put(build({ from: at, to: stop }).join(""));
      at = stop;
      if (at >= s.to) { stopMore(t); return; }
      if (t.sentinel) {
        t.sentinel.textContent = ui("grid_more_rows")
          .replace("{shown}", number(at - s.from)).replace("{total}", number(s.to - s.from));
      }
      // still near the end after a slice of short rows: draw the next one
      if (near()) { window.requestAnimationFrame(function () { if (near()) { more(); } }); }
    };
    t.sentinel = document.createElement("div");
    t.sentinel.className = "more";
    t.sentinel.setAttribute("aria-live", "polite");
    holder.appendChild(t.sentinel);
    more();
    if (t.drawToken !== token || !t.sentinel) { return; }
    t.more = more;
    if (window.IntersectionObserver) {
      t.observer = new window.IntersectionObserver(function (entries) {
        if (entries.some(function (e) { return e.isIntersecting; })) { more(); }
      }, { root: holder, rootMargin: "0px 0px 1200px 0px" });
      t.observer.observe(t.sentinel);
    } else {
      holder.addEventListener("scroll", function () { if (near()) { more(); } }, { passive: true });
    }
  };
  // In the pairs formed only at a wider tolerance, both birth years carry a
  // badge with how far apart they are.
  var BY = (function () {
    var l = -1, r = -1;
    COLS.forEach(function (col, c) {
      if (col.i === "left.birth_year") { l = c; }
      if (col.i === "right.birth_year") { r = c; }
    });
    return l >= 0 && r >= 0 ? [l, r] : null;
  })();
  var gapHtml = function (t, row, c) {
    if (t.id !== "wider" || !BY || (c !== BY[0] && c !== BY[1])) { return ""; }
    var a = /\d{4}/.exec(text(row, BY[0])), b = /\d{4}/.exec(text(row, BY[1]));
    if (!a || !b) { return ""; }
    var g = Math.abs(Number(a[0]) - Number(b[0]));
    if (!g) { return ""; }
    return ' <span class="ygap" title="' + attr(ui("grid_year_gap").split("{n}").join(g))
         + '">±' + g + "</span>";
  };
  var gridRows = function (t, s) {
    var out = [];
    for (var i = s.from; i < s.to; i++) {
      var r = t.view[i], row = t.rows[r], tint = tintFor(row);
      var cells = "";
      for (var k = 0; k < DISP.length; k++) {
        var c = DISP[k];
        cells += '<td class="c' + c + (TINT_CLASS[tint[c]] || "") + '">'
               + html(row, c) + gapHtml(t, row, c) + "</td>";
      }
      out.push('<tr data-r="' + r + '">' + cells + "</tr>");
    }
    return out;
  };
  var drawGrid = function (t, s) {
    t.grid.tBodies[0].innerHTML = "";
    inSlices(t, s, function (part) { return gridRows(t, part); }, function (chunk) {
      t.grid.tBodies[0].insertAdjacentHTML("beforeend", chunk);
    }, t.grid.parentNode, function (chunk) {
      t.grid.tBodies[0].insertAdjacentHTML("afterbegin", chunk);
    });
  };

  var headingText = function (c) {
    var th = document.querySelector("table.grid thead th.c" + c);
    return th ? th.textContent.trim() : COLS[c].i;
  };
  var CV = D.cview || { fields: [], meta: [], extra: [], sides: ["", ""] };
  var sideLabel = function (which, row) {
    var side = CV.sides[which];
    if (!side) { return ""; }
    if (side[0] === "col") { return row ? text(row, side[1]) : ""; }
    return side[0] === "ui" ? ui(side[1]) : side[1];
  };
  var fieldShown = function (f) { return !(hidden[f[2]] && hidden[f[3]]); };

  var compareRows = function (t, s) {
    var fields = CV.fields.filter(fieldShown);
    var width = fields.length + 1;
    var meta = CV.meta.filter(function (c) { return !hidden[c]; });
    var extra = CV.extra.filter(function (c) { return !hidden[c]; });
    var labels = {};
    meta.concat(extra).forEach(function (c) { labels[c] = esc(headingText(c)); });
    var out = [];
    for (var i = s.from; i < s.to; i++) {
      var r = t.view[i], row = t.rows[r], tint = tintFor(row);
      var left = esc(sideLabel(0, row)), right = esc(sideLabel(1, row));
      var chips = '<span class="num">#' + numberHtml(row) + "</span>";
      meta.forEach(function (c) {
        var h = html(row, c);
        if (!h) { return; }
        chips += '<span class="mc" title="' + labels[c] + '"><span class="mk">'
               + labels[c] + "</span> " + h + "</span>";
      });
      var l = "", rr = "";
      fields.forEach(function (f) {
        l += '<td class="' + (TINT_CLASS[tint[f[2]]] || "").trim() + '">'
           + html(row, f[2]) + gapHtml(t, row, f[2]) + "</td>";
        rr += '<td class="' + (TINT_CLASS[tint[f[3]]] || "").trim() + '">'
            + html(row, f[3]) + gapHtml(t, row, f[3]) + "</td>";
      });
      var more = "";
      extra.forEach(function (c) {
        var h = html(row, c);
        if (h) { more += '<div class="xi"><span class="mk">' + labels[c] + "</span> " + h + "</div>"; }
      });
      // One table body for all pairs, a pair being the rows from its "gap"
      // to the next: a body per pair made Firefox lay out every earlier pair
      // again whenever more were drawn (1.5 s per thousand drawn, measured).
      out.push('<tr class="gap"><td colspan="' + width + '"></td></tr>'
        + '<tr class="meta pair" data-r="' + r + '"><td colspan="' + width + '">' + chips + "</td></tr>"
        + '<tr class="side sl"><td class="who">' + left + "</td>" + l + "</tr>"
        + '<tr class="side sr"><td class="who">' + right + "</td>" + rr + "</tr>"
        + (more ? '<tr class="extra"><td></td><td colspan="' + (width - 1) + '">'
                  + more + "</td></tr>" : ""));
    }
    return out;
  };
  var drawCompare = function (t, s) {
    var fields = CV.fields.filter(fieldShown);
    var width = fields.length + 1;
    // The header is rebuilt too: which fields are shown is a reader's choice.
    var head = '<tr><th class="who"></th>' + fields.map(function (f) {
      return '<th data-c="' + f[2] + '" tabindex="0" data-sortable="">'
           + esc(fieldHeading(f)) + "</th>";
    }).join("") + "</tr>"
      + '<tr class="fbox"><td></td>' + fields.map(function (f) {
      var id = "cf-" + f[2] + "-" + f[3];
      var was = document.getElementById(id);
      return '<td><input class="colfilter" type="search" autocomplete="off" id="'
           + id + '" data-l="' + f[2] + '" data-r="' + f[3] + '" placeholder="'
           + attr(ui("grid_filter_placeholder")) + '" title="'
           + attr(ui("grid_filter_help")) + '" aria-label="'
           + attr(fieldHeading(f)) + '" value="' + attr(was ? was.value : (pairValues[id] || "")) + '"></td>';
    }).join("") + "</tr>";
    var table = t.cmp;
    var tbodies = table.tBodies;
    while (tbodies.length) { table.removeChild(tbodies[0]); }
    table.tHead.innerHTML = head;
    if (s.to <= s.from) {
      table.insertAdjacentHTML("beforeend", '<tbody><tr><td class="empty" colspan="'
        + width + '">' + esc(ui("grid_nothing")) + "</td></tr></tbody>");
    }
    var body = document.createElement("tbody");
    body.className = "pairs";
    table.appendChild(body);
    inSlices(t, s, function (part) { return compareRows(t, part); }, function (chunk) {
      body.insertAdjacentHTML("beforeend", chunk);
    }, table.parentNode, function (chunk) {
      body.insertAdjacentHTML("afterbegin", chunk);
    });
    markSort(t);
  };
  // The values typed into the compare view's filters, kept across redraws.
  var pairValues = {};
  var fieldHeading = function (f) {
    var key = f[1];
    return (bundle[f[0]] || {})[key] || I18N[DEFAULT][f[0]][key] || key;
  };

  var drawPager = function (t, s) {
    if (!t.pager) { return; }
    var n = t.view.length;
    if (!n) { t.pager.innerHTML = ""; return; }
    var b = function (to, key, glyph, off) {
      return '<button type="button" data-to="' + to + '"' + (off ? " disabled" : "")
           + ' aria-label="' + attr(ui(key)) + '" title="' + attr(ui(key)) + '">'
           + glyph + "</button>";
    };
    var last = s.pages - 1;
    t.pager.innerHTML =
        b(0, "grid_first", "«", t.page === 0)
      + b(t.page - 1, "grid_prev", "‹", t.page === 0)
      + '<span class="pinfo">' + esc(ui("grid_page_of")
          .replace("{page}", number(t.page + 1)).replace("{pages}", number(s.pages)))
      + '</span><span class="prange">' + esc(ui("grid_rows_range")
          .replace("{from}", number(s.from + 1)).replace("{to}", number(s.to))
          .replace("{total}", number(n))) + "</span>"
      + b(t.page + 1, "grid_next", "›", t.page >= last)
      + b(last, "grid_last", "»", t.page >= last);
  };

  var draw = function (t) {
    if (!t.section) { return; }
    t.section.hidden = gated(t);
    var s = slice(t);
    var compare = view === "compare";
    if (t.grid) {
      t.grid.parentNode.hidden = compare;
      if (!compare) { drawGrid(t, s); }
    }
    if (t.cmp) {
      t.cmp.parentNode.hidden = !compare;
      if (compare) { drawCompare(t, s); }
    }
    drawPager(t, s);
    // The filter boxes stick under the headings, however tall those wrap.
    var shown = compare ? t.cmp : t.grid;
    if (shown && shown.tHead && shown.tHead.rows.length) {
      shown.style.setProperty("--hh", shown.tHead.rows[0].offsetHeight + "px");
    }
  };

  var total = function () {
    return TABLES.reduce(function (n, t) {
      return n + (t.total === undefined ? t.rows.length : t.total); }, 0);
  };
  var tableTotal = function (t) { return t.total === undefined ? t.rows.length : t.total; };
  // How many of the wider-tolerance rows form at a given tolerance, filters
  // aside: the "of" of the headline at that tolerance.
  var widerTotals = {};
  var widerTotal = function (t, width) {
    if (widerTotals[width] === undefined) {
      var c = ATTR.ftol, n = 0;
      for (var i = 0; i < t.rows.length; i++) {
        if (String(value(t.rows[i], c) || "").indexOf(width) !== -1) { n++; }
      }
      widerTotals[width] = n;
    }
    return widerTotals[width];
  };
  // The headline count.  A linkage page holds the pairs formed and the pairs
  // declined (and, on some builds, a review zone) in tables of their own, and
  // a bare "8,493 of 73,522 shown" over a table that says "of 50,301 rows"
  // read as two counts that disagree.  Where more than one table has rows, the
  // headline says how its total divides, table by table, in the same words.
  var headline = function (shown, key) {
    var parts = TABLES.filter(function (t) { return t.section && t.rows.length; });
    var named = parts.every(function (t) {
      return bundle.ui["grid_part_" + t.id] !== undefined
          || I18N[DEFAULT].ui["grid_part_" + t.id] !== undefined;
    });
    if (parts.length < 2 || !named) {
      return ui(key).replace("{shown}", number(shown)).replace("{total}", number(total()));
    }
    // Where the first table is the pairs formed, lead with it alone -- the
    // published result -- and name the other tables only as "also shown",
    // and only those with rows showing.  Adding formed pairs to declined ones
    // counts nothing.
    if (parts[0].id === "pairs") {
      var main = ui("grid_headline_main").replace("{shown}", number(parts[0].view.length))
        .replace("{total}", number(tableTotal(parts[0])));
      // At a wider tolerance the pairs it adds are pairs formed too: lead with
      // the sum, and say what it sums.
      var wider = parts.filter(function (t) { return t.id === "wider"; })[0];
      var width = $("f-ftolw") ? $("f-ftolw").value : "";
      if (wider && width && width !== "0") {
        var a = parts[0].view.length, b = wider.view.length;
        main = ui("grid_headline_sum").split("{n}").join(width)
          .replace("{sum}", number(a + b))
          .replace("{total}", number(tableTotal(parts[0]) + widerTotal(wider, width)))
          .replace("{published}", number(a)).replace("{added}", number(b));
      }
      var also = parts.slice(1).filter(function (t) { return t.view.length && t.id !== "wider"; })
        .map(function (t) {
          return ui("grid_part_short").replace("{shown}", number(t.view.length))
            .replace("{label}", ui("grid_part_" + t.id));
        });
      return also.length ? main + " · " + ui("grid_headline_also").replace("{parts}", also.join(", "))
                         : main;
    }
    return ui("grid_shown_split").replace("{shown}", number(shown))
      .replace("{total}", number(total()))
      .replace("{parts}", parts.map(function (t) {
        return ui("grid_part").replace("{label}", ui("grid_part_" + t.id))
          .replace("{shown}", number(t.view.length)).replace("{total}", number(tableTotal(t)));
      }).join(" · "));
  };
  var counts = function () {
    var shown = 0;
    TABLES.forEach(function (t) {
      shown += t.view.length;
      if (t.tally) {
        t.tally.textContent = ui("count_rows_shown")
          .replace("{shown}", number(t.view.length))
          .replace("{total}", number(tableTotal(t)));
      }
    });
    if (count) { count.textContent = headline(shown, countKey); }
    drawChips(shown);
  };

  var drawChips = function (shown) {
    var holder = $("chips");
    if (!holder) { return; }
    var out = ['<span class="chip total">' + esc(headline(shown, "grid_shown_total"))
               + "</span>"];
    var cfg = D.chips;
    if (cfg) {
      var tallies = {}, order = [];
      // The chips tally the pairs formed alone where the page has them, as
      // the headline does: a declined pair is not a finding.
      var formed = TABLES.filter(function (t) {
        return (t.id === "pairs" || t.id === "wider") && t.section; });
      (formed.length ? formed : TABLES).forEach(function (t) {
        for (var i = 0; i < t.view.length; i++) {
          var row = t.rows[t.view[i]];
          var k = DICT[cfg.col] ? row[cfg.col] : JSON.stringify(row[cfg.col]);
          if (!(k in tallies)) { tallies[k] = 0; order.push(k); }
          tallies[k]++;
        }
      });
      order.sort(function (a, b) { return tallies[b] - tallies[a]; });
      order.forEach(function (k) {
        var v = DICT[cfg.col] ? DICT[cfg.col][k] : JSON.parse(k);
        var label = cellText(v, false) || "—";
        var code = cfg.codes ? cfg.codes[typeof v === "string" ? v : v[1]] : null;
        out.push('<button type="button" class="chip"'
          + (code !== null && code !== undefined ? ' data-code="' + attr(code) + '"' : "")
          + ' title="' + attr(label) + '"><span class="cl">' + esc(label) + "</span> <b>"
          + number(tallies[k]) + "</b></button>");
      });
    }
    holder.innerHTML = out.join("");
  };

  var drawAll = function () {
    // an optional table with no rows at all is a card saying so; it goes
    // with its checkbox like the others
    var opt = $("show-declined");
    ["misses", "review"].forEach(function (id) {
      var none = document.getElementById("sec-" + id + "-none");
      if (none && opt) { none.hidden = !opt.checked; }
    });
    TABLES.forEach(draw);
    counts();
  };

  var run = function () { filter(); drawAll(); };

  // ------------------------------------------------------- column visibility
  var visStyle = document.createElement("style");
  document.head.appendChild(visStyle);
  var hiddenKey = "jrl-grid-hidden-" + PAGE;
  var applyHidden = function () {
    var rules = [];
    COLS.forEach(function (col, c) {
      if (hidden[c]) { rules.push("table.grid .c" + c); }
    });
    visStyle.textContent = rules.length ? rules.join(",") + "{display:none}" : "";
    var ids = COLS.filter(function (col, c) { return hidden[c]; })
                  .map(function (col) { return col.i; });
    remember(hiddenKey, JSON.stringify(ids));
    // The menu's boxes and the group buttons say what is in force.
    var boxes = document.querySelectorAll("#colbox input[data-c]");
    for (var i = 0; i < boxes.length; i++) {
      boxes[i].checked = !hidden[Number(boxes[i].getAttribute("data-c"))];
    }
    var groups = document.querySelectorAll("#groups button[data-g]");
    for (var j = 0; j < groups.length; j++) {
      var g = groups[j].getAttribute("data-g");
      var all = true, none = true;
      COLS.forEach(function (col, c) {
        if (col.g !== g) { return; }
        if (hidden[c]) { all = false; } else { none = false; }
      });
      groups[j].setAttribute("aria-pressed", all ? "true" : (none ? "false" : "mixed"));
    }
  };
  var recallHidden = function () {
    var raw = recall(hiddenKey);
    if (!raw) { return; }
    try {
      var ids = JSON.parse(raw);
      COLS.forEach(function (col, c) {
        if (ids.indexOf(col.i) !== -1 && col.g !== "row") { hidden[c] = true; }
      });
    } catch (e) { /* ignore a damaged preference */ }
  };
  var groupLabel = function (g) {
    var spec = (D.groups || []).filter(function (x) { return x[0] === g; })[0];
    if (!spec) { return g; }
    return ui(spec[1]).replace("{source}", spec[2] || "");
  };
  var buildGroupControls = function () {
    var holder = $("groups");
    if (!holder) { return; }
    holder.innerHTML = (D.groups || []).map(function (spec) {
      return '<button type="button" class="toggle" data-g="' + attr(spec[0])
           + '" aria-pressed="true">' + esc(groupLabel(spec[0])) + "</button>";
    }).join("");
    var colbox = $("colbox");
    if (colbox) {
      var parts = [];
      (D.groups || []).forEach(function (spec) {
        parts.push('<div class="cg"><div class="cgh">' + esc(groupLabel(spec[0])) + "</div>");
        DISP.forEach(function (c) {
          if (COLS[c].g !== spec[0]) { return; }
          parts.push('<label class="cb"><input type="checkbox" data-c="' + c + '"> '
                     + esc(headingText(c)) + "</label>");
        });
        parts.push("</div>");
      });
      colbox.innerHTML = parts.join("");
    }
    applyHidden();
  };

  // ------------------------------------------------------------- language
  var fill = function (name, pick) {
    var nodes = document.querySelectorAll("[" + name + "]");
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].closest && nodes[i].closest("tbody")) { continue; }
      var out = pick(nodes[i].getAttribute(name), nodes[i]);
      if (out !== null && out !== undefined) { nodes[i].innerHTML = out; }
    }
  };
  var applyLang = function (code) {
    if (!I18N[code]) { return; }
    lang = code;
    bundle = I18N[code];
    root.setAttribute("lang", code);
    if (bundle.ui[titleKey]) { document.title = bundle.ui[titleKey]; }
    fill("data-i18n", function (key) { return bundle.ui[key]; });
    fill("data-col", function (key) { return esc(bundle.columns[key] || key); });
    fill("data-paircol", function (key, node) {
      var heading = esc((bundle.pair_columns || {})[key] || key);
      var source = node.getAttribute("data-source");
      return source ? heading + " (" + esc(source) + ")" : heading;
    });
    fill("data-rel", function (key) { return esc(relation(key)); });
    fill("data-label", function (key) { return esc(bundle.labels[key] || key); });
    fill("data-i18n-n", function (n) {
      return esc(ui("grid_tolerance_n").replace(/\{n\}/g, n));
    });
    fill("data-fields", function (raw) { return esc(fieldList(raw)); });
    fill("data-i18n-sides", function (key, node) {
      var text = bundle.ui[key];
      if (text === undefined) { return null; }
      var sides = (node.getAttribute("data-sides") || "|").split("|");
      return esc(text).replace("{left}", esc(sides[0])).replace("{right}", esc(sides[1]));
    });
    var ph = document.querySelectorAll("[data-i18n-ph]");
    for (var p = 0; p < ph.length; p++) {
      ph[p].setAttribute("placeholder", ui(ph[p].getAttribute("data-i18n-ph")));
    }
    var tt = document.querySelectorAll("[data-i18n-title]");
    for (var q = 0; q < tt.length; q++) {
      tt[q].setAttribute("title", ui(tt[q].getAttribute("data-i18n-title")));
    }
    var colf = document.querySelectorAll("table.grid input.colfilter");
    for (var f = 0; f < colf.length; f++) {
      colf[f].setAttribute("placeholder", ui("grid_filter_placeholder"));
      colf[f].setAttribute("title", ui("grid_filter_help"));
      colf[f].setAttribute("aria-label", headingText(Number(colf[f].getAttribute("data-c"))));
    }
    var blocks = document.querySelectorAll(".lang-block");
    for (var j = 0; j < blocks.length; j++) {
      blocks[j].className = "lang-block"
        + (blocks[j].getAttribute("data-lang") === code ? " on" : "");
    }
    resetCaches();
    buildGroupControls();
    if (window.JRL_LANG) { window.JRL_LANG.set(code); } else { remember("jrl-lang", code); }
    // A sorted column is sorted on its text, which has just changed language.
    TABLES.forEach(function (t) {
      if (t.sortCol !== -1) { sortTable(t, t.sortCol, t.desc); }
    });
    var keep = TABLES.map(function (t) { return t.page; });
    filter();
    TABLES.forEach(function (t, i) { t.page = keep[i]; });
    drawAll();
  };

  // ------------------------------------------------------------------ views
  var setView = function (which) {
    view = which === "table" ? "table" : "compare";
    remember("jrl-view-" + PAGE, view);
    viewButtons.forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-view") === view ? "true" : "false");
    });
    root.setAttribute("data-view", view);
    TABLES.forEach(draw);
  };

  // ------------------------------------------------------------------ go to
  var goTo = function () {
    var input = $("goto"), note = $("gotomsg");
    var want = (input.value || "").trim().replace(/^#/, "");
    if (!want) { return; }
    for (var k = 0; k < TABLES.length; k++) {
      var t = TABLES[k];
      for (var i = 0; i < t.view.length; i++) {
        if (text(t.rows[t.view[i]], NUMBER) === want) {
          // With every row on one page there is nothing to redraw, but the
          // row may still be waiting for its slice to be drawn.
          if (size() !== Infinity) {
            t.page = Math.floor(i / size());
            draw(t);
          } else if (t.drawn && !t.drawn(i)) {
            // close below what is drawn: draw on to it; far: start there
            if (t.more && t.drawn(i - 3 * SLICE)) { t.more(i + 1); }
            else { t.startAt = i; draw(t); }
          }
          var r = t.view[i], section = t.section, tries = 0;
          var show = function () {
            var node = section.querySelector('tr[data-r="' + r + '"]');
            if (!node) {
              if (++tries < 600) { window.setTimeout(show, 100); }
              return;
            }
            var lit = [node];
            if (node.classList.contains("pair")) {
              for (var n = node.nextElementSibling; n && !n.classList.contains("gap");
                   n = n.nextElementSibling) { lit.push(n); }
            }
            lit.forEach(function (x) { x.classList.add("hit"); });
            node.scrollIntoView({ block: "center" });
            window.setTimeout(function () {
              lit.forEach(function (x) { x.classList.remove("hit"); });
            }, 2400);
          };
          show();
          if (note) { note.textContent = ""; }
          return;
        }
      }
    }
    var exists = TABLES.some(function (t) {
      return t.rows.some(function (row) { return text(row, NUMBER) === want; });
    });
    if (note) {
      note.textContent = ui(exists ? "grid_goto_hidden" : "grid_goto_absent")
                           .replace("{n}", want);
    }
  };

  // ----------------------------------------------------------------- export
  var visibleCols = function () {
    return DISP.filter(function (c) { return !hidden[c]; });
  };
  var exportTables = function () {
    return TABLES.filter(function (t) { return t.rows.length > 0; });
  };
  var tableName = function (t) {
    return t.heading ? t.heading.textContent.trim() : t.id;
  };
  var matrix = function (t, cols) {
    return t.view.map(function (r) {
      var row = t.rows[r];
      return cols.map(function (c) { return cellText(value(row, c), true); });
    });
  };
  var csv = function (pre) {
    var cols = visibleCols(), several = exportTables().length > 1;
    var cell = function (s) {
      s = String(s);
      return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    var head = cols.map(headingText);
    if (several) { head.unshift(ui("grid_table_column")); }
    var lines = [head.map(cell).join(",")];
    exportTables().forEach(function (t) {
      var name = tableName(t);
      (pre ? pre[t.id] : matrix(t, cols)).forEach(function (values) {
        if (several) { values.unshift(name); }
        lines.push(values.map(cell).join(","));
      });
    });
    return "﻿" + lines.join("\r\n") + "\r\n";
  };

  // The file writers are export/xlsx.js's, shared with the other pages.
  var xlsx = function (pre) {
    var cols = visibleCols(), head = cols.map(headingText);
    return window.JRL_XLSX.build(exportTables().map(function (t) {
      return { name: tableName(t), head: head, rows: pre ? pre[t.id] : matrix(t, cols) };
    }));
  };
  var download = function (blob, name) { window.JRL_XLSX.download(blob, name); };
  var fileStem = function () { return (D.name || PAGE) + "_shown"; };
  var exportCsv = function (pre) {
    download(new Blob([csv(pre)], { type: "text/csv;charset=utf-8" }), fileStem() + ".csv");
  };
  var exportXlsx = function (pre) { download(xlsx(pre), fileStem() + ".xlsx"); };

  // The same two files, written a slice of rows per frame with the progress
  // bar showing how far it has got, so that a page of fifty thousand rows
  // does not freeze with nothing on screen.  The text of every cell is the
  // slow part; it is worked out here, and the file assembled from it at once.
  var exporting = false;
  var warmThen = function (button, finish) {
    if (exporting) { return; }
    exporting = true;
    button.setAttribute("aria-busy", "true");
    button.disabled = true;
    var cols = visibleCols(), jobs = [], pre = {};
    exportTables().forEach(function (t) {
      pre[t.id] = [];
      for (var i = 0; i < t.view.length; i++) { jobs.push([t, t.view[i]]); }
    });
    var at = 0, STEP = 2500;
    var done = function () {
      try { finish(pre); } finally {
        if (window.JRL_PROGRESS) { window.JRL_PROGRESS.hide(); }
        button.removeAttribute("aria-busy");
        button.disabled = false;
        exporting = false;
      }
    };
    var step = function () {
      var stop = Math.min(jobs.length, at + STEP);
      for (; at < stop; at++) {
        var row = jobs[at][0].rows[jobs[at][1]], values = new Array(cols.length);
        for (var k = 0; k < cols.length; k++) { values[k] = cellText(value(row, cols[k]), true); }
        pre[jobs[at][0].id].push(values);
      }
      if (window.JRL_PROGRESS) {
        window.JRL_PROGRESS.show("busy_exporting", jobs.length ? at / jobs.length : 1);
      }
      if (at < jobs.length) { window.requestAnimationFrame(step); }
      else { window.requestAnimationFrame(function () { window.setTimeout(done, 0); }); }
    };
    if (window.JRL_PROGRESS) { window.JRL_PROGRESS.show("busy_exporting", 0); }
    window.requestAnimationFrame(function () { window.requestAnimationFrame(step); });
  };

  // ------------------------------------------------------------------ wiring
  var debounce = null;
  var later = function () {
    window.clearTimeout(debounce);
    debounce = window.setTimeout(function () {
      var cold = TABLES.some(function (t) { return !t.search && t.rows.length > 5000; });
      if (cold && box && box.value.trim() && window.WORKING) {
        window.WORKING("busy_filtering", run);
      } else { run(); }
    }, 120);
  };
  if (box) { box.addEventListener("input", later); }
  selects.forEach(function (s) { s.addEventListener("change", run); });
  document.addEventListener("input", function (event) {
    var target = event.target;
    if (target && target.classList && target.classList.contains("colfilter")) {
      if (target.hasAttribute("data-l")) { pairValues[target.id] = target.value; }
      later();
    }
  });
  document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || !target.closest) { return; }
    var th = target.closest("thead th[data-c]");
    if (th) {
      var section = th.closest("section[id^='sec-']");
      var t = TABLES.filter(function (x) { return x.section === section; })[0];
      if (t) { clickSort(t, Number(th.getAttribute("data-c"))); }
      return;
    }
    var pageButton = target.closest(".pager button[data-to]");
    if (pageButton) {
      var sec = pageButton.closest("section[id^='sec-']");
      var tt = TABLES.filter(function (x) { return x.section === sec; })[0];
      if (tt) {
        tt.page = Number(pageButton.getAttribute("data-to"));
        draw(tt);
        tt.section.scrollIntoView({ block: "start" });
      }
      return;
    }
    var group = target.closest("#groups button[data-g]");
    if (group) {
      var g = group.getAttribute("data-g");
      var showing = group.getAttribute("aria-pressed") === "true";
      COLS.forEach(function (col, c) { if (col.g === g) { hidden[c] = showing; } });
      applyHidden();
      if (view === "compare") { TABLES.forEach(draw); }
      return;
    }
    var chip = target.closest("#chips button[data-code]");
    if (chip && D.chips && D.chips.select) {
      var select = $(D.chips.select);
      if (select) {
        var code = chip.getAttribute("data-code");
        select.value = select.value === code ? "" : code;
        if (select.value !== code && select.value !== "") { select.value = ""; }
        run();
      }
      return;
    }
    var v = target.closest("button[data-view]");
    if (v) { setView(v.getAttribute("data-view")); }
  });
  document.addEventListener("keydown", function (event) {
    var th = event.target && event.target.closest ? event.target.closest("thead th[data-c]") : null;
    if (th && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      th.click();
    }
  });
  document.addEventListener("change", function (event) {
    var target = event.target;
    if (target && target.matches && target.matches("#colbox input[data-c]")) {
      hidden[Number(target.getAttribute("data-c"))] = !target.checked;
      applyHidden();
      if (view === "compare") { TABLES.forEach(draw); }
    }
  });
  var showAll = $("showall");
  if (showAll) {
    showAll.addEventListener("click", function () {
      hidden = {};
      applyHidden();
      TABLES.forEach(draw);
    });
  }
  var clear = $("clearall");
  if (clear) {
    clear.addEventListener("click", function () {
      if (box) { box.value = ""; }
      selects.forEach(function (s) { if (!s.hasAttribute("data-keep")) { s.value = ""; } });
      colInputs().forEach(function (i) { i.value = ""; });
      pairValues = {};
      run();
    });
  }
  if (tintBox) {
    tintBox.addEventListener("change", function () {
      remember("jrl-tint-" + PAGE, tintBox.value);
      root.setAttribute("data-tint", tintBox.value || "off");
      TABLES.forEach(draw);
    });
  }
  if (sizeBox) {
    sizeBox.addEventListener("change", function () {
      remember("jrl-psize", sizeBox.value);
      TABLES.forEach(function (t) { t.page = 0; draw(t); });
    });
  }
  var gotoBox = $("goto");
  if (gotoBox) {
    gotoBox.addEventListener("keydown", function (event) {
      if (event.key === "Enter") { event.preventDefault(); goTo(); }
    });
  }
  var declinedBox = $("show-declined");
  if (declinedBox) { declinedBox.addEventListener("change", function () { run(); }); }
  var gotoButton = $("gotobtn");
  if (gotoButton) { gotoButton.addEventListener("click", goTo); }
  ["", "-top"].forEach(function (suffix) {
    var csvButton = $("export-csv" + suffix), xlsxButton = $("export-xlsx" + suffix);
    if (csvButton) {
      csvButton.addEventListener("click", function () { warmThen(csvButton, exportCsv); });
    }
    if (xlsxButton) {
      xlsxButton.addEventListener("click", function () { warmThen(xlsxButton, exportXlsx); });
    }
  });

  var langBox = $("lang"), themeBox = $("theme");
  var applyTheme = function (choice) {
    root.setAttribute("data-theme", choice);
    remember("jrl-theme", choice);
  };
  if (langBox) {
    langBox.addEventListener("change", function () {
      window.WORKING ? window.WORKING("busy_working", function () { applyLang(langBox.value); })
                     : applyLang(langBox.value);
    });
  }
  if (themeBox) { themeBox.addEventListener("change", function () { applyTheme(themeBox.value); }); }

  // A sticky table header sits under the sticky title bar.
  var bar = document.querySelector("header.bar");
  var stick = function () {
    if (bar) { root.style.setProperty("--bar", bar.offsetHeight + "px"); }
  };
  window.addEventListener("resize", stick);

  // ------------------------------------------------------------------ start
  var wanted = window.JRL_LANG ? window.JRL_LANG.get() : recall("jrl-lang");
  if (langBox) { langBox.value = (wanted && I18N[wanted]) ? wanted : DEFAULT; }
  var theme = window.JRL_THEME ? window.JRL_THEME.get() : recall("jrl-theme");
  if (themeBox) { themeBox.value = (theme === "light" || theme === "dark") ? theme : "auto"; }
  applyTheme(themeBox ? themeBox.value : "auto");
  var size0 = recall("jrl-psize");
  if (sizeBox && size0 && sizeBox.querySelector('option[value="' + size0 + '"]')) {
    sizeBox.value = size0;
  }
  var tint0 = recall("jrl-tint-" + PAGE);
  if (tintBox && tint0 !== null && tintBox.querySelector('option[value="' + tint0 + '"]')) {
    tintBox.value = tint0;
  }
  if (tintBox) { root.setAttribute("data-tint", tintBox.value || "off"); }
  var view0 = recall("jrl-view-" + PAGE);
  view = view0 === "table" || view0 === "compare" ? view0 : (D.view || "compare");
  viewButtons.forEach(function (b) {
    b.setAttribute("aria-pressed", b.getAttribute("data-view") === view ? "true" : "false");
  });
  root.setAttribute("data-view", view);
  recallHidden();
  applyLang(langBox ? langBox.value : DEFAULT);
  stick();

  // A browser that restores the controls after a reload or a return does so
  // without an event; the rows are filtered again whenever what the controls
  // say differs from what was applied.
  var sync = function () {
    if (langBox && langBox.value !== lang) { langBox.value = lang; }
    if (controls() !== applied) { run(); }
  };
  document.addEventListener("DOMContentLoaded", sync);
  window.addEventListener("load", sync);
  window.addEventListener("pageshow", sync);
  window.setTimeout(sync, 0);
  if (window.JRL_PROGRESS) { window.JRL_PROGRESS.hide(); }

  // For the tests and for a reader at the console: the data and what is shown.
  window.GRID = {
    data: D,
    value: function (row, c) { return value(row, c); },
    shown: function () { return TABLES.reduce(function (n, t) { return n + t.view.length; }, 0); },
    view: function (id) {
      var t = TABLES.filter(function (x) { return x.id === id; })[0];
      return t ? t.view.slice() : null;
    },
    csv: function () { return csv(); },
    xlsxBlob: function () { return xlsx(); },
    setView: setView,
    run: run,
    // Redraw every label from the data and the headings' attributes, after a
    // page script changed them (compare.html names the two sources chosen).
    relabel: function () { applyLang(lang); },
    tint: function (row) { return tintFor(row); }
  };
})();
