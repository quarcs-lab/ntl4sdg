/* NTL4SDG: a small syntax highlighter for the page's own Python, R, Stata and BibTeX snippets.
   It splits the raw text into tokens and escapes each one, so the text can never become markup.
   Token classes: c comment, s string, n number, k keyword, f function or command, m Stata macro, o operator. */
var N4SCode = (function () {
  'use strict';
  const set = s => new Set(s.split(/\s+/).filter(Boolean));
  const KW = {
    py: set('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'),
    r: set('if else repeat while function for in next break TRUE FALSE NULL Inf NaN NA return'),
    stata: set('local global foreach forvalues in of if else while quietly noisily capture by bysort mata end void real scalar string matrix vector colvector rowvector')
  };
  const esc = s => s.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // each rule: [token class or a function returning tokens, regex anchored with y (sticky)]
  const NUM = /(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[Li]?/y;
  const RULES = {
    py: [
      ['c', /#[^\n]*/y],
      ['s', /[rRbBfFuU]{0,2}(?:"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')/y],
      ['n', NUM],
      ['w', /[A-Za-z_]\w*/y],
      ['o', /[-+*/%=<>!&|^~@]+/y]
    ],
    r: [
      ['c', /#[^\n]*/y],
      ['s', /"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/y],
      ['n', NUM],
      ['w', /[A-Za-z.][\w.]*/y],
      ['o', /<-|->|%[^%\n]*%|[-+*/^=<>!&|~$@:]+/y]
    ],
    stata: [
      ['c', /\/\/[^\n]*|\/\*[\s\S]*?\*\//y],
      ['c*', /\*[^\n]*/y],                    // a comment only when the line starts with *
      ['sq', /`"[\s\S]*?"'|"(?:[^"\n])*"/y],  // strings, with macros inside picked out
      ['m', /`[^'\n]*'|\$\w+/y],
      ['n', NUM],
      ['w', /[A-Za-z_]\w*/y],
      ['o', /:\*|:\^|:\/|:<|:>|[-+*/^=<>!&|~':]+/y]
    ],
    bib: [
      ['k', /@\w+/y],
      ['bs', /\{/y],
      ['n', /\d+/y],
      ['w', /[A-Za-z_][\w-]*/y],
      ['o', /=/y]
    ]
  };
  const PYFN = set('print len range zip map list dict set tuple int float str abs min max sum round sorted enumerate open');

  function tokens(code, lang) {
    const rules = RULES[lang] || [], out = []; let i = 0, plain = '';
    const push = (t, s) => { if (!s) return; if (!t) { plain += s; return; } if (plain) { out.push(['', plain]); plain = ''; } out.push([t, s]); };
    const lineStart = p => { let j = p - 1; while (j >= 0 && (code[j] === ' ' || code[j] === '\t')) j--; return j < 0 || code[j] === '\n'; };
    const wordAt = p => { let j = p - 1; while (j >= 0 && /[ \t]/.test(code[j])) j--; let e = j + 1; while (j >= 0 && /\w/.test(code[j])) j--; return code.slice(j + 1, e); };
    while (i < code.length) {
      let hit = false;
      for (const [t, re] of rules) {
        re.lastIndex = i; const m = re.exec(code); if (!m || !m[0]) continue;
        const s = m[0];
        if (t === 'c*') { if (!lineStart(i)) continue; push('c', s); }
        else if (t === 'sq') { // a Stata string: macros inside stay macros
          let last = 0; s.replace(/`[^'\n]*'|\$\w+/g, (mm, at) => { push('s', s.slice(last, at)); push('m', mm); last = at + mm.length; return mm; });
          push('s', s.slice(last));
        } else if (t === 'bs') { // a BibTeX value in braces, nested braces included
          let d = 0, j = i; for (; j < code.length; j++) { if (code[j] === '{') d++; else if (code[j] === '}') { d--; if (!d) { j++; break; } } }
          const v = code.slice(i, j), prev = code.slice(0, i).trimEnd();
          if (prev.endsWith('=')) push('s', v); else push('', '{');
          i += prev.endsWith('=') ? v.length : 1; hit = true; break;
        } else if (t === 'w') {
          const next = code.slice(i + s.length).match(/^\s*(\S)/), call = next && next[1] === '(';
          if (lang === 'bib') { push(next && next[1] === '=' ? 'f' : '', s); }
          else if (KW[lang] && KW[lang].has(s)) push('k', s);
          else if (lang === 'stata' && (lineStart(i) || ['quietly', 'noisily', 'capture', ':'].includes(wordAt(i)) || code[i - 2] === '|' && code[i - 3] === '|')) push('f', s);
          else if (call || (lang === 'py' && PYFN.has(s))) push('f', s);
          else push('', s);
        } else push(t, s);
        i += s.length; hit = true; break;
      }
      if (!hit) { push('', code[i]); i++; }
    }
    if (plain) out.push(['', plain]);
    return out;
  }

  // HTML, one <span class="l"> per line; a token that crosses lines is closed and reopened
  function lines(code, lang) {
    const out = []; let cur = '';
    for (const [t, s] of tokens(code.replace(/\n$/, ''), lang)) {
      const parts = s.split('\n');
      parts.forEach((p, k) => {
        if (k) { out.push(cur); cur = ''; }
        if (p) cur += t ? `<span class="t-${t}">${esc(p)}</span>` : esc(p);
      });
    }
    out.push(cur);
    return out;
  }
  function html(code, lang, o) {
    o = o || {};
    const ls = lines(code, lang);
    return `<pre class="n4s-pre${o.numbers === false ? ' nonum' : ''}" data-lang="${esc(lang)}"><code>${ls.map(l => `<span class="l">${l || ' '}\n</span>`).join('')}</code></pre>`;
  }
  return { tokens, lines, html };
})();
if (typeof module !== 'undefined') module.exports = N4SCode;
