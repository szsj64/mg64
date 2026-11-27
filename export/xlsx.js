/* A real .xlsx and a CSV, written in the browser (export/xlsx.js).
 *
 * A store-only ZIP of SpreadsheetML parts with inline strings, a bold frozen
 * header row and column widths.  No library and no network: the pages open
 * from a USB stick.  Shared by every exported page that exports rows.
 *
 *   JRL_XLSX.build([{name, head, rows}])  -> Blob (.xlsx)
 *   JRL_XLSX.csv(head, rows)              -> string (UTF-8 BOM, CRLF)
 *   JRL_XLSX.download(blob, filename)
 */
(function () {
  "use strict";
  // A real .xlsx, written here: a store-only ZIP of SpreadsheetML parts with
  // inline strings.  No library and no network, so it works from a USB stick.
  var CRC = (function () {
    var table = new Int32Array(256);
    for (var n = 0; n < 256; n++) {
      var c = n;
      for (var k = 0; k < 8; k++) { c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; }
      table[n] = c;
    }
    return table;
  })();
  var crc32 = function (bytes) {
    var c = -1;
    for (var i = 0; i < bytes.length; i++) { c = CRC[(c ^ bytes[i]) & 255] ^ (c >>> 8); }
    return (c ^ -1) >>> 0;
  };
  var zip = function (files) {
    var enc = new TextEncoder(), chunks = [], central = [], offset = 0;
    var u16 = function (v) { return [v & 255, (v >>> 8) & 255]; };
    var u32 = function (v) { return [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, (v >>> 24) & 255]; };
    files.forEach(function (f) {
      var name = enc.encode(f.name), data = enc.encode(f.text), crc = crc32(data);
      // version 20, UTF-8 names (bit 11), stored, 1980-01-01 00:00
      var common = [].concat(u16(20), u16(0x0800), u16(0), u16(0), u16(33),
                             u32(crc), u32(data.length), u32(data.length),
                             u16(name.length), u16(0));
      var local = new Uint8Array([0x50, 0x4b, 0x03, 0x04].concat(common));
      chunks.push(local, name, data);
      central.push(new Uint8Array([0x50, 0x4b, 0x01, 0x02].concat(u16(20), common,
        u16(0), u16(0), u16(0), u32(0), u32(offset))), name);
      offset += local.length + name.length + data.length;
    });
    var size = central.reduce(function (n, c) { return n + c.length; }, 0);
    var end = new Uint8Array([0x50, 0x4b, 0x05, 0x06].concat(u16(0), u16(0),
      u16(files.length), u16(files.length), u32(size), u32(offset), u16(0)));
    return new Blob(chunks.concat(central, [end]),
      { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  };
  var xmlText = function (s) {
    return String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f￾￿]/g, "")
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  };
  var colName = function (i) {
    var s = "";
    for (i += 1; i > 0; i = Math.floor((i - 1) / 26)) {
      s = String.fromCharCode(65 + (i - 1) % 26) + s;
    }
    return s;
  };
  var sheetXml = function (head, rows) {
    var widths = head.map(function (h) { return Math.min(60, Math.max(8, h.length + 2)); });
    rows.slice(0, 200).forEach(function (r) {
      r.forEach(function (v, i) { widths[i] = Math.min(60, Math.max(widths[i], String(v).length + 1)); });
    });
    var out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
      + '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
      // The used range, which a reader that streams the file (openpyxl's
      // read-only mode, some importers) takes the size of the sheet from.
      + '<dimension ref="A1:' + colName(Math.max(0, head.length - 1)) + (rows.length + 1) + '"/>'
      + '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
      + 'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'
      + widths.map(function (w, i) {
          return '<col min="' + (i + 1) + '" max="' + (i + 1) + '" width="' + w + '" customWidth="1"/>';
        }).join("") + "</cols><sheetData>"];
    var line = function (values, n, style) {
      var cells = "";
      for (var i = 0; i < values.length; i++) {
        var v = String(values[i]);
        if (v === "") { continue; }
        var ref = colName(i) + n;
        if (!style && /^-?\d{1,15}(\.\d+)?$/.test(v) && !/^0\d/.test(v)) {
          cells += '<c r="' + ref + '"><v>' + v + "</v></c>";
        } else {
          if (v.length > 32767) { v = v.slice(0, 32767); }
          cells += '<c r="' + ref + '" t="inlineStr"' + (style ? ' s="1"' : "")
                 + '><is><t xml:space="preserve">' + xmlText(v) + "</t></is></c>";
        }
      }
      return '<row r="' + n + '">' + cells + "</row>";
    };
    out.push(line(head, 1, true));
    for (var r = 0; r < rows.length; r++) { out.push(line(rows[r], r + 2, false)); }
    out.push("</sheetData></worksheet>");
    return out.join("");
  };
  var build = function (input) {
    var sheets = input.map(function (s) {
      return { name: s.name, xml: sheetXml(s.head, s.rows) };
    });
    if (!sheets.length) { sheets.push({ name: "rows", xml: sheetXml([], []) }); }
    var used = {};
    sheets.forEach(function (s, i) {
      var n = s.name.replace(/[\[\]:*?\/\\]/g, " ").slice(0, 28).trim() || ("sheet " + (i + 1));
      while (used[n.toLowerCase()]) { n = n.slice(0, 26) + " " + (i + 1); }
      used[n.toLowerCase()] = true;
      s.name = n;
    });
    var ns = 'xmlns="http://schemas.openxmlformats.org/';
    var files = [
      { name: "[Content_Types].xml", text: '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + '<Types ' + ns + 'package/2006/content-types">'
        + '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        + '<Default Extension="xml" ContentType="application/xml"/>'
        + '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        + '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + sheets.map(function (s, i) {
            return '<Override PartName="/xl/worksheets/sheet' + (i + 1)
                 + '.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>';
          }).join("") + "</Types>" },
      { name: "_rels/.rels", text: '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + '<Relationships ' + ns + 'package/2006/relationships">'
        + '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        + "</Relationships>" },
      { name: "xl/workbook.xml", text: '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + '<workbook ' + ns + 'spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
        + sheets.map(function (s, i) {
            return '<sheet name="' + xmlText(s.name) + '" sheetId="' + (i + 1) + '" r:id="rId' + (i + 1) + '"/>';
          }).join("") + "</sheets></workbook>" },
      { name: "xl/_rels/workbook.xml.rels", text: '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + '<Relationships ' + ns + 'package/2006/relationships">'
        + sheets.map(function (s, i) {
            return '<Relationship Id="rId' + (i + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet' + (i + 1) + '.xml"/>';
          }).join("")
        + '<Relationship Id="rId' + (sheets.length + 1) + '" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        + "</Relationships>" },
      { name: "xl/styles.xml", text: '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + '<styleSheet ' + ns + 'spreadsheetml/2006/main">'
        + '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        + '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        + '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        + '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        + '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        + '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
        + '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        + "</styleSheet>" }
    ];
    sheets.forEach(function (s, i) {
      files.push({ name: "xl/worksheets/sheet" + (i + 1) + ".xml", text: s.xml });
    });
    return zip(files);
  };
  var download = function (blob, name) {
    var a = document.createElement("a");
    var url = URL.createObjectURL(blob);
    a.href = url; a.download = name; a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    window.setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 4000);
  };

  var csv = function (head, rows) {
    var cell = function (s) {
      s = String(s === undefined || s === null ? "" : s);
      return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    var lines = [head.map(cell).join(",")];
    rows.forEach(function (values) { lines.push(values.map(cell).join(",")); });
    return "\ufeff" + lines.join("\r\n") + "\r\n";
  };
  window.JRL_XLSX = { build: build, csv: csv, download: download };
})();
