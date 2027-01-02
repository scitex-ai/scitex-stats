// SciTeX Statistics: separator estimation and quote-aware CSV parsing (pure).
// Classic script, loaded before app.js.

(function () {
  "use strict";

  // Separator estimation (operator 2026-10-23): the boxes and file drops
  // accept comma, space, tab, newline, semicolon, pipe — the in-line
  // delimiter is estimated from the input itself. No third-party sniffer
  // is vendored and Python's csv.Sniffer cannot apply: all paste/drop
  // parsing happens client-side before any server round-trip.
  // SPEC: candidates are tab, comma, semicolon, pipe (whitespace, including
  // newlines, always splits). The winner is the candidate with the highest
  // count outside quoted cells; ties resolve tab > comma > semicolon > pipe
  // (tab-first: columnar pastes are the most structured); with no candidate
  // present the text is whitespace-separated. A single dominant separator
  // wins, so pathological mixed-separator input keeps only its winner's
  // tokens. Returns the one-character delimiter, or "" for whitespace-only.
  function estimateSep(sampled) {
    var text = String(sampled || "");
    var counts = { "\t": 0, ",": 0, ";": 0, "|": 0 };
    var i;
    var quoted = false;
    for (i = 0; i < text.length; i++) {
      if (text[i] === '"') quoted = !quoted;
      else if (!quoted && Object.prototype.hasOwnProperty.call(counts, text[i])) counts[text[i]]++;
    }
    var order = ["\t", ",", ";", "|"];
    var best = "";
    var bestCount = 0;
    for (i = 0; i < order.length; i++) {
      if (counts[order[i]] > bestCount) { best = order[i]; bestCount = counts[order[i]]; }
    }
    return best;
  }

  // Compare quote-aware record widths before choosing a file separator.
  // Structured tabs retain their documented priority; ambiguous punctuation
  // waits for an explicit choice. The manual number-box parser is unchanged.
  function fileRecords(text) {
    var raw = String(text || "").replace(/^\uFEFF/, "");
    // Older tables can mix bare CR and LF after append. Preserve CR in quoted cells.
    if (/\r(?!\n)/.test(raw)) {
      raw = raw.replace(/(^|[,\t;| \r\n])("(?:[^"]|"")*")|\r(?!\n)/g, function (_, boundary, quoted) {
        if (quoted === undefined) return "\n";
        return (boundary === "\r" ? "\n" : boundary) + quoted;
      });
    }
    return raw.split(/\r?\n/);
  }

  function csvLines(text) {
    return fileRecords(text).filter(function (line) { return line.trim(); });
  }

  function inspectFileSep(lines) {
    var candidates = ["\t", ",", ";", "|"].map(function (sep) {
      var counts = Object.create(null);
      lines.forEach(function (line) {
        var width = splitLine(line, sep).length;
        if (width > 1) counts[width] = (counts[width] || 0) + 1;
      });
      return { sep: sep, score: Math.max.apply(null, [0].concat(Object.keys(counts).map(function (width) { return counts[width]; }))) };
    }).filter(function (candidate) { return candidate.score > 0; });
    var best = candidates.reduce(function (score, candidate) { return Math.max(score, candidate.score); }, 0);
    var winners = candidates.filter(function (candidate) { return candidate.score === best; });
    if (winners.length) return { sep: winners[0].sep, ambiguous: winners.length > 1 && winners[0].sep !== "\t", alternatives: winners.length > 1, candidates: winners.map(function (candidate) { return candidate.sep; }), fewRows: lines.length < 2, inconsistent: best < lines.length };
    var widths = lines.map(function (line) { return splitLine(line, " ").length; });
    if (widths.length && widths[0] > 1 && widths.every(function (width) { return width === widths[0]; })) return { sep: " ", fewRows: lines.length < 2 };
    return { sep: ",", singleColumn: true, fewRows: lines.length < 2 };
  }

  function splitLine(line, sep) {
    var cells = [];
    var cell = "";
    var quoted = false;
    var closed = false;
    var text = sep === " " ? String(line).trim() : String(line);
    for (var i = 0; i < text.length; i++) {
      var char = text[i];
      if (char === '"') {
        if (quoted && text[i + 1] === '"') { cell += '"'; i++; }
        else if (quoted) { quoted = false; closed = true; }
        else if (!closed && cell === "") quoted = true;
        else cell += char; // A quote inside an unquoted cell is literal.
      } else if ((sep === " " ? /\s/.test(char) : char === sep) && !quoted) {
        cells.push(cell); cell = ""; closed = false;
        if (sep === " ") while (i + 1 < text.length && /\s/.test(text[i + 1])) i++;
      } else {
        // Junk after a closing quote must not turn e.g. "1"2 into 12.
        if (closed && !/\s/.test(char)) { cell += '"'; closed = false; }
        cell += char;
      }
    }
    if (quoted) cell = '"' + cell; // Preserve invalid unterminated input.
    cells.push(cell);
    return cells;
  }

  var _SEP_ESCAPED = { "\t": "\\t", ",": ",", ";": ";", "|": "\\|" };

  function splitPattern(sep) {
    // Whitespace always splits; the estimated in-line delimiter joins it.
    return sep ? new RegExp("[\\s" + _SEP_ESCAPED[sep] + "]+") : /[\s]+/;
  }

  function parseNumbers(text) {
    var raw = String(text || "");
    return raw
      .split(splitPattern(estimateSep(raw)))
      .filter(Boolean)
      .map(Number)
      .filter(function (n) { return Number.isFinite(n); });
  }

  // What parseNumbers leaves out of a box: the words that are no number, and
  // whether a place in the row of values is lost (a word such as NA between the
  // numbers, two separators with nothing between them, a blank line in a column
  // of single values). A label before the first number loses no place.
  function leftOut(text) {
    var raw = String(text || "");
    var sep = estimateSep(raw);
    var tokens = raw.split(splitPattern(sep)).filter(Boolean);
    var isWord = function (token) { return !Number.isFinite(Number(token)); };
    var words = tokens.filter(isWord);
    var label = 0;
    while (label < tokens.length && isWord(tokens[label])) label++;
    if (tokens.slice(0, label).some(function (token) { return /^([-+]?(nan|inf|infinity)|null|none|n\/?a|[-–—.?*#]+|欠損|無回答|不明)$/i.test(token); })) label = 0;
    var gap = words.length > label;
    if (sep) {
      var one = "\\" + sep;
      if (sep === "\t") one = "\\t";
      gap = gap || new RegExp(one + " *" + one).test(raw);
    }
    var lines = raw.replace(/\s+$/, "").split(/\r?\n/);
    var filled = lines.filter(function (line) { return line.trim(); });
    if (filled.length > 1 && filled.length < lines.length && filled.every(function (line) { return !/\S[\s,;|]+\S/.test(line.trim()); })) gap = true;
    return { words: words, gap: gap };
  }

  // The first number of a box that its commas take apart: every word is a plain
  // number or one with thousands commas (1,234), or all have a decimal comma
  // (1,5). It is only said, not repaired: 100,200,300 may be three values too.
  function takenApart(text) {
    var words = String(text || "").trim().split(/\s+/);
    if (words.length < 2 || estimateSep(text) !== ",") return null;
    var grouped = /^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$/;
    var plain = /^[-+]?\d+(\.\d+)?$/;
    var decimal = /^[-+]?\d+,\d+$/;
    if (!words.every(function (word) { return grouped.test(word) || plain.test(word); }) &&
        !words.every(function (word) { return decimal.test(word); })) return null;
    var word = words.filter(function (one) { return one.indexOf(",") >= 0; })[0];
    return { word: word, values: word.split(",").length };
  }

  // Recognize only an unambiguous label row; numeric-looking/missing markers
  // never grant alignment. Letters of every script count, and units in brackets
  // (引張強さ (MPa)). Unsupported header syntax remains uncertain.
  function isHeaderRow(cells) {
    return cells.every(function (cell) {
      cell = String(cell).trim();
      return /^[\p{L}_][\p{L}\p{M}\p{N}_ .,:()\[\]\/%°·²³-]*$/u.test(cell) && !/^(nan|inf|infinity|null|none|na)$/i.test(cell);
    });
  }

  function csvRowIntegrity(text, sep, cols) {
    var lines = fileRecords(text);
    if (lines[lines.length - 1] === "") lines.pop(); // ordinary terminal newline
    var rows = lines.map(function (line) { return splitLine(line, sep); });
    var header = rows.length > 1 && rows[0].length === cols && isHeaderRow(rows[0]);
    if (header) rows.shift();
    var aligned = rows.length > 0 && rows.every(function (row) {
      return row.length === cols && row.every(function (cell) {
        cell = String(cell).trim();
        return cell !== "" && Number.isFinite(Number(cell));
      });
    });
    return {
      status: aligned ? "aligned" : "uncertain",
      reason: aligned ? "complete-numeric-source-rows" : "missing-or-invalid-source-rows",
      source: "csv",
    };
  }

  window.stxStatsCsv = { estimateSep: estimateSep, csvLines: csvLines, inspectFileSep: inspectFileSep, splitLine: splitLine, splitPattern: splitPattern, parseNumbers: parseNumbers, leftOut: leftOut, takenApart: takenApart, isHeaderRow: isHeaderRow, csvRowIntegrity: csvRowIntegrity };
})();
