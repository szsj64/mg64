// The behavior of the pages export/source_browser.py writes.  See that
// module's docstring for what the pages are for and why the data is shaped the
// way it is; this file assumes it.
//
// Five globals are written into the page above this script: SOURCE, NROWS,
// COLS (one {k,l,t,f} per column), DICT (one array of distinct values per
// column, sorted, empty first) and CYR (linkkit.namenorm's transliteration
// table).  The cell codes arrive as base-36 text in a <script type=text/plain>
// and are decoded here into one flat Int32Array.
//
// The one idea worth stating: a filter is evaluated against a column's
// dictionary, not against the rows.  Typing into a box builds a Uint8Array of
// one byte per distinct value, and the pass over the rows is then an integer
// lookup per active column.  That is what keeps a 657,101-row table answering
// a keystroke.

(function () {
  "use strict";

  var NCOLS = COLS.length;
  var ROWH = 25;              // must match the td height in the stylesheet
  var BUFFER = 12;            // rows drawn beyond the viewport, each way
  var FACET_ALL = null;       // a column with every box ticked filters nothing

  var CODES = null;           // NROWS * NCOLS, row-major
  var FOLDED = [];            // per column, the dictionary folded for searching
  var NUMS = [];              // per column, the dictionary as numbers
  var filtered = null;        // row indices that pass, then sorted
  var nrows = 0;

  var textF = [], loF = [], hiF = [], tickF = [], visible = [], colW = [];
  var shown = [];             // the visible columns, in order
  var exact = false, query = "";
  var sortCol = -1, sortDesc = false;
  var drawnFrom = -1, drawnTo = -1;
  var detailAt = -1;

  var scroll, body, head, panel, status, grid;

  // --------------------------------------------------------------- helpers

  function esc(text) {
    return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;")
                       .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  // A plain value with every web address in it made a link (the list's
  // citations end in the USHMM address, which would otherwise be dead text).
  // The rest stays escaped text; trailing sentence punctuation is left outside
  // the link.  A reference to a printed page is not an address and
  // is not touched.
  function linkify(s) {
    s = String(s === null || s === undefined ? '' : s);
    var out = '', at = 0, re = /https?:\/\/[^\s<>"]+/g, m;
    while ((m = re.exec(s)) !== null) {
      var u = m[0], t = '';
      while (u && ".,;:)]'".indexOf(u.slice(-1)) >= 0) { t = u.slice(-1) + t; u = u.slice(0, -1); }
      out += esc(s.slice(at, m.index)) + '<a class="open" href="' + esc(u) +
             '" target="_blank" rel="noopener noreferrer">' + esc(u) + '</a>' + esc(t);
      at = m.index + m[0].length;
    }
    return out + esc(s.slice(at));
  }

  function code(row, col) { return CODES[row * NCOLS + col]; }

  function raw(row, col) { return DICT[col][CODES[row * NCOLS + col]]; }

  // A link column holds "what it opens\tthe address\tflag" in one dictionary
  // entry, because the three always vary together and one dictionary is
  // smaller than three.  These take it apart again.  The flag is "1" where the
  // address opens a page about this person and nobody else, which is what
  // licenses putting the link on the name; see NAME_COLUMNS in the module.
  function linkText(value) {
    var tab = value.indexOf("\t");
    return tab < 0 ? value : value.slice(0, tab);
  }
  function linkURL(value) {
    var tab = value.indexOf("\t"), end;
    if (tab < 0) { return ""; }
    end = value.indexOf("\t", tab + 1);
    return end < 0 ? value.slice(tab + 1) : value.slice(tab + 1, end);
  }
  function linkPerson(value) {
    var tab = value.indexOf("\t"), end;
    if (tab < 0) { return false; }
    end = value.indexOf("\t", tab + 1);
    return end >= 0 && value.slice(end + 1) === "1";
  }

  // The address of the page about the person in this row, or "" -- read off
  // the document column, so a name links to exactly what that column opens and
  // the two can never drift apart.
  function personURL(row) {
    var v = DICT[DOCCOL][CODES[row * NCOLS + DOCCOL]];
    return v && linkPerson(v) ? linkURL(v) : "";
  }

  function isNameCol(col) {
    return NAMECOLS.indexOf(col) >= 0;
  }

  function nameCell(text, url) {
    return '<a href="' + esc(url) + '" target="_blank" '
         + 'rel="noopener noreferrer">' + esc(text) + "</a>";
  }

  // What a cell says, as text, for the exports and the clipboard: an address
  // rather than the sentence describing it, because a spreadsheet cell holding
  // "scan page 412" is a cell nobody can follow.
  function plain(value, col) {
    return COLS[col].t === "link" ? linkURL(value) : value;
  }

  // linkkit.namenorm.prepare_name's first three passes, in its order, from its
  // own tables: Cyrillic, then case, then the Croatian and German letters,
  // then whatever combining marks are left.  It must agree cell for cell with
  // fold() in source_browser.py, because that is what ordered the dictionaries
  // this searches.  See that function for what is deliberately left out.
  function fold(text) {
    var out = "", i, ch;
    for (i = 0; i < text.length; i++) {
      ch = text.charAt(i);
      out += FOLD.cyrillic.hasOwnProperty(ch) ? FOLD.cyrillic[ch] : ch;
    }
    out = out.toLowerCase();
    for (i = 0; i < FOLD.latin.length; i++) {
      // String.replace with a string replaces one occurrence in JavaScript and
      // all of them in Python.  This is Python's meaning.
      out = out.split(FOLD.latin[i][0]).join(FOLD.latin[i][1]);
    }
    return out.normalize ? out.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
                         : out;
  }

  function foldedDict(col) {
    if (!FOLDED[col]) {
      var d = DICT[col], out = new Array(d.length), i;
      for (i = 0; i < d.length; i++) { out[i] = fold(d[i]); }
      FOLDED[col] = out;
    }
    return FOLDED[col];
  }

  function numDict(col) {
    if (!NUMS[col]) {
      var d = DICT[col], out = new Float64Array(d.length), i;
      for (i = 0; i < d.length; i++) {
        out[i] = d[i] === "" ? NaN : parseFloat(d[i]);
      }
      NUMS[col] = out;
    }
    return NUMS[col];
  }

  function commas(number) {
    return String(number).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  // ---------------------------------------------------------------- decode

  function decode(done) {
    var node = document.getElementById("raw");
    var text = node.textContent;
    var total = NROWS * NCOLS;
    var pos = 0, cell = 0, value = 0, digits = false, length = text.length;
    var bar = document.getElementById("bar");
    CODES = new Int32Array(total);
    filtered = new Int32Array(NROWS);

    // Anything that is not a base-36 digit ends a cell, rather than the comma
    // and the newline specifically: the block begins and ends with whitespace,
    // a file that has been through a Windows editor has carriage returns in it,
    // and a decoder that counted either as a value would shift every column by
    // one and be wrong in a way that still renders.
    function step() {
      var stop = Math.min(total, cell + 500000), ch;
      while (cell < stop && pos < length) {
        ch = text.charCodeAt(pos++);
        if (ch >= 48 && ch <= 57) {            // "0".."9"
          value = value * 36 + (ch - 48);
          digits = true;
        } else if (ch >= 97 && ch <= 122) {    // "a".."z"
          value = value * 36 + (ch - 87);
          digits = true;
        } else if (digits) {
          CODES[cell++] = value;
          value = 0;
          digits = false;
        }
      }
      bar.style.width = (100 * cell / total).toFixed(1) + "%";
      bar.parentNode.parentNode.setAttribute("aria-valuenow",
                                             String(Math.round(100 * cell / total)));
      if (cell < total && pos < length) {
        setTimeout(step, 0);
        return;
      }
      if (digits && cell < total) { CODES[cell++] = value; }
      // Let the browser reclaim the fifty-odd megabytes of source text; the
      // page never needs it again and a tab holding both costs twice.
      text = null;
      node.textContent = "";
      node.parentNode.removeChild(node);
      done();
    }
    step();
  }

  // --------------------------------------------------------------- filters

  function maskText(col, needle, whole) {
    var d = foldedDict(col), mask = new Uint8Array(d.length), i;
    if (whole) {
      for (i = 0; i < d.length; i++) { mask[i] = d[i] === needle ? 1 : 0; }
    } else {
      for (i = 0; i < d.length; i++) { mask[i] = d[i].indexOf(needle) >= 0 ? 1 : 0; }
    }
    return mask;
  }

  function maskRange(col, lo, hi) {
    var n = numDict(col), mask = new Uint8Array(n.length), i, v;
    for (i = 0; i < n.length; i++) {
      v = n[i];
      mask[i] = (v === v && (lo === null || v >= lo) && (hi === null || v <= hi))
                ? 1 : 0;
    }
    return mask;
  }

  function maskTicks(col) {
    var set = tickF[col], mask = new Uint8Array(DICT[col].length), i;
    for (i = 0; i < mask.length; i++) { mask[i] = set[i] ? 1 : 0; }
    return mask;
  }

  function activeFilters() {
    var out = [], c;
    for (c = 0; c < NCOLS; c++) {
      if (textF[c]) { out.push([c, maskText(c, fold(textF[c]), exact)]); }
      if (tickF[c] !== FACET_ALL) { out.push([c, maskTicks(c)]); }
      if (loF[c] !== null || hiF[c] !== null) {
        out.push([c, maskRange(c, loF[c], hiF[c])]);
      }
    }
    return out;
  }

  function applyFilters() {
    var active = activeFilters();
    var queryMasks = null, c, i, row, base, ok;
    if (query) {
      queryMasks = [];
      var needle = fold(query);
      for (c = 0; c < NCOLS; c++) {
        queryMasks.push(maskText(c, needle, exact));
      }
    }
    var n = 0;
    for (row = 0; row < NROWS; row++) {
      base = row * NCOLS;
      ok = true;
      for (i = 0; i < active.length; i++) {
        if (!active[i][1][CODES[base + active[i][0]]]) { ok = false; break; }
      }
      if (ok && queryMasks) {
        ok = false;
        for (i = 0; i < NCOLS; i++) {
          if (queryMasks[i][CODES[base + i]]) { ok = true; break; }
        }
      }
      if (ok) { filtered[n++] = row; }
    }
    nrows = n;
    doSort();
    scroll.scrollTop = 0;
    drawnFrom = drawnTo = -1;
    render();
    setStatus();
    markCards();
  }

  function markCards() {
    var c, card;
    for (c = 0; c < NCOLS; c++) {
      card = document.getElementById("fc" + c);
      if (!card) { continue; }
      var on = !!textF[c] || tickF[c] !== FACET_ALL
               || loF[c] !== null || hiF[c] !== null;
      card.className = on ? "fcard active" : "fcard";
    }
  }

  // ------------------------------------------------------------------ sort

  function doSort() {
    var view = filtered.subarray(0, nrows);
    if (sortCol < 0) {
      // Natural order is the order the source was parsed in, which for every
      // source here is the order it is printed in.  That is a real order and
      // is the one the page opens on.
      if (sortDesc) {
        var half = Math.floor(nrows / 2), i, swap;
        for (i = 0; i < half; i++) {
          swap = view[i]; view[i] = view[nrows - 1 - i]; view[nrows - 1 - i] = swap;
        }
      }
      return;
    }
    var col = sortCol, dir = sortDesc ? -1 : 1;
    if (COLS[col].t === "num") {
      var nd = numDict(col);
      view.sort(function (a, b) {
        var x = nd[CODES[a * NCOLS + col]], y = nd[CODES[b * NCOLS + col]];
        var xe = x !== x, ye = y !== y;        // NaN: the cell is empty
        if (xe || ye) { return xe && ye ? a - b : (xe ? 1 : -1); }
        return x === y ? a - b : (x < y ? -dir : dir);
      });
    } else {
      // The dictionaries are written sorted, so ordering by code is ordering
      // by value and no string is compared at all.  Code zero is the empty
      // cell and is kept at the bottom either way: an empty is not a small
      // value, it is the absence of one, and sorting a column to find what it
      // holds should not first show what it does not.
      view.sort(function (a, b) {
        var x = CODES[a * NCOLS + col], y = CODES[b * NCOLS + col];
        if (!x || !y) { return (!x && !y) ? a - b : (x ? -1 : 1); }
        return x === y ? a - b : (x < y ? -dir : dir);
      });
    }
  }

  // ---------------------------------------------------------------- render

  function rowHTML(row, position) {
    var base = row * NCOLS, out = '<tr data-pos="' + position + '">', j, c, v;
    // Resolved once per row rather than once per name column: three of the ten
    // sources fill all three name columns, and this reads the same cell.
    var mine = NAMECOLS.length ? personURL(row) : "";
    for (j = 0; j < shown.length; j++) {
      c = shown[j];
      v = DICT[c][CODES[base + c]];
      if (COLS[c].t === "link") {
        out += v === "" ? "<td></td>"
             : '<td><a href="' + esc(linkURL(v)) + '" target="_blank" '
               + 'rel="noopener noreferrer">' + esc(linkText(v)) + "</a></td>";
      } else {
        out += "<td" + (COLS[c].t === "num" ? ' class="num"' : "")
             + ' title="' + esc(v) + '">'
             + (mine && v && isNameCol(c) ? nameCell(v, mine) : linkify(v))
             + "</td>";
      }
    }
    return out + "</tr>";
  }

  function spacer(height) {
    return '<tr class="spacer"><td colspan="' + shown.length + '" style="height:'
         + height + 'px;padding:0;border:none"></td></tr>';
  }

  function render() {
    var top = scroll.scrollTop, height = scroll.clientHeight;
    var from = Math.max(0, Math.floor(top / ROWH) - BUFFER);
    var to = Math.min(nrows, Math.ceil((top + height) / ROWH) + BUFFER);
    if (from === drawnFrom && to === drawnTo) { return; }
    drawnFrom = from;
    drawnTo = to;
    var parts = [], i;
    if (from > 0) { parts.push(spacer(from * ROWH)); }
    for (i = from; i < to; i++) { parts.push(rowHTML(filtered[i], i)); }
    if (to < nrows) { parts.push(spacer((nrows - to) * ROWH)); }
    body.innerHTML = parts.join("");
  }

  function buildHead() {
    var parts = ["<tr>"], j, c, arrow;
    for (j = 0; j < shown.length; j++) {
      c = shown[j];
      arrow = c === sortCol ? (sortDesc ? "\u25bc" : "\u25b2") : "";
      parts.push('<th data-col="' + c + '" style="width:' + colW[c] + 'px" '
                 + 'title="' + esc(COLS[c].k) + " \u2014 click to sort, "
                 + 'double-click the edge to fit">' + esc(COLS[c].l)
                 + ' <span class="arrow">' + arrow + "</span>"
                 + '<span class="grip" data-col="' + c + '"></span></th>');
    }
    head.innerHTML = parts.join("") + "</tr>";
  }

  function setStatus() {
    var text = "<b>" + commas(nrows) + "</b> of " + commas(NROWS) + " records";
    if (nrows !== NROWS) { text += " shown"; }
    if (sortCol >= 0) {
      text += " \u00b7 by " + esc(COLS[sortCol].l)
            + (sortDesc ? " \u2193" : " \u2191");
    }
    status.innerHTML = text;
  }

  function recomputeShown() {
    shown = [];
    for (var c = 0; c < NCOLS; c++) { if (visible[c]) { shown.push(c); } }
    if (sortCol >= 0 && !visible[sortCol]) { sortCol = -1; }
    buildHead();
    drawnFrom = drawnTo = -1;
    render();
    setStatus();
  }

  // ------------------------------------------------------------ the panel

  function buildPanel() {
    var parts = [], c, col, values, i;
    for (c = 0; c < NCOLS; c++) {
      col = COLS[c];
      values = DICT[c];
      parts.push('<div class="fcard" id="fc' + c + '">');
      parts.push('<label><input type="checkbox" class="vis" data-col="' + c
                 + '" checked> ' + esc(col.l)
                 + ' <span style="color:var(--quiet);font-weight:normal">'
                 + commas(values.length - (values[0] === "" ? 1 : 0))
                 + " values</span></label>");
      parts.push('<input class="ftext" data-col="' + c
                 + '" placeholder="contains\u2026" autocomplete="off">');
      if (col.t === "num") {
        parts.push('<div class="range" style="margin-top:4px">'
                   + '<input class="flo" data-col="' + c + '" placeholder="min">'
                   + '<input class="fhi" data-col="' + c + '" placeholder="max">'
                   + "</div>");
      }
      if (col.f) {
        parts.push("<details><summary>list</summary><div class=\"ticks\">");
        parts.push('<button class="mini tall" data-col="' + c + '">All</button> '
                   + '<button class="mini tnone" data-col="' + c
                   + '">None</button>');
        for (i = 0; i < values.length; i++) {
          parts.push('<label title="' + esc(values[i] || "empty")
                     + '"><input type="checkbox" class="tick" data-col="' + c
                     + '" data-code="' + i + '" checked>'
                     + (values[i] === ""
                        ? '<span style="color:var(--quiet)">(empty)</span>'
                        : esc(values[i])) + "</label>");
        }
        parts.push("</div></details>");
      }
      parts.push('<div style="margin-top:4px">'
                 + '<button class="mini chart" data-col="' + c
                 + '">Distribution</button></div>');
      parts.push("</div>");
    }
    panel.innerHTML = parts.join("");
  }

  function readTicks(col) {
    var boxes = panel.querySelectorAll('.tick[data-col="' + col + '"]');
    var set = {}, all = true, i, box;
    for (i = 0; i < boxes.length; i++) {
      box = boxes[i];
      if (box.checked) { set[box.getAttribute("data-code")] = 1; }
      else { all = false; }
    }
    tickF[col] = all ? FACET_ALL : set;
  }

  function number(text) {
    text = String(text).trim();
    if (!text) { return null; }
    var value = parseFloat(text);
    return value === value ? value : null;
  }

  // -------------------------------------------------------- column widths

  var measurer = null;

  function textWidth(text) {
    if (!measurer) {
      measurer = document.createElement("canvas").getContext("2d");
      measurer.font = "12.5px -apple-system, 'Segoe UI', Roboto, Arial, sans-serif";
    }
    return measurer.measureText(text).width;
  }

  // Excel's double-click-the-edge behavior: the widest thing in the column,
  // measured rather than guessed.  Only the rows that pass the filters are
  // measured, and at most a few thousand of them, because a column fitted to a
  // value the reader has filtered away is a column of white space.
  function autoFit(col) {
    var wide = textWidth(COLS[col].l) + 26, i, v, limit = Math.min(nrows, 4000);
    for (i = 0; i < limit; i++) {
      v = raw(filtered[i], col);
      if (COLS[col].t === "link") { v = linkText(v); }
      if (v.length > 200) { v = v.slice(0, 200); }
      wide = Math.max(wide, textWidth(v) + 18);
    }
    colW[col] = Math.max(40, Math.min(1200, Math.ceil(wide)));
    buildHead();
  }

  // --------------------------------------------------------- the detail card

  function showDetail(position) {
    if (position < 0 || position >= nrows) { return; }
    detailAt = position;
    var row = filtered[position], c, v, parts = [];
    var mine = NAMECOLS.length ? personURL(row) : "";
    var title = [];
    for (c = 0; c < NCOLS; c++) {
      if (COLS[c].k === "surname" || COLS[c].k === "name"
          || COLS[c].k === "name_full") {
        v = raw(row, c);
        if (v) { title.push(v); }
      }
    }
    document.getElementById("dtitle").textContent =
        (title.join(" ") || SOURCE) + "  \u00b7  row "
        + commas(position + 1) + " of " + commas(nrows);
    parts.push("<table>");
    for (c = 0; c < NCOLS; c++) {
      v = raw(row, c);
      // Every field, including the empty ones and the hidden ones: the card is
      // where a reader finds out that this source states nothing at all about
      // a person's father, and a card that dropped the blanks could not say it.
      if (COLS[c].t === "link" && v) {
        v = '<a href="' + esc(linkURL(v)) + '" target="_blank" '
            + 'rel="noopener noreferrer">' + esc(linkText(v)) + "</a>";
      } else if (v && mine && isNameCol(c)) {
        v = nameCell(v, mine);
      } else {
        v = v ? linkify(v) : '<span style="color:var(--quiet)">\u2014</span>';
      }
      parts.push("<tr><th>" + esc(COLS[c].l) + "</th><td>" + v + "</td></tr>");
    }
    parts.push("</table>");
    document.getElementById("dbody").innerHTML = parts.join("");
    var dialog = document.getElementById("detail");
    if (!dialog.open) { dialog.showModal(); }
  }

  function copyDetail() {
    if (detailAt < 0) { return; }
    var row = filtered[detailAt], lines = [], c;
    for (c = 0; c < NCOLS; c++) {
      lines.push(COLS[c].l + "\t" + plain(raw(row, c), c));
    }
    var text = lines.join("\n");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text);
    } else {
      var box = document.createElement("textarea");
      box.value = text;
      document.body.appendChild(box);
      box.select();
      document.execCommand("copy");
      document.body.removeChild(box);
    }
    var button = document.getElementById("dcopy");
    button.textContent = "Copied";
    setTimeout(function () { button.textContent = "Copy"; }, 1200);
  }

  // ---------------------------------------------------------- distribution

  // The widest span still drawn a year at a time.  Beyond it a bar is under
  // two pixels and the picture stops being one; and a single mistyped 19111 in
  // one record would otherwise turn the whole chart into one spike beside a
  // flat line.  Past the limit the equal-bin chart takes over and says so,
  // which is a worse picture but an honest one -- nothing is dropped to keep
  // the axis tidy.
  var YEAR_SPAN_MAX = 600;

  // The three colors figures/age_heaping.py draws the same distribution in
  // (Paul Tol's qualitative set, via figures/base.py).  Repeated here rather
  // than derived because this file has no way to read that one; if they ever
  // disagree the paper's figure is the one that is right.
  var ZERO_COLOR = "#CCBB44", TWO_COLOR = "#EE6677", OTHER_COLOR = "#4477AA";

  function isYearCol(col) {
    return YEARCOLS.indexOf(col) >= 0 && COLS[col].t === "num";
  }

  // One row per year over the whole observed span, gaps included as zeroes.  A
  // year with nobody in it is a fact about the source and has to occupy its
  // place on the axis, or the years either side of it close up and the spacing
  // stops meaning anything.
  function yearCounts(col) {
    var nd = numDict(col), counts = {}, lo = Infinity, hi = -Infinity;
    var i, v, kept = 0, rows = [];
    for (i = 0; i < nrows; i++) {
      v = nd[code(filtered[i], col)];
      if (v !== v || v !== Math.floor(v)) { continue; }
      counts[v] = (counts[v] || 0) + 1;
      kept += 1;
      if (v < lo) { lo = v; }
      if (v > hi) { hi = v; }
    }
    if (!kept || hi - lo + 1 > YEAR_SPAN_MAX) { return null; }
    for (v = lo; v <= hi; v++) {
      rows.push({ label: String(v), year: v, n: counts[v] || 0 });
    }
    return {
      rows: rows, lo: lo, hi: hi, kept: kept,
      note: "one bar per year, " + lo + " to " + hi + ". "
            + commas(kept) + " of the " + commas(nrows)
            + " records now shown state one; " + commas(nrows - kept)
            + " do not."
    };
  }

  function distribution(col) {
    var counts = {}, i, key, nd, bins = null;
    if (isYearCol(col)) {
      var byYear = yearCounts(col);
      if (byYear) { return byYear; }
    }
    var numeric = COLS[col].t === "num" && DICT[col].length > 42;
    if (numeric) {
      nd = numDict(col);
      var lo = Infinity, hi = -Infinity, v;
      for (i = 0; i < nrows; i++) {
        v = nd[code(filtered[i], col)];
        if (v === v) { if (v < lo) { lo = v; } if (v > hi) { hi = v; } }
      }
      if (lo > hi) { numeric = false; } else {
        var width = (hi - lo) / 30 || 1;
        bins = [];
        for (i = 0; i < 30; i++) { bins.push({ label: "", n: 0 }); }
        for (i = 0; i < nrows; i++) {
          v = nd[code(filtered[i], col)];
          if (v !== v) { continue; }
          var slot = Math.min(29, Math.floor((v - lo) / width));
          bins[slot].n += 1;
        }
        for (i = 0; i < 30; i++) {
          var a = lo + i * width, b = a + width;
          bins[i].label = (Math.round(a * 100) / 100) + "\u2013"
                        + (Math.round(b * 100) / 100);
        }
        return { rows: bins, note: "30 equal bins over " + lo + " to " + hi };
      }
    }
    for (i = 0; i < nrows; i++) {
      key = code(filtered[i], col);
      counts[key] = (counts[key] || 0) + 1;
    }
    var out = [];
    for (key in counts) {
      if (counts.hasOwnProperty(key)) {
        out.push({ label: DICT[col][key] || "(empty)", n: counts[key] });
      }
    }
    out.sort(function (a, b) { return b.n - a.n || (a.label < b.label ? -1 : 1); });
    var total = out.length;
    var kept = out.slice(0, 40);
    return {
      rows: kept,
      note: total > 40 ? "the 40 commonest of " + commas(total)
                         + " distinct values, over the "
                         + commas(nrows) + " records now shown"
                       : commas(total) + " distinct values, over the "
                         + commas(nrows) + " records now shown"
    };
  }

  // What the chart dialog is showing, so that ticking "Mark 0 and 2" or moving
  // the pointer over a bar redraws the same numbers instead of recounting the
  // table.
  var chartData = null, chartYear = null;

  function chartInk() {
    var style = getComputedStyle(document.documentElement);
    return {
      ink: style.getPropertyValue("--ink").trim() || "#000",
      quiet: style.getPropertyValue("--quiet").trim() || "#666",
      rule: style.getPropertyValue("--rule").trim() || "#ddd",
      link: style.getPropertyValue("--link").trim() || "#0b4f9c",
      page: style.getPropertyValue("--page").trim() || "#fff"
    };
  }

  function yearColor(year, marked, plain) {
    if (!marked) { return plain; }
    if (year % 10 === 0) { return ZERO_COLOR; }
    if (year % 10 === 2) { return TWO_COLOR; }
    return OTHER_COLOR;
  }

  function drawYears() {
    var data = chartData, rows = data.rows;
    var marked = document.getElementById("cdigits").checked;
    var canvas = document.getElementById("canvas");
    var ctx = canvas.getContext("2d");
    var c = chartInk();
    var pad = { l: 62, r: 14, t: 14, b: 34 };
    canvas.width = 720;
    canvas.height = 380;
    var w = canvas.width - pad.l - pad.r, h = canvas.height - pad.t - pad.b;
    ctx.fillStyle = c.page;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.font = "11px -apple-system, 'Segoe UI', Roboto, Arial, sans-serif";
    ctx.textBaseline = "middle";

    var most = 0, i;
    for (i = 0; i < rows.length; i++) { most = Math.max(most, rows[i].n); }
    var barW = w / rows.length;

    // The y axis first, so the bars sit on top of its gridlines.
    ctx.textAlign = "right";
    for (i = 0; i <= 4; i++) {
      var y = pad.t + h - h * i / 4;
      ctx.strokeStyle = c.rule;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pad.l, y + 0.5);
      ctx.lineTo(pad.l + w, y + 0.5);
      ctx.stroke();
      ctx.fillStyle = c.quiet;
      ctx.fillText(commas(Math.round(most * i / 4)), pad.l - 6, y);
    }

    for (i = 0; i < rows.length; i++) {
      var barH = most ? h * rows[i].n / most : 0;
      var x = pad.l + i * barW;
      ctx.fillStyle = yearColor(rows[i].year, marked, c.link);
      // At least a pixel of ink for a year that has somebody in it, and none
      // at all for a year that has nobody: a gap in the comb is the point.
      if (rows[i].n) { barH = Math.max(1, barH); }
      ctx.fillRect(x, pad.t + h - barH, Math.max(1, barW - (barW > 3 ? 1 : 0)),
                   barH);
    }

    if (chartYear !== null) {
      var hx = pad.l + (chartYear - data.lo) * barW + barW / 2;
      ctx.strokeStyle = c.ink;
      ctx.globalAlpha = 0.35;
      ctx.beginPath();
      ctx.moveTo(hx, pad.t);
      ctx.lineTo(hx, pad.t + h);
      ctx.stroke();
      ctx.globalAlpha = 1;
    }

    ctx.strokeStyle = c.ink;
    ctx.beginPath();
    ctx.moveTo(pad.l + 0.5, pad.t);
    ctx.lineTo(pad.l + 0.5, pad.t + h + 0.5);
    ctx.lineTo(pad.l + w, pad.t + h + 0.5);
    ctx.stroke();

    // Ticks on the decades, which is where a reader looks for a year anyway,
    // thinned further if a decade label would not fit.
    var every = 10;
    while (w / ((data.hi - data.lo) / every) < 44) { every += 10; }
    ctx.textAlign = "center";
    ctx.fillStyle = c.quiet;
    for (var year = Math.ceil(data.lo / every) * every; year <= data.hi;
         year += every) {
      ctx.fillText(String(year), pad.l + (year - data.lo) * barW + barW / 2,
                   pad.t + h + 12);
    }

    if (marked) {
      var key = [[ZERO_COLOR, "ends in 0"], [TWO_COLOR, "ends in 2"],
                 [OTHER_COLOR, "other"]];
      ctx.textAlign = "left";
      var kx = pad.l + 8;
      for (i = 0; i < key.length; i++) {
        ctx.fillStyle = key[i][0];
        ctx.fillRect(kx, pad.t + 2, 9, 9);
        ctx.fillStyle = c.quiet;
        ctx.fillText(key[i][1], kx + 13, pad.t + 7);
        kx += 16 + ctx.measureText(key[i][1]).width;
      }
    }
  }

  function yearAt(event) {
    var data = chartData;
    if (!data || !data.lo) { return null; }
    var canvas = document.getElementById("canvas");
    var box = canvas.getBoundingClientRect();
    var pad = { l: 62, r: 14 };
    var scale = canvas.width / box.width;
    var x = (event.clientX - box.left) * scale;
    var w = canvas.width - pad.l - pad.r;
    var i = Math.floor((x - pad.l) / (w / data.rows.length));
    return (i >= 0 && i < data.rows.length) ? data.rows[i].year : null;
  }

  function setYearReadout() {
    var out = document.getElementById("cread");
    if (chartYear === null || !chartData) {
      out.className = "note";
      out.textContent = "Point at the chart to read a year.";
      return;
    }
    var n = chartData.rows[chartYear - chartData.lo].n;
    out.className = "note on";
    out.textContent = chartYear + " \u2014 " + commas(n)
                    + (n === 1 ? " record" : " records");
  }

  function drawBars(data) {
    var canvas = document.getElementById("canvas");
    var rows = data.rows;
    var pad = 6, labelW = 210, countW = 70, barH = 15, gap = 4;
    canvas.width = 720;
    canvas.height = Math.max(60, pad * 2 + rows.length * (barH + gap));
    var ctx = canvas.getContext("2d");
    var style = getComputedStyle(document.documentElement);
    var ink = style.getPropertyValue("--ink").trim() || "#000";
    var link = style.getPropertyValue("--link").trim() || "#0b4f9c";
    var page = style.getPropertyValue("--page").trim() || "#fff";
    ctx.fillStyle = page;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.font = "12px -apple-system, 'Segoe UI', Roboto, Arial, sans-serif";
    ctx.textBaseline = "middle";
    var most = 0, i;
    for (i = 0; i < rows.length; i++) { most = Math.max(most, rows[i].n); }
    var barMax = canvas.width - labelW - countW - pad * 2;
    for (i = 0; i < rows.length; i++) {
      var y = pad + i * (barH + gap);
      var text = rows[i].label;
      while (text.length > 3 && ctx.measureText(text).width > labelW - 8) {
        text = text.slice(0, -2);
      }
      if (text !== rows[i].label) { text += "\u2026"; }
      ctx.fillStyle = ink;
      ctx.textAlign = "right";
      ctx.fillText(text, pad + labelW - 8, y + barH / 2);
      ctx.fillStyle = link;
      ctx.fillRect(pad + labelW, y,
                   most ? Math.max(1, barMax * rows[i].n / most) : 0, barH);
      ctx.fillStyle = ink;
      ctx.textAlign = "left";
      ctx.fillText(commas(rows[i].n), pad + labelW + barMax + 8, y + barH / 2);
    }
  }

  function drawChart(col) {
    chartData = distribution(col);
    chartYear = null;
    var years = !!chartData.lo;
    document.getElementById("cmark").hidden = !years;
    document.getElementById("cread").hidden = !years;
    document.getElementById("canvas").className = years ? "years" : "";
    if (years) { setYearReadout(); drawYears(); } else { drawBars(chartData); }
    document.getElementById("ctitle").textContent = COLS[col].l;
    document.getElementById("cnote").textContent = chartData.note;
    var dialog = document.getElementById("chart");
    if (!dialog.open) { dialog.showModal(); }
  }

  // ---------------------------------------------------------------- export

  function downloadBlob(parts, filename, type) {
    var url = URL.createObjectURL(new Blob(parts, { type: type }));
    var anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    setTimeout(function () { URL.revokeObjectURL(url); }, 5000);
  }

  function quoted(text) {
    return '"' + String(text).replace(/"/g, '""') + '"';
  }

  function tooMany() {
    return nrows > 200000 && !window.confirm(
      commas(nrows) + " rows is a very large file and some spreadsheets will "
      + "not open it. Filter first, or continue?");
  }

  // How many rows make a build worth announcing.  Measured in headless Chrome
  // over this source's largest browser: 657,101 rows take about 1.7 seconds to
  // write as CSV and about 2.9 as Excel, and the page is frozen throughout, so
  // a reader who clicks sees nothing happen and clicks again.  Twenty thousand
  // is where the same measurement crosses a tenth of a second; below it the
  // file is written inside a frame and a spinner would be a flicker.
  var ANNOUNCE = 20000;

  // The button, if the click came from one -- the test hook calls these with
  // nothing, and gets the old synchronous behavior, which is what a test can
  // assert on.  ``BUSY`` paints the busy state before running the work; see
  // export/htmlkit.py for why that needs two frames.
  function slow(button, work) {
    if (button && nrows >= ANNOUNCE && window.BUSY) {
      window.BUSY(button, "Working\u2026", work);
    } else {
      work();
    }
  }

  function buildCSV(button) {
    // Asked before the button goes busy, not inside the work: a confirmation
    // sitting over a page that says it is working is a page lying about what
    // it is waiting for.
    if (tooMany()) { return; }
    slow(button, function () { writeCSV(); });
  }

  function writeCSV() {
    var parts = ["\ufeff"], line = [], j, c, i, base, buffer = [];
    for (j = 0; j < shown.length; j++) { line.push(quoted(COLS[shown[j]].l)); }
    parts.push(line.join(",") + "\r\n");
    for (i = 0; i < nrows; i++) {
      base = filtered[i] * NCOLS;
      line = [];
      for (j = 0; j < shown.length; j++) {
        c = shown[j];
        line.push(quoted(plain(DICT[c][CODES[base + c]], c)));
      }
      buffer.push(line.join(","));
      if (buffer.length >= 10000) {
        parts.push(buffer.join("\r\n") + "\r\n");
        buffer = [];
      }
    }
    if (buffer.length) { parts.push(buffer.join("\r\n") + "\r\n"); }
    downloadBlob(parts, SOURCE + "_selection.csv", "text/csv;charset=utf-8;");
  }

  function buildExcel(button) {
    if (tooMany()) { return; }
    slow(button, function () { writeExcel(); });
  }

  // The .xls an HTML table wearing Excel's namespaces, which every version of
  // Excel since 2000 opens and which needs no library.  A real .xlsx would; the
  // workbooks in export/workbook.py are where a real one comes from.
  function writeExcel() {
    var parts = ['<html xmlns:o="urn:schemas-microsoft-com:office:office" '
                 + 'xmlns:x="urn:schemas-microsoft-com:office:excel">'
                 + '<head><meta charset="utf-8"></head><body><table>'];
    var j, c, i, base, buffer = [], line;
    line = ["<tr>"];
    for (j = 0; j < shown.length; j++) {
      line.push("<th>" + esc(COLS[shown[j]].l) + "</th>");
    }
    parts.push(line.join("") + "</tr>");
    for (i = 0; i < nrows; i++) {
      base = filtered[i] * NCOLS;
      line = ["<tr>"];
      for (j = 0; j < shown.length; j++) {
        c = shown[j];
        line.push("<td>" + esc(plain(DICT[c][CODES[base + c]], c)) + "</td>");
      }
      buffer.push(line.join("") + "</tr>");
      if (buffer.length >= 5000) { parts.push(buffer.join("")); buffer = []; }
    }
    if (buffer.length) { parts.push(buffer.join("")); }
    parts.push("</table></body></html>");
    downloadBlob(parts, SOURCE + "_selection.xls",
                 "application/vnd.ms-excel;charset=utf-8;");
  }

  // ----------------------------------------------------------------- wiring

  function clearAll() {
    var c, i, boxes;
    for (c = 0; c < NCOLS; c++) {
      textF[c] = "";
      loF[c] = null;
      hiF[c] = null;
      tickF[c] = FACET_ALL;
    }
    query = "";
    document.getElementById("q").value = "";
    boxes = panel.querySelectorAll(".ftext, .flo, .fhi");
    for (i = 0; i < boxes.length; i++) { boxes[i].value = ""; }
    boxes = panel.querySelectorAll(".tick");
    for (i = 0; i < boxes.length; i++) { boxes[i].checked = true; }
    applyFilters();
  }

  var pending = null;
  function soon(fn) {
    if (pending) { clearTimeout(pending); }
    pending = setTimeout(function () { pending = null; fn(); }, 140);
  }

  // Slow work started by the reader, told in the status line and the cursor
  // before it runs: the message is set, and the work deferred two frames so
  // that it is painted (as BUSY does for a button).  A table smaller than
  // ANNOUNCE rows is quick enough to do at once.  Only the newest request
  // runs: every filter reads the whole state, so an older one would only
  // repeat work the newer one does anyway.
  var latest = 0;
  function working(label, work) {
    if (NROWS < ANNOUNCE || !window.requestAnimationFrame) { work(); return; }
    var mine = ++latest;
    status.textContent = label;
    grid.setAttribute("aria-busy", "true");
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        if (mine !== latest) { return; }
        try { work(); } finally { grid.removeAttribute("aria-busy"); }
      });
    });
  }
  function refilter() { working("Filtering\u2026", applyFilters); }

  function boot() {
    scroll = document.getElementById("scroll");
    body = document.getElementById("body");
    head = document.getElementById("head");
    panel = document.getElementById("panel");
    status = document.getElementById("status");
    grid = document.getElementById("grid");

    var c;
    for (c = 0; c < NCOLS; c++) {
      textF[c] = "";
      loF[c] = null;
      hiF[c] = null;
      tickF[c] = FACET_ALL;
      visible[c] = true;
      colW[c] = COLS[c].t === "num" ? 90 : (COLS[c].t === "link" ? 190 : 150);
    }
    buildPanel();
    recomputeShown();

    for (c = 0; c < NROWS; c++) { filtered[c] = c; }
    nrows = NROWS;
    document.getElementById("progress").hidden = true;
    scroll.hidden = false;
    drawnFrom = drawnTo = -1;
    render();
    setStatus();

    scroll.addEventListener("scroll", render, { passive: true });
    window.addEventListener("resize", function () {
      drawnFrom = drawnTo = -1;
      render();
    });

    document.getElementById("q").addEventListener("input", function (event) {
      var value = event.target.value;
      soon(function () { query = value.trim(); refilter(); });
    });
    document.getElementById("exact").addEventListener("click", function () {
      exact = !exact;
      this.className = exact ? "on" : "";
      refilter();
    });
    document.getElementById("filters-toggle").addEventListener("click",
        function () {
      panel.classList.toggle("on");
      this.className = panel.classList.contains("on") ? "on" : "";
    });
    document.getElementById("cols-toggle").addEventListener("click", function () {
      panel.classList.add("on");
      panel.scrollTop = 0;
    });
    document.getElementById("clear").addEventListener("click", clearAll);
    document.getElementById("csv").addEventListener("click", function () {
      buildCSV(this);
    });
    document.getElementById("xls").addEventListener("click", function () {
      buildExcel(this);
    });
    // The theme is the shared Light | Auto | Dark switch in the title bar
    // (htmlkit.HEAD_SCRIPT), the same control on every page of the export.

    panel.addEventListener("input", function (event) {
      var node = event.target, col = +node.getAttribute("data-col");
      if (node.classList.contains("ftext")) {
        soon(function () { textF[col] = node.value.trim(); refilter(); });
      } else if (node.classList.contains("flo")) {
        soon(function () { loF[col] = number(node.value); refilter(); });
      } else if (node.classList.contains("fhi")) {
        soon(function () { hiF[col] = number(node.value); refilter(); });
      }
    });
    panel.addEventListener("change", function (event) {
      var node = event.target, col = +node.getAttribute("data-col");
      if (node.classList.contains("tick")) {
        readTicks(col);
        refilter();
      } else if (node.classList.contains("vis")) {
        visible[col] = node.checked;
        recomputeShown();
      }
    });
    panel.addEventListener("click", function (event) {
      var node = event.target, col = +node.getAttribute("data-col"), i, boxes;
      if (node.classList.contains("tall") || node.classList.contains("tnone")) {
        var wanted = node.classList.contains("tall");
        boxes = panel.querySelectorAll('.tick[data-col="' + col + '"]');
        for (i = 0; i < boxes.length; i++) { boxes[i].checked = wanted; }
        readTicks(col);
        refilter();
      } else if (node.classList.contains("chart")) {
        drawChart(col);
      }
    });

    head.addEventListener("click", function (event) {
      if (event.target.classList.contains("grip")) { return; }
      var th = event.target.closest ? event.target.closest("th") : null;
      if (!th) { return; }
      var col = +th.getAttribute("data-col");
      if (col === sortCol) { sortDesc = !sortDesc; }
      else { sortCol = col; sortDesc = false; }
      working("Sorting\u2026", function () {
        doSort();
        buildHead();
        drawnFrom = drawnTo = -1;
        render();
        setStatus();
      });
    });
    head.addEventListener("dblclick", function (event) {
      if (!event.target.classList.contains("grip")) { return; }
      event.stopPropagation();
      autoFit(+event.target.getAttribute("data-col"));
    });

    var dragging = -1, startX = 0, startW = 0;
    head.addEventListener("mousedown", function (event) {
      if (!event.target.classList.contains("grip")) { return; }
      dragging = +event.target.getAttribute("data-col");
      startX = event.clientX;
      startW = colW[dragging];
      event.preventDefault();
    });
    document.addEventListener("mousemove", function (event) {
      if (dragging < 0) { return; }
      colW[dragging] = Math.max(40, Math.min(1200,
          startW + event.clientX - startX));
      var th = head.querySelector('th[data-col="' + dragging + '"]');
      if (th) { th.style.width = colW[dragging] + "px"; }
    });
    document.addEventListener("mouseup", function () { dragging = -1; });

    body.addEventListener("dblclick", function (event) {
      // A double-click on a link is a click on a link: the first one has
      // already opened it, and the card on top of that is not what was asked
      // for.  Matters now that a name can be a link and not only the last
      // column.
      if (event.target.closest && event.target.closest("a")) { return; }
      var tr = event.target.closest ? event.target.closest("tr") : null;
      if (!tr || tr.classList.contains("spacer")) { return; }
      showDetail(+tr.getAttribute("data-pos"));
    });

    document.getElementById("dprev").addEventListener("click", function () {
      showDetail(detailAt - 1);
    });
    document.getElementById("dnext").addEventListener("click", function () {
      showDetail(detailAt + 1);
    });
    document.getElementById("dcopy").addEventListener("click", copyDetail);
    document.getElementById("dclose").addEventListener("click", function () {
      document.getElementById("detail").close();
    });
    document.getElementById("cclose").addEventListener("click", function () {
      document.getElementById("chart").close();
    });
    document.getElementById("cdigits").addEventListener("change", drawYears);
    document.getElementById("canvas").addEventListener("mousemove",
      function (event) {
        if (!chartData || !chartData.lo) { return; }
        var year = yearAt(event);
        if (year === chartYear) { return; }
        chartYear = year;
        setYearReadout();
        drawYears();
      });
    document.getElementById("canvas").addEventListener("mouseleave",
      function () {
        if (!chartData || !chartData.lo || chartYear === null) { return; }
        chartYear = null;
        setYearReadout();
        drawYears();
      });
    document.getElementById("cpng").addEventListener("click", function () {
      var canvas = document.getElementById("canvas");
      canvas.toBlob(function (blob) {
        downloadBlob([blob],
            SOURCE + "_" + document.getElementById("ctitle").textContent
                            .replace(/\W+/g, "_").toLowerCase() + ".png",
            "image/png");
      });
    });

    document.addEventListener("keydown", function (event) {
      var dialog = document.getElementById("detail");
      if (dialog.open) {
        if (event.key === "ArrowLeft") { showDetail(detailAt - 1); }
        if (event.key === "ArrowRight") { showDetail(detailAt + 1); }
        return;
      }
      if (event.key === "/" && event.target.tagName !== "INPUT") {
        event.preventDefault();
        document.getElementById("q").focus();
      }
    });

    // Fold the dictionaries now rather than on the first keystroke.  The work
    // is the same either way -- a dictionary is folded once and kept -- but
    // done here it happens while the reader is looking at the table, and done
    // lazily it happens while they are waiting for their first search, which on
    // the rosters' thirty-one columns is a second and a half of nothing
    // visibly happening.  One column per turn, so the page stays answering.
    var warming = 0;
    (function warm() {
      if (warming >= NCOLS) { return; }
      foldedDict(warming++);
      setTimeout(warm, 0);
    }());

    // Exposed so that a test driving a real browser can assert on what the
    // filters left rather than on what the page happens to have drawn.
    window.BROWSER = {
      count: function () { return nrows; },
      total: NROWS,
      columns: COLS,
      value: function (position, col) { return raw(filtered[position], col); },
      search: function (text) { query = text; applyFilters(); return nrows; },
      filter: function (col, text) { textF[col] = text; applyFilters(); return nrows; },
      range: function (col, lo, hi) {
        loF[col] = lo; hiF[col] = hi; applyFilters(); return nrows;
      },
      sort: function (col, desc) {
        sortCol = col; sortDesc = !!desc; doSort(); buildHead();
        drawnFrom = drawnTo = -1; render(); setStatus(); return nrows;
      },
      clear: clearAll,
      fold: fold,
      exact: function (on) { exact = !!on; applyFilters(); return nrows; },
      distribution: distribution,
      yearCounts: yearCounts,
      chart: drawChart,
      csv: buildCSV
    };
    // A search box the browser restored on a reload holds text the rows were
    // never filtered by; read it, now and whenever the page is shown again.
    var restored = function () {
      var value = document.getElementById("q").value.trim();
      if (value !== query) { query = value; applyFilters(); }
    };
    restored();
    window.addEventListener("pageshow", restored);
    window.addEventListener("load", restored);
    document.documentElement.setAttribute("data-ready", "1");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { decode(boot); });
  } else {
    decode(boot);
  }
}());
