/* Learn by Practice: interactive practice sets. No dependencies. All text is inserted with textContent. */
(function () {
  'use strict';

  var LETTERS = ['A', 'B', 'C', 'D'];
  var LEVELS = ['Easy', 'Medium', 'Hard'];
  var KEYWORDS = ('alignas alignof auto bool break case catch char char8_t char16_t char32_t class const constexpr consteval constinit ' +
    'const_cast continue decltype default delete do double dynamic_cast else enum explicit export extern false final float for ' +
    'friend goto if inline int long mutable namespace new noexcept nullptr operator override private protected public ' +
    'reinterpret_cast return short signed sizeof static static_assert static_cast struct switch template this thread_local ' +
    'throw true try typedef typeid typename union unsigned using virtual void volatile wchar_t while').split(' ');
  var KW = {};
  KEYWORDS.forEach(function (k) { KW[k] = true; });

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text !== undefined && text !== null) { e.textContent = text; }
    return e;
  }

  function button(cls, text, onClick) {
    var b = el('button', cls, text);
    b.type = 'button';
    b.addEventListener('click', onClick);
    return b;
  }

  /* Light, safe C++ highlighting: tokens become text nodes inside spans. */
  function highlight(code, target) {
    var re = /(\/\/[^\n]*|\/\*[\s\S]*?\*\/)|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(^[ \t]*#[^\n]*)|\b(0[xX][0-9a-fA-F']+[uUlL]*|\d[\d.']*(?:[eE][+-]?\d+)?[uUlLfF]*)\b|\b([A-Za-z_]\w*)\b/gm;
    var last = 0, m;
    function plain(s) { if (s) { target.appendChild(document.createTextNode(s)); } }
    while ((m = re.exec(code)) !== null) {
      if (m[5] && !KW[m[5]]) { continue; }
      plain(code.slice(last, m.index));
      var cls = m[1] ? 'tftp-tok-c' : m[2] ? 'tftp-tok-s' : m[3] ? 'tftp-tok-p' : m[4] ? 'tftp-tok-n' : 'tftp-tok-k';
      target.appendChild(el('span', cls, m[0]));
      last = re.lastIndex;
    }
    plain(code.slice(last));
  }

  function Store(slug) {
    var key = 'tftp:v1:' + slug;
    var data = { answers: {}, pos: 0 };
    try {
      var raw = window.localStorage.getItem(key);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed.answers === 'object') { data = parsed; }
      }
    } catch (e) { /* storage unavailable or corrupt: start fresh */ }
    return {
      data: data,
      save: function () { try { window.localStorage.setItem(key, JSON.stringify(data)); } catch (e) { /* ignore */ } },
      clear: function () { data.answers = {}; data.pos = 0; try { window.localStorage.removeItem(key); } catch (e) { /* ignore */ } }
    };
  }

  function App(root, config) {
    this.root = root;
    this.cfg = config;
    this.all = config.questions;
    this.byId = {};
    var self = this;
    this.all.forEach(function (q) { self.byId[q.id] = q; });
    this.store = Store(config.topic.slug);
    // Free preview of a subscriber-only topic: a few questions, then the subscribe panel.
    this.preview = config.preview && config.preview.total > this.all.length ? config.preview : null;
    this.gateNode = this.preview ? root.querySelector('[data-tftp-gate]') : null;
    // Forget answers to questions that no longer exist.
    Object.keys(this.store.data.answers).forEach(function (id) { if (!self.byId[id]) { delete self.store.data.answers[id]; } });
    this.level = 'All';
    this.section = '';
    this.only = null;          // when retrying: the set of question IDs to show
    this.view = 'question';
    this.busy = false;
    this.selected = {};        // question ID -> letter chosen but not yet checked (kept in memory only)
    this.list = [];
    this.index = 0;
    this.body = el('div', 'tftp-body');
    root.appendChild(this.body);
    this.applyFilter(true);
    // A visitor returning after all the free questions goes straight to the subscribe panel.
    if (this.preview && this.counts().answered === this.all.length) { this.view = 'gate'; }
    this.render();
    document.addEventListener('keydown', function (e) { self.onKey(e); });
  }

  App.prototype.answers = function () { return this.store.data.answers; };

  App.prototype.applyFilter = function (restore) {
    var self = this;
    this.list = this.all.filter(function (q) {
      if (self.only && !self.only[q.id]) { return false; }
      if (self.level !== 'All' && q.difficulty !== self.level) { return false; }
      if (self.section && q.section !== self.section) { return false; }
      return true;
    });
    if (restore && !this.preview) {
      var pos = this.store.data.pos | 0;
      this.index = pos >= 0 && pos < this.list.length ? pos : 0;
    } else {
      // Start at the first unanswered question in the new selection.
      var ans = this.answers();
      this.index = 0;
      for (var i = 0; i < this.list.length; i++) { if (!ans[this.list[i].id]) { this.index = i; break; } }
    }
  };

  App.prototype.counts = function (filterFn) {
    var c = { total: 0, answered: 0, correct: 0 }, ans = this.answers();
    this.all.forEach(function (q) {
      if (filterFn && !filterFn(q)) { return; }
      c.total++;
      if (ans[q.id]) { c.answered++; if (ans[q.id].correct) { c.correct++; } }
    });
    return c;
  };

  App.prototype.render = function () {
    var focusSel = this.pendingFocus;
    this.pendingFocus = null;
    this.body.textContent = '';
    if (this.view !== 'gate') { this.gateReason = null; }
    this.body.appendChild(this.renderToolbar());
    if (this.view === 'summary') {
      this.body.appendChild(this.renderSummary());
    } else if (this.view === 'gate') {
      this.body.appendChild(this.renderGate());
    } else if (!this.list.length) {
      var empty = el('div', 'tftp-card-q');
      empty.appendChild(el('p', null, 'No questions match this filter.'));
      this.body.appendChild(empty);
    } else {
      this.body.appendChild(this.renderQuestion());
      // Once every free question is answered, the subscribe panel appears under the question by itself.
      if (this.previewDone()) {
        var inline = el('div', 'tftp-card-q tftp-gate-view tftp-gate-inline');
        inline.appendChild(this.showGateNode());
        this.body.appendChild(inline);
      }
    }
    if (this.gateNode && !this.gateNode.hidden) {
      var app = this;
      this.checkGateForm();
      // Check again after the page's own scripts and styles have settled.
      window.setTimeout(function () { app.checkGateForm(); }, 800);
    }
    if (focusSel) {
      var f = this.body.querySelector(focusSel);
      if (f) { f.focus({ preventScroll: true }); }
    }
  };

  App.prototype.renderToolbar = function () {
    var self = this, bar = el('div', 'tftp-toolbar');
    if (this.preview) {
      var note = el('div', 'tftp-preview-note');
      note.appendChild(el('span', null, 'Free preview: ' + this.all.length + ' of ' + this.preview.total +
        ' questions. Subscribe for free to unlock the rest.'));
      if (this.view !== 'gate' && !this.previewDone()) {
        note.appendChild(button('tftp-btn tftp-primary tftp-preview-cta', 'Subscribe', function () { self.showGate(); }));
      }
      bar.appendChild(note);
      // The section list is shown, but choosing a section is for subscribers: it opens the subscribe panel.
      var names = this.preview.sections || [];
      if (names.length > 1 && this.gateNode) {
        var lock = el('select', 'tftp-select');
        lock.setAttribute('aria-label', 'Section');
        var all = el('option', null, 'All sections'); all.value = ''; lock.appendChild(all);
        names.forEach(function (s) { var opt = el('option', null, s); opt.value = s; lock.appendChild(opt); });
        lock.value = '';
        lock.addEventListener('change', function () {
          if (lock.value) { self.showGate('filter'); }
        });
        bar.appendChild(lock);
      }
      bar.appendChild(this.renderProgress());
      return bar;
    }
    var chips = el('div', 'tftp-chips');
    chips.setAttribute('role', 'group');
    chips.setAttribute('aria-label', 'Difficulty');
    ['All'].concat(LEVELS).forEach(function (lvl) {
      var n = lvl === 'All' ? self.all.length : self.all.filter(function (q) { return q.difficulty === lvl; }).length;
      if (lvl !== 'All' && !n) { return; }
      var c = button('tftp-chip', lvl, function () {
        self.level = lvl; self.only = null; self.view = 'question'; self.applyFilter(false); self.persist(); self.render();
      });
      c.setAttribute('aria-pressed', String(self.level === lvl && !self.only));
      c.appendChild(el('span', 'tftp-n', String(n)));
      chips.appendChild(c);
    });
    if (this.only) {
      var r = button('tftp-chip', 'Retrying incorrect', function () {});
      r.setAttribute('aria-pressed', 'true');
      chips.appendChild(r);
    }
    bar.appendChild(chips);

    var sections = [];
    this.all.forEach(function (q) { if (q.section && sections.indexOf(q.section) < 0) { sections.push(q.section); } });
    if (sections.length > 1) {
      var sel = el('select', 'tftp-select');
      sel.setAttribute('aria-label', 'Section');
      var o = el('option', null, 'All sections'); o.value = ''; sel.appendChild(o);
      sections.forEach(function (s) { var opt = el('option', null, s); opt.value = s; sel.appendChild(opt); });
      sel.value = this.section;
      sel.addEventListener('change', function () {
        self.section = sel.value; self.view = 'question'; self.applyFilter(false); self.persist(); self.render();
      });
      bar.appendChild(sel);
    }
    bar.appendChild(this.renderProgress());
    return bar;
  };

  App.prototype.renderProgress = function () {
    var c = this.counts();
    var prog = el('div', 'tftp-progress');
    var label = el('div', 'tftp-progress-label');
    label.appendChild(el('span', null, 'Answered ' + c.answered + ' of ' + c.total));
    label.appendChild(el('span', null, c.correct + ' correct'));
    prog.appendChild(label);
    var track = el('div', 'tftp-bar');
    track.setAttribute('role', 'progressbar');
    track.setAttribute('aria-valuemin', '0');
    track.setAttribute('aria-valuemax', String(c.total));
    track.setAttribute('aria-valuenow', String(c.answered));
    track.setAttribute('aria-label', 'Questions answered');
    var ok = el('span', 'tftp-bar-ok'), bad = el('span', 'tftp-bar-bad');
    ok.style.width = (c.total ? 100 * c.correct / c.total : 0) + '%';
    bad.style.width = (c.total ? 100 * (c.answered - c.correct) / c.total : 0) + '%';
    track.appendChild(ok); track.appendChild(bad);
    prog.appendChild(track);
    return prog;
  };

  /* The subscribe panel shown after the free questions. The panel itself comes from the page (Jetpack's form). */
  App.prototype.renderGate = function () {
    var self = this, box = el('div', 'tftp-card-q tftp-gate-view');
    if (this.gateNode) {
      box.appendChild(this.showGateNode());
    }
    var nav = el('div', 'tftp-nav'), g = el('div', 'tftp-nav-group');
    g.appendChild(button('tftp-btn', 'Back to the free questions', function () {
      self.view = 'question'; self.pendingFocus = '.tftp-option'; self.render();
    }));
    g.appendChild(button('tftp-btn', 'Your results', function () { self.showSummary(); }));
    nav.appendChild(g);
    box.appendChild(nav);
    return box;
  };

  App.prototype.previewDone = function () {
    return !!(this.preview && this.gateNode && !this.only && this.counts().answered === this.all.length);
  };

  /* The panel says "you have finished" only when the free questions really are finished. */
  App.prototype.showGateNode = function () {
    var done = this.gateReason === 'filter' ? 'filter' : this.previewDone() ? 'done' : 'early';
    Array.prototype.forEach.call(this.gateNode.querySelectorAll('[data-done][data-early]'), function (e) {
      e.textContent = e.getAttribute('data-' + done) || e.getAttribute('data-early');
    });
    this.gateNode.hidden = false;
    return this.gateNode;
  };

  /* If the browser does not display Jetpack's form (a content blocker, a script
     error), show the plain subscribe and login links instead, so the panel is
     never left without a way to subscribe. Runs once the panel is on screen. */
  App.prototype.checkGateForm = function () {
    var g = this.gateNode, fb = g && g.querySelector('[data-tftp-gate-fallback]');
    if (!fb || g.hidden || !g.isConnected) { return; }
    var form = g.querySelector('.tftp-gate-form form'), input = form && form.querySelector('input[type="email"]');
    var shown = function (e) {
      if (!e || !e.getClientRects().length) { return false; }
      var c = window.getComputedStyle(e);
      return c.display !== 'none' && c.visibility !== 'hidden' && parseFloat(c.opacity || '1') > 0.1 && e.offsetHeight > 10;
    };
    fb.hidden = shown(form) && shown(input);
  };

  App.prototype.showGate = function (reason) {
    this.gateReason = reason || null;
    this.view = 'gate';
    this.render();
    this.scrollIntoView();
  };

  App.prototype.renderQuestion = function () {
    var self = this, q = this.list[this.index], a = this.answers()[q.id];
    var card = el('div', 'tftp-card-q');
    card.setAttribute('role', 'group');
    card.setAttribute('aria-label', 'Question ' + (this.index + 1) + ' of ' + this.list.length);

    var head = el('div', 'tftp-qhead');
    head.appendChild(el('span', 'tftp-qnum', 'Question ' + (this.index + 1) + ' of ' + this.list.length));
    head.appendChild(el('span', 'tftp-pill tftp-' + q.difficulty.toLowerCase(), q.difficulty));
    if (q.section) { head.appendChild(el('span', 'tftp-tag', q.section)); }
    if (q.standard) { head.appendChild(el('span', 'tftp-std', q.standard)); }
    card.appendChild(head);

    card.appendChild(el('p', 'tftp-prompt', q.prompt));
    if (q.code) {
      var pre = el('pre', 'tftp-code'), code = el('code');
      pre.setAttribute('tabindex', '0');
      pre.setAttribute('aria-label', 'Code');
      highlight(q.code, code);
      pre.appendChild(code);
      card.appendChild(pre);
    }

    var ol = el('ol', 'tftp-options');
    q.options.forEach(function (text, i) {
      var letter = LETTERS[i], li = el('li');
      var b = button('tftp-option', null, function () { self.select(q, letter); });
      b.setAttribute('data-letter', letter);
      if (!a) {
        b.setAttribute('aria-pressed', String(self.selected[q.id] === letter));
        if (self.selected[q.id] === letter) { b.classList.add('is-selected'); }
      }
      b.appendChild(el('span', 'tftp-letter', letter));
      b.appendChild(el('span', 'tftp-otext', text));
      if (a) {
        b.disabled = true;
        if (letter === a.key) { b.classList.add('is-correct'); b.setAttribute('aria-label', letter + ': ' + text + ' (correct answer)'); }
        else if (letter === a.choice) { b.classList.add('is-wrong'); b.setAttribute('aria-label', letter + ': ' + text + ' (your answer, incorrect)'); }
        else { b.classList.add('is-dim'); }
      }
      li.appendChild(b);
      ol.appendChild(li);
    });
    card.appendChild(ol);

    var live = el('div');
    live.setAttribute('aria-live', 'polite');
    if (a) {
      var fb = el('div', 'tftp-feedback ' + (a.correct ? 'is-correct' : 'is-wrong'));
      fb.setAttribute('tabindex', '-1');
      fb.appendChild(el('p', 'tftp-verdict', a.correct ? 'Correct.' : 'Not quite: the answer is ' + a.key + '.'));
      fb.appendChild(el('p', 'tftp-solution', a.solution));
      live.appendChild(fb);
    }
    if (this.error) { live.appendChild(el('p', 'tftp-error', this.error)); this.error = null; }
    card.appendChild(live);

    var nav = el('div', 'tftp-nav'), left = el('div', 'tftp-nav-group'), right = el('div', 'tftp-nav-group');
    var prev = button('tftp-btn', 'Previous', function () { self.go(-1); });
    prev.disabled = this.index === 0;
    left.appendChild(prev);
    if (!a) {
      var check = button('tftp-btn tftp-primary', 'Check answer', function () { self.check(); });
      check.setAttribute('data-check', '1');
      check.disabled = !this.selected[q.id];
      left.appendChild(check);
    }
    var last = this.index === this.list.length - 1;
    var toGate = last && this.preview && !this.only;
    var nextLabel = toGate ? (a ? 'Next question' : 'Skip') : last ? 'See results' : (a ? 'Next question' : 'Skip');
    var next = button('tftp-btn' + (a ? ' tftp-primary' : ''), nextLabel, function () {
      if (toGate) { self.showGate(); } else if (last) { self.showSummary(); } else { self.go(1); }
    });
    next.setAttribute('data-next', '1');
    left.appendChild(next);
    if (a) {
      left.appendChild(button('tftp-btn', 'Try again', function () {
        delete self.answers()[q.id]; delete self.selected[q.id]; self.persist(); self.pendingFocus = '.tftp-option'; self.render();
      }));
    }
    right.appendChild(button('tftp-link', 'Results', function () { self.showSummary(); }));
    nav.appendChild(left); nav.appendChild(right);
    card.appendChild(nav);
    card.appendChild(el('p', 'tftp-hint', 'Choose an answer, then press Check answer. Keyboard: 1 to 4 or A to D to choose, Enter to check, and the left and right arrow keys to move between questions.'));
    return card;
  };

  App.prototype.renderSummary = function () {
    var self = this, box = el('div', 'tftp-card-q tftp-summary');
    var c = this.counts();
    box.appendChild(el('h3', null, 'Your results'));
    box.appendChild(el('p', 'tftp-score', c.correct + ' / ' + c.answered));
    if (this.preview) {
      box.appendChild(el('p', null, 'You have answered ' + c.answered + ' of the ' + c.total + ' free questions. ' +
        'Subscribe for free to unlock all ' + this.preview.total + ' questions in this topic.'));
    } else {
      box.appendChild(el('p', null, c.answered === c.total
        ? 'You have answered every question in this topic.'
        : 'You have answered ' + c.answered + ' of ' + c.total + ' questions. Your progress is saved in this browser.'));
    }
    var table = el('table'), thead = el('thead'), tr = el('tr');
    ['Difficulty', 'Answered', 'Correct'].forEach(function (h) { var th = el('th', null, h); th.scope = 'col'; tr.appendChild(th); });
    thead.appendChild(tr); table.appendChild(thead);
    var tbody = el('tbody');
    LEVELS.forEach(function (lvl) {
      var k = self.counts(function (q) { return q.difficulty === lvl; });
      if (!k.total) { return; }
      var row = el('tr');
      row.appendChild(el('td', null, lvl));
      row.appendChild(el('td', null, k.answered + ' of ' + k.total));
      row.appendChild(el('td', null, String(k.correct)));
      tbody.appendChild(row);
    });
    table.appendChild(tbody);
    box.appendChild(table);

    var wrong = {}, nWrong = 0, ans = this.answers();
    Object.keys(ans).forEach(function (id) { if (!ans[id].correct) { wrong[id] = true; nWrong++; } });
    var nav = el('div', 'tftp-nav'), g = el('div', 'tftp-nav-group');
    if (this.preview) {
      g.appendChild(button('tftp-btn tftp-primary', 'Unlock all ' + this.preview.total + ' questions', function () { self.showGate(); }));
    }
    if (nWrong) {
      g.appendChild(button('tftp-btn' + (this.preview ? '' : ' tftp-primary'), 'Retry the ' + nWrong + ' I got wrong', function () {
        Object.keys(wrong).forEach(function (id) { delete ans[id]; });
        self.only = wrong; self.level = 'All'; self.section = ''; self.view = 'question';
        self.applyFilter(false); self.persist(); self.pendingFocus = '.tftp-option'; self.render();
      }));
    }
    if (c.answered < c.total) {
      g.appendChild(button('tftp-btn' + (nWrong || this.preview ? '' : ' tftp-primary'), 'Continue', function () {
        self.only = null; self.level = 'All'; self.section = ''; self.view = 'question';
        self.applyFilter(false); self.persist(); self.render();
      }));
    }
    g.appendChild(button('tftp-btn', 'Start again', function () {
      if (!window.confirm('Clear all your answers for this topic?')) { return; }
      self.store.clear(); self.only = null; self.level = 'All'; self.section = ''; self.view = 'question';
      self.applyFilter(false); self.render();
    }));
    nav.appendChild(g);
    if (this.cfg.indexUrl) {
      var link = el('a', 'tftp-btn', 'All practice topics');
      link.href = this.cfg.indexUrl;
      nav.appendChild(link);
    }
    box.appendChild(nav);
    return box;
  };

  App.prototype.persist = function () {
    // In the preview the list is only the free sample, so its positions mean nothing once subscribed.
    if (!this.preview) { this.store.data.pos = this.only ? 0 : this.index; }
    this.store.save();
  };

  App.prototype.go = function (delta) {
    var i = this.index + delta;
    if (i < 0 || i >= this.list.length) { return; }
    this.index = i;
    this.persist();
    this.pendingFocus = '.tftp-option';
    this.render();
    this.scrollIntoView();
  };

  App.prototype.showSummary = function () {
    this.view = 'summary';
    this.render();
    this.scrollIntoView();
  };

  App.prototype.scrollIntoView = function () {
    var r = this.root.getBoundingClientRect();
    if (r.top < 0) { this.root.scrollIntoView({ block: 'start' }); }
  };

  /* Choosing an option only selects it; the student can change their mind until they check. */
  App.prototype.select = function (q, letter) {
    if (this.busy || this.answers()[q.id]) { return; }
    this.selected[q.id] = letter;
    Array.prototype.forEach.call(this.body.querySelectorAll('.tftp-option'), function (b) {
      var on = b.getAttribute('data-letter') === letter;
      b.classList.toggle('is-selected', on);
      b.setAttribute('aria-pressed', String(on));
    });
    var check = this.body.querySelector('[data-check]');
    if (check) { check.disabled = false; }
  };

  App.prototype.check = function () {
    var q = this.list[this.index];
    if (q && this.selected[q.id]) { this.answer(q, this.selected[q.id]); }
  };

  App.prototype.answer = function (q, letter) {
    if (this.busy || this.answers()[q.id]) { return; }
    var self = this;
    this.busy = true;
    var buttons = this.body.querySelectorAll('.tftp-option, [data-check]');
    Array.prototype.forEach.call(buttons, function (b) { b.disabled = true; });
    var headers = { 'Content-Type': 'application/json' };
    if (this.cfg.nonce) { headers['X-WP-Nonce'] = this.cfg.nonce; }
    fetch(this.cfg.checkUrl, {
      method: 'POST', headers: headers, credentials: 'same-origin',
      body: JSON.stringify(this.cfg.grant ? { id: q.id, choice: letter, grant: this.cfg.grant } : { id: q.id, choice: letter })
    }).then(function (res) {
      if (res.status === 403) {
        return res.json().catch(function () { return {}; }).then(function (body) {
          var e = new Error('forbidden'); e.forbidden = true; e.code = body && body.code; throw e;
        });
      }
      if (!res.ok) { throw new Error('HTTP ' + res.status); }
      return res.json();
    }).then(function (data) {
      if (!data || LETTERS.indexOf(data.key) < 0 || typeof data.solution !== 'string') { throw new Error('Bad response'); }
      self.answers()[q.id] = { choice: letter, correct: !!data.correct, key: data.key, solution: data.solution };
      delete self.selected[q.id];
      self.persist();
      self.pendingFocus = '[data-next]';
      self.revealGate = self.previewDone();
    }).catch(function (err) {
      if (err && err.forbidden && err.code === 'tftp_subscribers_only' && self.gateNode) {
        self.view = 'gate';
      } else if (err && err.forbidden) {
        self.error = err.code === 'tftp_subscribers_only'
          ? 'This page has been open too long to check answers. Reload the page to continue.'
          : 'Your login has expired. Reload the page to continue.';
        self.pendingFocus = '[data-check]';
      } else {
        self.error = 'Your answer could not be checked. Please check your connection and try again.';
        self.pendingFocus = '[data-check]';
      }
    }).then(function () {
      self.busy = false;
      if (self.view === 'gate') { self.render(); self.scrollIntoView(); }
      else if (self.list[self.index] === q && self.view === 'question') { self.render(); }
      if (self.revealGate && self.gateNode && self.gateNode.scrollIntoView) {
        self.revealGate = false;
        self.gateNode.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    });
  };

  App.prototype.onKey = function (e) {
    if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) { return; }
    var t = e.target;
    if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) { return; }
    // Act only when this practice set is on screen.
    var r = this.root.getBoundingClientRect();
    if (r.bottom < 0 || r.top > (window.innerHeight || document.documentElement.clientHeight)) { return; }
    if (this.view !== 'question' || !this.list.length) { return; }
    var k = e.key;
    if (k === 'ArrowRight') { e.preventDefault(); this.go(1); return; }
    if (k === 'ArrowLeft') { e.preventDefault(); this.go(-1); return; }
    if (k === 'Enter') {
      // Enter checks the selected answer, unless focus is on another control (Previous, Next, a link).
      var onOther = t && t.closest && t.closest('button, a') && !t.closest('.tftp-option');
      if (!onOther && this.selected[this.list[this.index].id]) { e.preventDefault(); this.check(); }
      return;
    }
    var i = '1234'.indexOf(k);
    if (i < 0 && k && k.length === 1) { i = 'abcd'.indexOf(k.toLowerCase()); }
    if (i >= 0) { e.preventDefault(); this.select(this.list[this.index], LETTERS[i]); }
  };

  function boot() {
    var roots = document.querySelectorAll('[data-tftp-app]');
    Array.prototype.forEach.call(roots, function (root) {
      if (root.getAttribute('data-tftp-ready')) { return; }
      var script = root.querySelector('script.tftp-data');
      if (!script) { return; }
      var cfg;
      try { cfg = JSON.parse(script.textContent); } catch (e) { return; }
      if (!cfg || !cfg.questions || !cfg.questions.length) { return; }
      root.setAttribute('data-tftp-ready', '1');
      new App(root, cfg); // eslint-disable-line no-new
    });
  }

  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', boot); } else { boot(); }
})();
