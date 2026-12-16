/* WayPoint map. Plain JS, no build step. Data: data/waypoint.json (built by pipeline/build_site_data.py). */
(function () {
  'use strict';
  var CONFIG = {
    repo: 'https://github.com/waypoint-ecosystem/waypoint',
    stuckForm: 'https://forms.gle/bZz83JEeMeaqAc787', // anonymous "where did you get stuck" Google Form (multiple choice, no email, no sign-in)
    googleForm: 'https://docs.google.com/forms/d/e/1FAIpQLSeY2B34UiSTSNofHdKAoMF0EGXqBSnXF1rICU6DTNqK1G4u9Q/viewform', // project Gmail's suggestion form
    // Visitor counts (GoatCounter, free, no cookies, no personal data). Counts page loads and which org cards get opened.
    counter: 'https://waypoint-eco.goatcounter.com/count'
  };
  var counted = {};
  function count(path, title) {
    if (!CONFIG.counter || counted[path] || navigator.doNotTrack === '1' || /^(localhost|127\.)/.test(location.hostname)) return;
    counted[path] = 1;
    var q = 'p=' + encodeURIComponent(path) + '&t=' + encodeURIComponent(title || document.title) +
      '&r=' + encodeURIComponent(document.referrer || '') + '&s=' + screen.width + '&rnd=' + Math.random().toString(36).slice(2);
    var img = new Image(); img.referrerPolicy = 'no-referrer'; img.src = CONFIG.counter + '?' + q;
  }
  // Applied Systems dark-theme chart colors, one per branch group (canvas cannot read CSS variables)
  var GROUPS = [
    { name: 'Army', color: '#9fb39a' },
    { name: 'Navy / USMC', color: '#86afd0' },
    { name: 'Air Force / Space Force', color: '#e0b166' },
    { name: 'OSD / Joint', color: '#aab3ae' },
    // outside DoW: these are organizations innovators can work with, not partners of WayPoint
    { name: 'Industry & consortia', color: '#ee9a9a', outside: true },
    { name: 'Academia', color: '#7fc4b8', outside: true },
    { name: 'State & regional', color: '#c8a27c', outside: true },
    { name: 'Allies', color: '#c9a4d6', outside: true }
  ];
  var COLOR = {}; GROUPS.forEach(function (g) { COLOR[g.name] = g.color; });
  var FRESH = {
    verified: ['b-verified', '✓ Verified'], aging: ['b-aging', 'Aging'],
    stale: ['b-stale', '▲ Stale'], unverified: ['b-unverified', '○ Unverified']
  };
  var $ = function (id) { return document.getElementById(id); };
  // Only real web links become clickable. Anything else in the data (javascript:, data:, odd text) is never used as a link.
  var safeUrl = function (u) { u = String(u || '').trim(); return /^https?:\/\/[^\s"<>]+$/i.test(u) ? u : ''; };
  var safeEmail = function (e) { e = String(e || '').trim(); return /^[^\s@<>"'()]+@[^\s@<>"'()]+\.[a-z]{2,}$/i.test(e) ? e : ''; };
  var el = function (tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  var DATA, byId = {}, cy, hiddenGroups = {}, hiddenTypes = {}, current = null;
  // Phase 1
  var DOM = {}, pickDomains = {}, pickStages = {}, soldierMode = 'any', compareIds = [];
  var ENGQ = [['soldier_ideas', 'Accepts Soldier ideas'], ['unsolicited', 'Unsolicited proposals'], ['endorsement_required', 'Needs endorsement or sponsor']];
  var CAPS = [['research', 'Research'], ['engineering', 'Engineer'], ['prototyping', 'Prototype'], ['testing', 'Test'], ['funding', 'Fund'],
    ['experimentation', 'Experiment'], ['requirements', 'Require\u00adments'], ['acquisition', 'Acquire'], ['integration', 'Integrate'], ['sustainment', 'Sustain']];
  var STAGES = ['concept', 'prototype', 'demonstration', 'technical testing', 'operational experimentation', 'integration', 'transition', 'fielding'];
  var cap1 = function (s) { return s.charAt(0).toUpperCase() + s.slice(1); };

  fetch('data/waypoint.json?v=' + Date.now().toString(36)).then(function (r) { return r.json(); }).then(init).catch(function () {
    $('map').textContent = 'The map data could not load. Try reloading the page.';
  });

  function init(data) {
    DATA = data;
    data.nodes.forEach(function (n) { byId[n.id] = n; n.links = []; });
    data.edges.forEach(function (e) {
      if (byId[e.source] && byId[e.target]) {
        byId[e.source].links.push({ id: e.target, rel: e.rel });
        byId[e.target].links.push({ id: e.source, rel: inverse(e.rel) });
      }
    });
    $('meta').textContent = data.meta.orgs + ' orgs · ' + data.meta.connections + ' links · ' +
      (data.meta.last_pull ? 'last pull ' + data.meta.last_pull : 'updated ' + data.meta.built);
    (data.domains || []).forEach(function (d) { DOM[d.id] = d; });
    data.facilities = data.facilities || []; data.funding = data.funding || {}; data.pathways = data.pathways || []; data.handoffs = data.handoffs || []; buildChips(); buildTypes(); buildPhase1Filters(); buildList(); buildGraph(); wireUi(); wireSheet(); initTest(); initFund(); initTrans(); initNav(); initLearn();
    document.body.classList.add('nodrawer');
    count('/', 'WayPoint map');
    openFromHash();
    introZoom();
  }

  function inverse(rel) {
    return { 'reports to': 'oversees', 'funds': 'funded by', 'runs': 'run by', 'feeds into': 'fed by' }[rel] || rel;
  }

  function buildGraph() {
    var maxDeg = Math.max.apply(null, DATA.nodes.map(function (n) { return n.deg; }));
    var els = DATA.nodes.map(function (n) {
      return { group: 'nodes', data: { id: n.id, label: n.label, color: COLOR[n.group], size: 14 + 46 * Math.sqrt((n.deg === 0 ? maxDeg : n.deg) / maxDeg), big: (n.deg === 0 || n.deg >= 8) ? 1 : 0 }, position: { x: n.x, y: n.y } };
    }).concat(DATA.edges.map(function (e) { return { group: 'edges', data: { id: e.id, source: e.source, target: e.target } }; }));
    cy = cytoscape({
      container: $('map'), elements: els, layout: { name: 'preset' },
      minZoom: 0.08, maxZoom: 3, wheelSensitivity: 0.25, boxSelectionEnabled: false, autoungrabify: !floatWanted(),
      style: [
        { selector: 'node', style: {
          'background-color': 'data(color)', width: 'data(size)', height: 'data(size)',
          'border-width': 2, 'border-color': '#1e2429',
          label: 'data(label)', color: '#e6eae7', 'font-family': 'Inter, system-ui, sans-serif', 'font-size': 13, 'font-weight': 600,
          'text-valign': 'bottom', 'text-margin-y': 6, 'text-background-color': '#1e2429', 'text-background-opacity': 0.92,
          'text-background-padding': 3, 'text-background-shape': 'roundrectangle', 'min-zoomed-font-size': 9,
          'text-wrap': 'wrap', 'text-max-width': 170, 'text-justification': 'center' } },
        { selector: 'node[big = 1]', style: { 'min-zoomed-font-size': 5 } },
        { selector: 'edge', style: { width: 1.2, 'line-color': '#6c7a82', opacity: 0.45, 'curve-style': 'haystack' } },
        { selector: '.faded', style: { opacity: 0.12, 'text-opacity': 0 } },
        { selector: 'edge.hot', style: { 'line-color': '#86afd0', width: 2.4, opacity: 1 } },
        { selector: 'node.nbr', style: { 'min-zoomed-font-size': 0 } },
        { selector: 'node.sel', style: { 'border-width': 4, 'border-color': '#86afd0', 'overlay-color': '#86afd0', 'overlay-opacity': 0.14, 'overlay-padding': 10, 'overlay-shape': 'ellipse', 'min-zoomed-font-size': 0, 'z-index': 99 } },
        { selector: 'node.facon', style: { 'border-width': 5, 'border-color': '#e8c26a', 'overlay-color': '#e8c26a', 'overlay-opacity': 0.3, 'overlay-padding': 12, 'overlay-shape': 'ellipse', 'min-zoomed-font-size': 0, 'z-index': 50 } },
        { selector: 'node.facoff', style: { opacity: 0.22, 'text-opacity': 0 } },
        { selector: '.hidden', style: { display: 'none' } }
      ]
    });
    initFloat();
    cy.on('tap', 'node', function (ev) { select(ev.target.id(), false); });
    cy.on('tap', function (ev) { if (ev.target === cy) clearSelection(); });
    fit();
  }

  // ---- floating map: drag an org and the orgs it is linked to follow; everything settles and stops ----
  // Links act as springs that remember the layout's own distances. Label boxes push each other apart. Strength fades
  // after you let go, and the loop stops once things are still. A dragged org stays where you drop it (Reset undoes that).
  function floatWanted() { return !(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches); }
  function initFloat() {
    var floatOn = floatWanted(), nodesArr = cy.nodes().toArray(), n = nodesArr.length, id = {};
    var X = new Float64Array(n), Y = new Float64Array(n), OX = new Float64Array(n), OY = new Float64Array(n);
    var HW = new Float64Array(n), HH = new Float64Array(n), OFF = new Float64Array(n), pinned = new Uint8Array(n), hid = new Uint8Array(n);
    var links = [], alpha = 0, running = false, grabbed = -1, moved = false, mode = 'float', quiet = 0;
    nodesArr.forEach(function (nd, i) {
      var p = nd.position(), s = nd.data('size'), len = String(nd.data('label')).length * 7.4;
      var w = Math.max(s, Math.min(len, 170)) + 18, h = s + 8 + Math.ceil(Math.max(len, 1) / 170) * 18 + 10;   // same box as the build's overlap check
      id[nd.id()] = i; X[i] = OX[i] = p.x; Y[i] = OY[i] = p.y; HW[i] = w / 2; HH[i] = h / 2; OFF[i] = (h - s) / 2;
    });
    cy.edges().forEach(function (e) {
      var a = id[e.data('source')], b = id[e.data('target')];
      links.push(a, b, Math.hypot(X[a] - X[b], Y[a] - Y[b]));
    });

    function step() {
      var i, j, l, dx, dy, d, f, ox, oy, a, b, wa, wb, ws, m, overlaps = 0, t;
      for (i = 0; i < n; i++) hid[i] = nodesArr[i].hasClass('hidden') ? 1 : 0;
      var k = 0.12 * alpha;
      for (t = 0; t < 2; t++) {
        if (k > 0.0005) for (l = 0; l < links.length; l += 3) {
          a = links[l]; b = links[l + 1]; if (hid[a] || hid[b]) continue;
          wa = pinned[a] ? 0 : 1; wb = pinned[b] ? 0 : 1; ws = wa + wb; if (!ws) continue;
          dx = X[b] - X[a]; dy = Y[b] - Y[a]; d = Math.hypot(dx, dy) || 0.01; f = (d - links[l + 2]) / d * k;
          X[a] += dx * f * wa / ws; Y[a] += dy * f * wa / ws; X[b] -= dx * f * wb / ws; Y[b] -= dy * f * wb / ws;
        }
        overlaps = 0;
        for (i = 0; i < n; i++) {
          if (hid[i]) continue;
          for (j = i + 1; j < n; j++) {
            if (hid[j]) continue;
            dx = X[j] - X[i]; ox = HW[i] + HW[j] - Math.abs(dx); if (ox <= 0.5) continue;
            dy = (Y[j] + OFF[j]) - (Y[i] + OFF[i]); oy = HH[i] + HH[j] - Math.abs(dy); if (oy <= 0.5) continue;
            wa = pinned[i] ? 0 : 1; wb = pinned[j] ? 0 : 1; ws = wa + wb; if (!ws) continue;
            overlaps++;
            if (ox < oy) { m = (dx < 0 ? -1 : 1) * (ox + 0.5) * 0.5; X[i] -= m * wa / ws; X[j] += m * wb / ws; }
            else { m = (dy < 0 ? -1 : 1) * (oy + 0.5) * 0.5; Y[i] -= m * wa / ws; Y[j] += m * wb / ws; }
          }
        }
      }
      return overlaps;
    }
    function apply() {
      cy.batch(function () { for (var i = 0; i < n; i++) if (!pinned[i] || mode === 'reset') nodesArr[i].position({ x: X[i], y: Y[i] }); });
    }
    function frame() {
      if (!running) return;
      if (mode === 'reset') {
        var far = 0;
        for (var i = 0; i < n; i++) { X[i] += (OX[i] - X[i]) * 0.25; Y[i] += (OY[i] - Y[i]) * 0.25; far = Math.max(far, Math.abs(OX[i] - X[i]), Math.abs(OY[i] - Y[i])); }
        if (far < 0.5) { X.set(OX); Y.set(OY); mode = 'float'; alpha = 0; running = false; }
        apply(); if (running) requestAnimationFrame(frame); return;
      }
      var overlaps = step();
      apply();
      if (grabbed > -1) { alpha = 1; quiet = 0; } else { alpha *= 0.96; quiet++; }
      if (grabbed < 0 && ((alpha < 0.02 && overlaps === 0) || quiet > 900)) { running = false; return; }
      requestAnimationFrame(frame);
    }
    function kick(a) { alpha = Math.max(alpha, a || 1); quiet = 0; if (!running) { running = true; requestAnimationFrame(frame); } }

    cy.on('grab', 'node', function (ev) { if (!floatOn) return; grabbed = id[ev.target.id()]; moved = false; });
    cy.on('drag', 'node', function (ev) {
      if (!floatOn) return; var i = id[ev.target.id()], p = ev.target.position();
      X[i] = p.x; Y[i] = p.y; pinned[i] = 1; moved = true; mode = 'float'; kick(1);
    });
    cy.on('free', 'node', function () { if (grabbed < 0) return; grabbed = -1; if (moved) kick(0.8); });

    var fb = $('zfloat'), rb = $('zreset');
    function paint() { fb.setAttribute('aria-pressed', floatOn ? 'true' : 'false'); fb.textContent = floatOn ? 'Float on' : 'Float off'; }
    paint();
    fb.addEventListener('click', function () {
      floatOn = !floatOn; cy.autoungrabify(!floatOn); paint();
      if (!floatOn) { running = false; grabbed = -1; }
    });
    rb.addEventListener('click', function () { pinned.fill(0); grabbed = -1; mode = 'reset'; running = true; requestAnimationFrame(frame); });
  }

  // First load: start with the whole map small, then ease in to a closer view. Skipped for reduced motion and for links straight to an org;
  // any touch, click or scroll on the map stops it where it is.
  function introZoom() {
    if (!floatWanted() || /^#\/org\//.test(location.hash)) return;
    var all = cy.nodes(), z = cy.zoom(), small = window.innerWidth < 860;
    cy.zoom(z * 0.55); cy.center(all);
    var el_ = cy.container(), stop = function () { cy.stop(); ['mousedown', 'wheel', 'touchstart', 'keydown'].forEach(function (e) { el_.removeEventListener(e, stop); }); };
    ['mousedown', 'wheel', 'touchstart', 'keydown'].forEach(function (e) { el_.addEventListener(e, stop, { passive: true }); });
    cy.animate({ zoom: z * (small ? 1.2 : 1.5), center: { eles: all } }, { duration: 3200, easing: 'ease-out-cubic', complete: stop });
  }

  function fit() {
    var small = window.innerWidth < 860, vis = DATA ? cy.nodes().filter(function (n) { return visible(byId[n.id()]); }) : cy.elements();
    if (!vis.length) vis = cy.elements();
    cy.fit(vis, small ? 16 : (vis.length < 30 ? 190 : 60));
    if (!small && vis.length < 30) cy.panBy({ x: 0, y: 30 });
  }

  function select(id, center) {
    var n = byId[id]; if (!n) return;
    current = id;
    cy.elements().removeClass('faded hot nbr sel');
    var node = cy.getElementById(id), hood = node.closedNeighborhood();
    cy.elements().not(hood).addClass('faded');
    node.connectedEdges().addClass('hot');
    hood.nodes().addClass('nbr'); node.addClass('sel');
    var mob = isPhone();
    if (center || mob) {
      // on a phone, park the org in the strip of map between the top bar and the sheet
      var z = Math.max(cy.zoom(), 0.9), pos = node.position(), h = cy.height(), top = mob ? 190 : 0, bottom = mob ? h * 0.42 : 0;
      var ty = mob ? top + (h - top - bottom) / 2 : h / 2;
      cy.animate({ zoom: z, pan: { x: cy.width() / 2 - pos.x * z, y: ty - pos.y * z } }, { duration: 350 });
    }
    showCard(n);
    count('/org/' + id, n.label);
    if (location.hash !== '#/org/' + id) history.replaceState(null, '', '#/org/' + id);
  }

  function isPhone() { return window.innerWidth <= 860; }
  function setSheet(full) {
    $('drawer').classList.toggle('full', !!full);
    $('sheethandle').setAttribute('aria-expanded', full ? 'true' : 'false');
    $('sheethandle').setAttribute('aria-label', full ? 'Show less' : 'Show full details');
  }
  function wireSheet() {
    var d = $('drawer'), h = $('sheethandle'), y0 = null;
    h.addEventListener('click', function () { setSheet(!d.classList.contains('full')); });
    var start = function (e) { y0 = (e.touches ? e.touches[0] : e).clientY; };
    var end = function (e) {
      if (y0 == null) return;
      var dy = (e.changedTouches ? e.changedTouches[0] : e).clientY - y0; y0 = null;
      if (dy < -40) setSheet(true);
      else if (dy > 40) { if (d.classList.contains('full')) setSheet(false); else clearSelection(); }
    };
    h.addEventListener('touchstart', start, { passive: true }); h.addEventListener('touchend', end);
    d.querySelector('.orghead').addEventListener('touchstart', start, { passive: true });
    d.querySelector('.orghead').addEventListener('touchend', end);
    // scrolling the short sheet opens it all the way
    d.addEventListener('scroll', function () { if (isPhone() && !d.classList.contains('full') && d.scrollTop > 24) setSheet(true); });
  }

  function clearSelection() {
    current = null;
    cy.elements().removeClass('faded hot nbr sel');
    $('drawer').hidden = true; document.body.classList.add('nodrawer');
    history.replaceState(null, '', location.pathname + location.search);
  }

  function showCard(n) {
    $('listview').hidden = true; $('listbtn').setAttribute('aria-pressed', 'false');
    $('o-eyebrow').textContent = [n.group, n.type, n.acronym].filter(Boolean).join(' · ');
    $('o-name').textContent = n.label;
    var logo = $('o-logo');
    if (n.logo) { logo.src = n.logo; logo.alt = n.name + ' logo'; logo.hidden = false; } else { logo.hidden = true; logo.removeAttribute('src'); }
    $('o-desc').textContent = n.description || 'No description yet. Know this organization? Suggest one.';
    var f = $('o-fields'); f.textContent = '';
    var add = function (label, value, opts) {
      opts = opts || {};
      f.appendChild(el('dt', null, label));
      var dd = el('dd', opts.mono ? 'mono' : null);
      if (value == null || value === '') { dd.className = 'empty'; dd.textContent = opts.empty || 'Not yet listed'; }
      else if (opts.href && safeUrl(opts.href)) { var a = el('a', null, value); a.href = safeUrl(opts.href); a.target = '_blank'; a.rel = 'noopener'; dd.appendChild(a); }
      else if (opts.node) dd.appendChild(value); else dd.textContent = value;
      f.appendChild(dd);
    };
    if (n.label !== n.name) add('Official name', n.name);
    var site = n.website || '';
    add('Website', site.replace(/^https?:\/\//, '').replace(/\/$/, ''), { href: site, mono: true });
    add('Parent', n.parent);
    if (n.managing) add('Managed by', n.managing);
    add('Owner', n.owner);
    add('Location', n.location);
    if (n.year) add('Established', String(n.year), { mono: true });
    var poc = [n.poc_name, n.poc_title].filter(Boolean).join(', ');
    if (poc || n.poc_email || n.poc_phone) {
      var box = el('div');
      if (poc) box.appendChild(el('div', null, poc));
      if (n.poc_email) { if (safeEmail(n.poc_email)) { var m = el('a', null, n.poc_email); m.href = 'mailto:' + safeEmail(n.poc_email); box.appendChild(el('div')).appendChild(m); } else box.appendChild(el('div', null, n.poc_email)); }
      if (n.poc_phone) box.appendChild(el('div', 'mono', n.poc_phone));
      add('POC', box, { node: true });
    } else add('POC', '', { empty: 'Not yet listed' });
    renderPhase1(n); renderOrgFac(n); renderOrgFund(n);
    var cb = $('o-compare'), inCmp = compareIds.indexOf(n.id) > -1;
    cb.textContent = inCmp ? '✓ In compare' : '+ Compare'; cb.setAttribute('aria-pressed', inCmp ? 'true' : 'false');
    var fr = FRESH[n.fresh] || FRESH.unverified, b = $('o-fresh');
    b.className = 'badge ' + fr[0]; b.textContent = fr[1] + (n.verified_date ? ' ' + n.verified_date : '');
    $('o-suggest').href = suggestUrl(n);
    var list = $('o-conns'); list.textContent = '';
    var links = n.links.slice().sort(function (a, b) { return a.rel.localeCompare(b.rel) || byId[a.id].label.localeCompare(byId[b.id].label); });
    $('o-conncount').textContent = links.length;
    links.forEach(function (l) {
      var li = el('li'), btn = el('button'); btn.type = 'button';
      btn.appendChild(el('span', null, byId[l.id].label)); btn.appendChild(el('span', 'rel', l.rel));
      btn.addEventListener('click', function () { select(l.id, true); });
      li.appendChild(btn); list.appendChild(li);
    });
    $('drawer').hidden = false; $('drawer').scrollTop = 0; document.body.classList.remove('nodrawer');
    setSheet(false);
  }

  function suggestUrl(n) {
    if (CONFIG.googleForm) return CONFIG.googleForm;
    var u = CONFIG.repo + '/issues/new?template=suggest-edit.yml';
    if (n) u += '&title=' + encodeURIComponent('Edit: ' + n.name) + '&org=' + encodeURIComponent(n.name + ' (' + n.id + ')');
    return u;
  }

  function buildChips() {
    var wrap = $('chips'), rows = [el('div', 'chiprow'), el('div', 'chiprow')];
    rows[1].appendChild(el('span', 'chiplabel', 'Outside DoW'));
    rows.forEach(function (r) { wrap.appendChild(r); });
    GROUPS.forEach(function (g) {
      var count = DATA.nodes.filter(function (n) { return n.group === g.name; }).length;
      // branches on the first row, everything outside DoW on its own row right under them
      var row = rows[g.outside ? 1 : 0];
      var b = el('button', 'chip'); b.type = 'button'; b.setAttribute('aria-pressed', 'true');
      var dot = el('span', 'dot'); dot.style.background = g.color; dot.setAttribute('aria-hidden', 'true');
      b.appendChild(dot); b.appendChild(document.createTextNode(g.name)); b.appendChild(el('span', 'n', String(count)));
      b.addEventListener('click', function () {
        var on = b.getAttribute('aria-pressed') === 'true';
        b.setAttribute('aria-pressed', on ? 'false' : 'true');
        if (on) hiddenGroups[g.name] = 1; else delete hiddenGroups[g.name];
        applyFilters();
      });
      row.appendChild(b);
    });
  }

  function buildTypes() {
    var counts = {};
    DATA.nodes.forEach(function (n) { counts[n.type] = (counts[n.type] || 0) + 1; });
    var box = $('typelist');
    Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; }).forEach(function (t) {
      var lab = el('label'), cb = el('input'); cb.type = 'checkbox'; cb.checked = true;
      cb.addEventListener('change', function () { if (cb.checked) delete hiddenTypes[t]; else hiddenTypes[t] = 1; applyFilters(); });
      lab.appendChild(cb); lab.appendChild(document.createTextNode(t)); lab.appendChild(el('span', 'n', String(counts[t])));
      box.appendChild(lab);
    });
  }

  function visible(n) {
    if (hiddenGroups[n.group] || hiddenTypes[n.type]) return false;
    var ds = Object.keys(pickDomains), ss = Object.keys(pickStages);
    if (ds.length && !(n.domains || []).some(function (d) { return pickDomains[d]; })) return false;
    if (ss.length && !((n.eng && n.eng.stages) || []).some(function (s) { return pickStages[s]; })) return false;
    if (soldierMode !== 'any') {
      var v = n.eng && n.eng.soldier_ideas;
      if (!(v === 'Yes' || (soldierMode === 'yesc' && v === 'Conditional'))) return false;
    }
    return true;
  }

  // ---------- Phase 1: filters ----------
  function researched() { return DATA.meta.researched || 0; }
  function setSummary(id, text) { $(id).querySelector('summary b').textContent = text; }
  function multiFilter(id, label, opts, picked) {
    var box = $(id).querySelector('.typelist');
    var sum = function () {
      var k = Object.keys(picked);
      setSummary(id, !k.length ? 'Any' : k.length === 1 ? opts.filter(function (o) { return o.key === k[0]; })[0].label : k.length + ' picked');
    };
    opts.forEach(function (o) {
      var lab = el('label'), cb = el('input'); cb.type = 'checkbox';
      cb.addEventListener('change', function () { if (cb.checked) picked[o.key] = 1; else delete picked[o.key]; sum(); applyFilters(); fit(); });
      lab.appendChild(cb); lab.appendChild(document.createTextNode(o.label)); lab.appendChild(el('span', 'n', String(o.count)));
      box.appendChild(lab);
    });
    var clr = el('button', 'clear', 'Clear'); clr.type = 'button';
    clr.addEventListener('click', function () { Object.keys(picked).forEach(function (k) { delete picked[k]; }); box.querySelectorAll('input').forEach(function (i) { i.checked = false; }); sum(); applyFilters(); fit(); });
    box.appendChild(clr);
    box.appendChild(el('p', 'fnote', 'Researched so far: ' + researched() + ' of ' + DATA.nodes.length + ' orgs. Orgs not researched yet are hidden while a ' + label + ' is picked.'));
  }
  function buildPhase1Filters() {
    var dc = {}, sc = {}, yes = 0, yesc = 0;
    DATA.nodes.forEach(function (n) {
      (n.domains || []).forEach(function (d) { dc[d] = (dc[d] || 0) + 1; });
      ((n.eng && n.eng.stages) || []).forEach(function (s) { sc[s] = (sc[s] || 0) + 1; });
      var v = n.eng && n.eng.soldier_ideas; if (v === 'Yes') yes++; if (v === 'Yes' || v === 'Conditional') yesc++;
    });
    multiFilter('domainfilter', 'domain', (DATA.domains || []).map(function (d) { return { key: d.id, label: d.name, count: dc[d.id] || 0 }; }), pickDomains);
    multiFilter('stagefilter', 'stage', STAGES.map(function (s) { return { key: s, label: cap1(s), count: sc[s] || 0 }; }), pickStages);
    var box = $('soldierfilter').querySelector('.typelist');
    [['any', 'Any', DATA.nodes.length], ['yes', 'Yes', yes], ['yesc', 'Yes or conditional', yesc]].forEach(function (o, i) {
      var lab = el('label'), r = el('input'); r.type = 'radio'; r.name = 'soldier'; r.checked = i === 0;
      r.addEventListener('change', function () { soldierMode = o[0]; setSummary('soldierfilter', o[1]); applyFilters(); fit(); });
      lab.appendChild(r); lab.appendChild(document.createTextNode(o[1])); lab.appendChild(el('span', 'n', String(o[2])));
      box.appendChild(lab);
    });
    box.appendChild(el('p', 'fnote', 'From each org\'s own pages. "Unknown" means no public page says, not "no".'));
  }

  // ---------- Phase 1: org card sections ----------
  function proof(n, field) { return n.evidence && n.evidence[field]; }
  function srcLink(ev) {
    if (!safeUrl(ev.url)) return el('span', null, '');
    var a = el('a', null, ev.state === 'verified' ? 'source ✓' : 'source'); a.href = safeUrl(ev.url); a.target = '_blank'; a.rel = 'noopener';
    a.title = (ev.quote ? '"' + ev.quote + '"\n' : '') + 'Checked ' + ev.checked + (ev.state === 'verified' ? ' · official page' : ' · not an official page');
    return a;
  }
  function stBadge(v) { return el('span', 'st ' + (v || 'Unknown'), v || 'Unknown'); }
  function renderPhase1(n) {
    var box = $('o-p1'); box.textContent = '';
    if (!n.domains && !n.eng && !n.caps) {
      box.appendChild(el('p', 'pending', 'Domains, how to engage and what this org offers: not researched yet. It\'s in the queue; the daily research run fills these in from the org\'s own pages.'));
      return;
    }
    if (n.domains) {
      var s1 = el('div', 'sec'), h1 = el('div', 'sech'); h1.appendChild(el('span', null, 'Technology domains'));
      h1.appendChild(el('span', 'src', 'tagged from its pages')); s1.appendChild(h1);
      var tg = el('div', 'tags');
      n.domains.forEach(function (d) {
        if (!DOM[d]) return;
        var t = el('button', 'tag', DOM[d].name); t.type = 'button'; t.title = 'Show all ' + DOM[d].name + ' orgs';
        t.addEventListener('click', function () { var cb = [].filter.call($('domainfilter').querySelectorAll('label'), function (l) { return l.textContent.indexOf(DOM[d].name) === 0; })[0]; if (cb) { var i = cb.querySelector('input'); if (!i.checked) i.click(); } });
        tg.appendChild(t);
      });
      s1.appendChild(tg); box.appendChild(s1);
    }
    if (n.eng) {
      var e = n.eng, s2 = el('div', 'sec'), h2 = el('div', 'sech');
      h2.appendChild(el('span', null, 'How to engage')); h2.appendChild(el('span', 'src', 'checked ' + e.researched)); s2.appendChild(h2);
      var g = el('div', 'eng');
      ENGQ.forEach(function (q) {
        g.appendChild(el('span', null, q[1])); g.appendChild(stBadge(e[q[0]]));
        var ev = proof(n, 'engagement.' + q[0]);
        if (ev) { var nt = el('span', 'note'); nt.appendChild(srcLink(ev)); g.appendChild(nt); }
      });
      if (e.eligible) { var k1 = el('span', 'kv'); k1.appendChild(el('b', null, 'Who can engage: ')); k1.appendChild(document.createTextNode(e.eligible.map(cap1).join(', '))); g.appendChild(k1); }
      if (e.stages) { var k2 = el('span', 'kv'); k2.appendChild(el('b', null, 'Stages supported: ')); k2.appendChild(document.createTextNode(e.stages.map(cap1).join(', '))); g.appendChild(k2); }
      if (e.notes) g.appendChild(el('span', 'kv', e.notes));
      s2.appendChild(g);
      if (e.intake && safeUrl(e.intake[1])) {
        var it = el('div', 'intake'); it.appendChild(el('span', null, 'Start here: ' + e.intake[0]));
        var a = el('a', null, 'Official page ↗'); a.href = safeUrl(e.intake[1]); a.target = '_blank'; a.rel = 'noopener'; it.appendChild(a); s2.appendChild(it);
      }
      box.appendChild(s2);
    }
    if (n.caps) {
      var s3 = el('div', 'sec'), h3 = el('div', 'sech'); h3.appendChild(el('span', null, 'What they offer')); s3.appendChild(h3);
      var cg = el('div', 'capgrid');
      CAPS.forEach(function (c) {
        var cell = el('div', 'cap'); cell.innerHTML = c[1]; var v = n.caps[c[0]], ev = proof(n, 'capability.' + c[0]);
        var badge = stBadge(v === 'Conditional' ? 'Conditional' : v); if (v === 'Conditional') badge.textContent = 'Cond.'; if (v === 'Unknown') badge.textContent = '?';
        if (ev) { var a2 = srcLink(ev); a2.textContent = ''; a2.appendChild(badge); cell.appendChild(a2); } else cell.appendChild(badge);
        cg.appendChild(cell);
      });
      s3.appendChild(cg); box.appendChild(s3);
    }
  }

  // ---------- Phase 1: compare ----------
  function toggleCompare(id) {
    var i = compareIds.indexOf(id);
    if (i > -1) compareIds.splice(i, 1); else { if (compareIds.length >= 4) compareIds.shift(); compareIds.push(id); }
    renderTray(); if (current) showCard(byId[current]); if (!$('compare').hidden) renderCompare();
  }
  function renderTray() {
    $('tray').hidden = !compareIds.length;
    $('traylabel').textContent = compareIds.length + (compareIds.length === 1 ? ' org picked · add up to 3 more' : ' orgs picked');
  }
  function renderCompare() {
    var t = $('cmptable'); t.textContent = '';
    if (!compareIds.length) { $('compare').hidden = true; return; }
    var orgs = compareIds.map(function (i) { return byId[i]; });
    var head = el('thead'), hr = el('tr'); hr.appendChild(el('th'));
    orgs.forEach(function (n) { var th = el('th', null, n.label), x = el('button', 'rm', '✕'); x.type = 'button'; x.setAttribute('aria-label', 'Remove ' + n.label); x.addEventListener('click', function () { toggleCompare(n.id); }); th.appendChild(x); hr.appendChild(th); });
    head.appendChild(hr); t.appendChild(head);
    var body = el('tbody');
    var grp = function (name) { var tr = el('tr', 'grp'), th = el('th', null, name); th.colSpan = orgs.length + 1; tr.appendChild(th); body.appendChild(tr); };
    var row = function (label, fn) { var tr = el('tr'); tr.appendChild(el('th', null, label)); orgs.forEach(function (n) { var td = el('td'), v = fn(n); if (typeof v === 'string') td.textContent = v; else if (v) td.appendChild(v); tr.appendChild(td); }); body.appendChild(tr); };
    grp('Basics');
    row('Branch', function (n) { return n.group; }); row('Type', function (n) { return n.type; }); row('Location', function (n) { return n.location || '–'; });
    row('Domains', function (n) { return (n.domains || []).map(function (d) { return DOM[d] ? DOM[d].name : d; }).join(', ') || 'Not researched yet'; });
    grp('How to engage');
    ENGQ.forEach(function (q) { row(q[1], function (n) { return n.eng ? stBadge(n.eng[q[0]]) : 'Not researched yet'; }); });
    row('Who can engage', function (n) { return n.eng && n.eng.eligible ? n.eng.eligible.map(cap1).join(', ') : '–'; });
    row('Stages', function (n) { return n.eng && n.eng.stages ? n.eng.stages.map(cap1).join(', ') : '–'; });
    row('Start here', function (n) { if (!(n.eng && n.eng.intake && safeUrl(n.eng.intake[1]))) return '–'; var a = el('a', null, n.eng.intake[0] + ' ↗'); a.href = safeUrl(n.eng.intake[1]); a.target = '_blank'; a.rel = 'noopener'; return a; });
    grp('What they offer');
    CAPS.forEach(function (c) { row(c[1].replace('­', ''), function (n) { return n.caps ? stBadge(n.caps[c[0]]) : 'Not researched yet'; }); });
    t.appendChild(body);
  }

  function applyFilters() {
    cy.batch(function () {
      cy.nodes().forEach(function (node) { node.toggleClass('hidden', !visible(byId[node.id()])); });
    });
    if (current && !visible(byId[current])) clearSelection();
  }

  function buildList() {
    var ul = $('listitems'), groups = {};
    DATA.nodes.forEach(function (n) { (groups[n.group] = groups[n.group] || []).push(n); });
    $('listcount').textContent = DATA.nodes.length;
    GROUPS.forEach(function (g) {
      var items = (groups[g.name] || []).sort(function (a, b) { return a.label.localeCompare(b.label); });
      ul.appendChild(el('li', 'grp', g.name + ' · ' + items.length));
      items.forEach(function (n) {
        var li = el('li'), b = el('button', null, n.label); b.type = 'button';
        b.addEventListener('click', function () { select(n.id, true); });
        li.appendChild(b); ul.appendChild(li);
      });
    });
  }


  // ---------- Phase 2: where to test, and the facilities layer ----------
  var FACT = ['lab', 'range', 'test site', 'makerspace', 'proving ground', 'other'];
  var ACCV = ['Yes', 'Conditional', 'No', 'Unknown'];
  var WHO = { 'small business': 'small businesses', 'large business': 'large businesses', university: 'universities', nonprofit: 'nonprofits', 'other government': 'other government', military: 'military units' };
  var layerOn = false, testOpen = false, tf = { q: '', type: '', dom: '', fac: '', acc: '' };
  function accClass(a) { return a === 'Yes' ? 'acc-yes' : a === 'Conditional' ? 'acc-cond' : a === 'No' ? 'acc-no' : 'acc-unk'; }
  function linkTo(parent, url, text) { var a = el('a', null, text); a.href = safeUrl(url); a.target = '_blank'; a.rel = 'noopener'; parent.appendChild(a); return a; }
  function facCard(f, inCard) {
    var li = el('li', 'fcard'), o = byId[f.org];
    var nm = el('button', 'fname', f.name); nm.type = 'button';
    if (!inCard) nm.addEventListener('click', function () { layerOn = true; testOpen = false; $('testview').hidden = true; $('testbtn').setAttribute('aria-pressed', 'false'); select(f.org, true); paintLayer(); }); else nm.disabled = true;
    li.appendChild(nm);
    li.appendChild(el('div', 'fmeta', [cap1(f.type || 'other'), f.loc, inCard ? '' : (o ? o.label : '')].filter(Boolean).join(' · ')));
    if (f.desc) li.appendChild(el('p', 'fdesc', f.desc));
    (f.tests || []).forEach(function (t) {
      var box = el('div', 'ftest'), row = el('div', 'trow');
      row.appendChild(el('b', null, cap1(t.t))); row.appendChild(el('span', 'acc ' + accClass(t.acc), t.acc === 'Unknown' ? 'Access not stated' : 'Access: ' + t.acc));
      box.appendChild(row);
      if (t.who) box.appendChild(el('div', 'line', 'Who can use it: ' + t.who.map(function (w) { return WHO[w] || w; }).join(', ')));
      if (t.cons) box.appendChild(el('div', 'line', 'Constraints: ' + t.cons));
      if (t.req && safeUrl(t.req[1])) { var r = el('div', 'line', 'How to request: '); linkTo(r, t.req[1], t.req[0]); box.appendChild(r); }
      li.appendChild(box);
    });
    var fs = el('div', 'fsrc'), st = FRESH[f.state === 'verified' ? 'verified' : 'unverified'] || FRESH.unverified;
    fs.appendChild(document.createTextNode(st[1] + (f.checked ? ' ' + f.checked : '') + ' · '));
    if (f.web && safeUrl(f.web)) { linkTo(fs, f.web, 'Official page'); }
    else if (f.src && safeUrl(f.src)) { linkTo(fs, f.src, 'Source page'); }
    li.appendChild(fs);
    return li;
  }
  function facMatches(f) {
    var o = byId[f.org]; if (!o) return false;
    if (tf.type && !(f.tests || []).some(function (t) { return t.t === tf.type; })) return false;
    if (tf.dom && (f.doms || []).indexOf(tf.dom) < 0) return false;
    if (tf.fac && f.type !== tf.fac) return false;
    if (tf.acc && !(f.tests || []).some(function (t) { return t.acc === tf.acc; })) return false;
    if (tf.q) { var hay = [f.name, f.desc, f.loc, o.label, o.name].join(' ').toLowerCase(); if (hay.indexOf(tf.q) < 0) return false; }
    return true;
  }
  function paintLayer() {
    var on = layerOn || testOpen, match = {};
    if (on) DATA.facilities.forEach(function (f) { if (facMatches(f)) match[f.org] = 1; });
    cy.batch(function () {
      cy.nodes().forEach(function (nd) {
        var m = on && match[nd.id()];
        nd.toggleClass('facon', !!m); nd.toggleClass('facoff', on && !m);
      });
    });
    $('facbtn').setAttribute('aria-pressed', layerOn ? 'true' : 'false'); $('lgring').hidden = !on;
  }
  function renderTest(zoomTo) {
    var ul = $('testitems'); ul.textContent = '';
    var list = DATA.facilities.filter(facMatches).sort(function (a, b) { return a.name.localeCompare(b.name); });
    $('testcount').textContent = list.length + ' of ' + DATA.facilities.length;
    if (!list.length) ul.appendChild(el('li', 'fcard', 'No facility matches. Try clearing a filter. Orgs not researched yet are not listed.'));
    list.forEach(function (f) { ul.appendChild(facCard(f, false)); });
    paintLayer();
    if (zoomTo) {
      var ids = {}; list.forEach(function (f) { ids[f.org] = 1; });
      var eles = cy.nodes().filter(function (nd) { return ids[nd.id()] && !nd.hasClass('hidden'); });
      if (eles.length) cy.animate({ fit: { eles: eles, padding: isPhone() ? 40 : 90 } }, { duration: 350 });
    }
  }
  function fillSelect(id, label, opts) {
    var s = $(id); s.textContent = '';
    var o0 = el('option', null, label + ': any'); o0.value = ''; s.appendChild(o0);
    opts.forEach(function (o) { var e = el('option', null, o[1]); e.value = o[0]; s.appendChild(e); });
  }
  function initTest() {
    var tc = {}, dc = {}, fc = {}, ac = {};
    DATA.facilities.forEach(function (f) {
      fc[f.type] = (fc[f.type] || 0) + 1;
      (f.doms || []).forEach(function (d) { dc[d] = (dc[d] || 0) + 1; });
      (f.tests || []).forEach(function (t) { tc[t.t] = (tc[t.t] || 0) + 1; ac[t.acc] = (ac[t.acc] || 0) + 1; });
    });
    var keys = function (o) { return Object.keys(o).sort(function (a, b) { return o[b] - o[a]; }); };
    fillSelect('t-type', 'Test type', keys(tc).map(function (k) { return [k, cap1(k) + ' (' + tc[k] + ')']; }));
    fillSelect('t-dom', 'Domain', keys(dc).filter(function (k) { return DOM[k]; }).map(function (k) { return [k, DOM[k].name + ' (' + dc[k] + ')']; }));
    fillSelect('t-fac', 'Facility', keys(fc).map(function (k) { return [k, cap1(k) + ' (' + fc[k] + ')']; }));
    fillSelect('t-acc', 'Access', ACCV.filter(function (k) { return ac[k]; }).map(function (k) { return [k, (k === 'Unknown' ? 'Not stated' : k) + ' (' + ac[k] + ')']; }));
    [['t-type', 'type'], ['t-dom', 'dom'], ['t-fac', 'fac'], ['t-acc', 'acc']].forEach(function (p) { $(p[0]).addEventListener('change', function () { tf[p[1]] = this.value; renderTest(true); }); });
    $('t-q').addEventListener('input', function () { tf.q = this.value.trim().toLowerCase(); renderTest(true); });
    $('testbtn').addEventListener('click', function () {
      testOpen = $('testview').hidden; $('testview').hidden = !testOpen; this.setAttribute('aria-pressed', testOpen ? 'true' : 'false');
      if (testOpen) { $('navview').hidden = true; $('navbtn').setAttribute('aria-pressed', 'false'); navOpen = false; $('transview').hidden = true; $('transbtn').setAttribute('aria-pressed', 'false'); transOpen = false; $('fundview').hidden = true; $('fundbtn').setAttribute('aria-pressed', 'false'); fundOpen = false; $('listview').hidden = true; $('listbtn').setAttribute('aria-pressed', 'false'); $('drawer').hidden = true; document.body.classList.remove('nodrawer'); renderTest(); }
      else { if (current) $('drawer').hidden = false; else document.body.classList.add('nodrawer'); paintLayer(); }
    });
    $('testclose').addEventListener('click', function () { $('testbtn').click(); });
    $('facbtn').addEventListener('click', function () { layerOn = !layerOn; paintLayer(); });
    paintLayer();
  }
  function renderOrgFac(n) {
    var box = $('o-fac'); box.textContent = '';
    var fl = DATA.facilities.filter(function (f) { return f.org === n.id; });
    if (!fl.length) { box.hidden = true; return; }
    box.hidden = false;
    box.appendChild(el('h3', null, 'Facilities and test capabilities (' + fl.length + ')'));
    var ul = el('ul', 'connlist'); fl.forEach(function (f) { ul.appendChild(facCard(f, true)); }); box.appendChild(ul);
  }

  // ---------- Phase 3: funding ----------
  var ff = { q: '', mech: '', who: '', stage: '', calls: '' }, fundOpen = false;
  function fundCard(oid, inCard) {
    var F = DATA.funding[oid], o = byId[oid], li = el('li', 'fcard');
    if (!inCard) {
      var nm = el('button', 'fname', o.label); nm.type = 'button';
      nm.addEventListener('click', function () { fundOpen = false; $('fundview').hidden = true; $('fundbtn').setAttribute('aria-pressed', 'false'); select(oid, true); });
      li.appendChild(nm); li.appendChild(el('div', 'fmeta', [o.group, o.type].filter(Boolean).join(' · ')));
    }
    if (F.calls && safeUrl(F.calls.url)) { var a = linkTo(li, F.calls.url, 'Open calls page'); a.className = 'callslink'; }
    else li.appendChild(el('div', 'nofund', 'Open calls page: not found yet'));
    (F.progs || []).forEach(function (p) {
      var b = el('div', 'ftest'), r = el('div', 'trow'); r.appendChild(el('b', null, p.name)); b.appendChild(r);
      if (p.desc) b.appendChild(el('div', 'line', p.desc));
      if (p.web && safeUrl(p.web)) { var l = el('div', 'line'); linkTo(l, p.web, 'Program page'); b.appendChild(l); }
      li.appendChild(b);
    });
    (F.mechs || []).forEach(function (m) {
      var b = el('div', 'ftest'), r = el('div', 'trow'); r.appendChild(el('b', null, m.type));
      var pg = (F.progs || []).filter(function (p) { return p.id === m.prog; })[0]; if (pg) r.appendChild(el('span', 'acc acc-unk', pg.name));
      b.appendChild(r);
      if (m.who) b.appendChild(el('div', 'line', 'Who can apply: ' + m.who.map(function (w) { return WHO[w] || w; }).join(', ')));
      if (m.stage) b.appendChild(el('div', 'line', 'Stage: ' + m.stage.join(', ')));
      if (m.amount) b.appendChild(el('div', 'line', 'Amount: ' + m.amount));
      if (m.apply && safeUrl(m.apply)) { var l2 = el('div', 'line', 'How to apply: '); linkTo(l2, m.apply, 'Apply page'); b.appendChild(l2); }
      li.appendChild(b);
    });
    var st = FRESH[(F.calls && F.calls.state === 'verified') || (F.progs || []).some(function (p) { return p.state === 'verified'; }) ? 'verified' : 'unverified'];
    var when = (F.calls && F.calls.checked) || ((F.progs || [])[0] || {}).checked || ((F.mechs || [])[0] || {}).checked || '';
    li.appendChild(el('div', 'fsrc', st[1] + (when ? ' ' + when : '') + ' · quoted from the org\'s own pages'));
    return li;
  }
  function fundMatches(oid) {
    var F = DATA.funding[oid], o = byId[oid]; if (!o) return false;
    var ms = F.mechs || [];
    if (ff.mech && !ms.some(function (m) { return m.type === ff.mech; })) return false;
    if (ff.who && !ms.some(function (m) { return (m.who || []).indexOf(ff.who) > -1; })) return false;
    if (ff.stage && !ms.some(function (m) { return (m.stage || []).indexOf(ff.stage) > -1; })) return false;
    if (ff.calls === 'yes' && !F.calls) return false;
    if (ff.q) { var hay = [o.label, o.name].concat((F.progs || []).map(function (p) { return p.name + ' ' + (p.desc || ''); })).join(' ').toLowerCase(); if (hay.indexOf(ff.q) < 0) return false; }
    return true;
  }
  function renderFund() {
    var ul = $('fundlist'); ul.textContent = '';
    var ids = Object.keys(DATA.funding).filter(fundMatches).sort(function (a, b) { return byId[a].label.localeCompare(byId[b].label); });
    $('fundcount').textContent = ids.length + ' of ' + Object.keys(DATA.funding).length;
    if (!ids.length) ul.appendChild(el('li', 'fcard', 'No org matches. Try clearing a filter. Orgs not researched yet are not listed.'));
    ids.forEach(function (id) { ul.appendChild(fundCard(id, false)); });
  }
  function initFund() {
    var mc = {}, wc = {}, sc = {}, nc = 0;
    Object.keys(DATA.funding).forEach(function (id) {
      var F = DATA.funding[id]; if (F.calls) nc++;
      (F.mechs || []).forEach(function (m) { mc[m.type] = (mc[m.type] || 0) + 1; (m.who || []).forEach(function (w) { wc[w] = (wc[w] || 0) + 1; }); (m.stage || []).forEach(function (g) { sc[g] = (sc[g] || 0) + 1; }); });
    });
    var ks = function (o) { return Object.keys(o).sort(function (a, b) { return o[b] - o[a]; }); };
    fillSelect('f-mech', 'Route', ks(mc).map(function (k) { return [k, k + ' (' + mc[k] + ')']; }));
    fillSelect('f-who', 'Who', ks(wc).map(function (k) { return [k, cap1(WHO[k] || k) + ' (' + wc[k] + ')']; }));
    fillSelect('f-stage', 'Stage', ks(sc).map(function (k) { return [k, cap1(k) + ' (' + sc[k] + ')']; }));
    fillSelect('f-calls', 'Open calls', [['yes', 'Has an open-calls page (' + nc + ')']]);
    [['f-mech', 'mech'], ['f-who', 'who'], ['f-stage', 'stage'], ['f-calls', 'calls']].forEach(function (p) { $(p[0]).addEventListener('change', function () { ff[p[1]] = this.value; renderFund(); }); });
    $('f-q').addEventListener('input', function () { ff.q = this.value.trim().toLowerCase(); renderFund(); });
    $('fundbtn').addEventListener('click', function () {
      fundOpen = $('fundview').hidden; $('fundview').hidden = !fundOpen; this.setAttribute('aria-pressed', fundOpen ? 'true' : 'false');
      if (fundOpen) {
        $('navview').hidden = true; $('navbtn').setAttribute('aria-pressed', 'false'); navOpen = false;
        $('transview').hidden = true; $('transbtn').setAttribute('aria-pressed', 'false'); transOpen = false;
        ['testview', 'listview'].forEach(function (id) { $(id).hidden = true; }); $('testbtn').setAttribute('aria-pressed', 'false'); $('listbtn').setAttribute('aria-pressed', 'false'); testOpen = false; paintLayer();
        $('drawer').hidden = true; document.body.classList.remove('nodrawer'); renderFund();
      } else if (current) $('drawer').hidden = false; else document.body.classList.add('nodrawer');
    });
    $('fundclose').addEventListener('click', function () { $('fundbtn').click(); });
  }
  function renderOrgFund(n) {
    var box = $('o-fund'); box.textContent = '';
    if (!DATA.funding[n.id]) { box.hidden = true; return; }
    box.hidden = false; box.appendChild(el('h3', null, 'Funding'));
    var ul = el('ul', 'connlist'); ul.appendChild(fundCard(n.id, true)); box.appendChild(ul);
  }

  // ---------- Phase 4: transition ----------
  var xs = { stage: '', q: '' }, transOpen = false;
  function pathCard(pt, inCard) {
    var o = byId[pt.org], li = el('li', 'fcard');
    var nm = el('button', 'fname', pt.name); nm.type = 'button';
    if (!inCard) nm.addEventListener('click', function () { transOpen = false; $('transview').hidden = true; $('transbtn').setAttribute('aria-pressed', 'false'); select(pt.org, true); }); else nm.disabled = true;
    li.appendChild(nm);
    li.appendChild(el('div', 'fmeta', [inCard ? '' : (o ? o.label : ''), pt.from ? cap1(pt.from) + ' → ' + cap1(pt.to) : 'Stages not stated'].filter(Boolean).join(' · ')));
    if (pt.desc) li.appendChild(el('p', 'fdesc', pt.desc));
    var fs = el('div', 'fsrc'), st = FRESH[pt.state === 'verified' ? 'verified' : 'unverified'];
    fs.appendChild(document.createTextNode(st[1] + (pt.checked ? ' ' + pt.checked : '') + ' · '));
    if (pt.web && safeUrl(pt.web)) linkTo(fs, pt.web, 'Official page');
    li.appendChild(fs); return li;
  }
  function handCard(h) {
    var a = byId[h.from], b = byId[h.to], li = el('li', 'fcard');
    var nm = el('button', 'fname', a.label + ' ' + h.type + ' ' + b.label); nm.type = 'button';
    nm.addEventListener('click', function () { transOpen = false; $('transview').hidden = true; $('transbtn').setAttribute('aria-pressed', 'false'); select(h.from, true); });
    li.appendChild(nm); li.appendChild(el('div', 'fmeta', 'Hand-off shown on the map'));
    return li;
  }
  function renderTrans() {
    var ul = $('translist'); ul.textContent = '';
    var q = xs.q, hit = function (t) { return !q || t.toLowerCase().indexOf(q) > -1; };
    var ps = DATA.pathways.filter(function (p) { return byId[p.org] && (!xs.stage || p.from === xs.stage) && hit(p.name + ' ' + (p.desc || '') + ' ' + byId[p.org].label); })
      .sort(function (a, b) { return a.name.localeCompare(b.name); });
    var hs = xs.stage ? [] : DATA.handoffs.filter(function (h) { return byId[h.from] && byId[h.to] && hit(byId[h.from].label + ' ' + byId[h.to].label + ' ' + h.type); });
    $('transcount').textContent = (ps.length + hs.length) + ' shown';
    if (ps.length) { ul.appendChild(el('li', 'fmeta', 'Routes')); ps.forEach(function (p) { ul.appendChild(pathCard(p, false)); }); }
    if (hs.length) { ul.appendChild(el('li', 'fmeta', 'Hand-offs on the map')); hs.forEach(function (h) { ul.appendChild(handCard(h)); }); }
    if (!ps.length && !hs.length) ul.appendChild(el('li', 'fcard', 'Nothing matches yet. Try another stage or clear the search. Orgs not researched yet are not listed.'));
  }
  function initTrans() {
    var sc = {}; DATA.pathways.forEach(function (p) { if (p.from) sc[p.from] = (sc[p.from] || 0) + 1; });
    fillSelect('x-stage', 'Stage', STAGES.filter(function (k) { return sc[k]; }).map(function (k) { return [k, cap1(k) + ' (' + sc[k] + ')']; }));
    $('x-stage').addEventListener('change', function () { xs.stage = this.value; renderTrans(); });
    $('x-q').addEventListener('input', function () { xs.q = this.value.trim().toLowerCase(); renderTrans(); });
    $('transbtn').addEventListener('click', function () {
      transOpen = $('transview').hidden; $('transview').hidden = !transOpen; this.setAttribute('aria-pressed', transOpen ? 'true' : 'false');
      if (transOpen) {
        $('navview').hidden = true; $('navbtn').setAttribute('aria-pressed', 'false'); navOpen = false;
        ['testview', 'fundview', 'listview'].forEach(function (id) { $(id).hidden = true; });
        ['testbtn', 'fundbtn', 'listbtn'].forEach(function (id) { $(id).setAttribute('aria-pressed', 'false'); }); testOpen = false; fundOpen = false; paintLayer();
        $('drawer').hidden = true; document.body.classList.remove('nodrawer'); renderTrans();
      } else if (current) $('drawer').hidden = false; else document.body.classList.add('nodrawer');
    });
    $('transclose').addEventListener('click', function () { $('transbtn').click(); });
  }

  // ---------- Phase 5: Innovation Navigator (pilot: Communications) ----------
  var navOpen = false, navLast = null;
  var HAVE = { concept: 'a problem or an idea', prototype: 'a prototype', demonstration: 'a working demo', 'technical testing': 'a system ready for testing', transition: 'something ready to be adopted or fielded' };
  var STAGE_ORDER = STAGES;
  function navScore(n, a) {
    var pts = 0, why = [], F = DATA.funding[n.id], eng = n.eng || {}, hasSignal = false;
    if (a.dom && (n.domains || []).indexOf(a.dom) > -1) { pts += 4; hasSignal = true; why.push('Works in ' + DOM[a.dom].name + ' (tagged from its own pages).'); }
    if (eng.eligible && eng.eligible.length) {
      if (eng.eligible.indexOf(a.who) > -1) { pts += 3; why.push('Says it accepts ' + (WHO[a.who] || a.who) + '.'); }
      else { pts -= 4; why.push('Heads up: its stated eligibility does not list ' + (WHO[a.who] || a.who) + '.'); }
    }
    if (eng.stages && eng.stages.indexOf(a.have) > -1) { pts += 3; why.push('Says it works with efforts at the ' + a.have + ' stage.'); }
    if (a.who === 'military' && eng.soldier_ideas === 'Yes') { pts += 3; why.push('Takes ideas from Soldiers.'); }
    if (eng.unsolicited === 'Yes') { pts += 1; why.push('Takes unsolicited ideas.'); }
    if (a.fund) {
      if (F && ((F.progs && F.progs.length) || (F.mechs && F.mechs.length))) {
        pts += 3; hasSignal = true;
        var ms = (F.mechs || []).map(function (m) { return m.type; }).filter(function (v, i, r) { return r.indexOf(v) === i; });
        why.push('Funding: ' + ((F.progs || []).slice(0, 2).map(function (p) { return p.name.length > 70 ? p.name.slice(0, 67) + '...' : p.name; }).concat(ms.slice(0, 3))).join(', ') + '.');
        if ((F.mechs || []).some(function (m) { return (m.who || []).indexOf(a.who) > -1; })) { pts += 1; why.push('A funding route lists ' + (WHO[a.who] || a.who) + ' as eligible.'); }
        if ((F.mechs || []).some(function (m) { return (m.stage || []).indexOf(a.have) > -1; })) { pts += 1; why.push('A funding route covers the ' + a.have + ' stage.'); }
      }
      if (F && F.calls) { pts += 1; why.push('Has an open-calls page.'); }
      else if (n.caps && n.caps.funding === 'Yes') { pts += 2; hasSignal = true; why.push('Says it provides funding.'); }
    }
    if (a.test) {
      var fl = DATA.facilities.filter(function (f) { return f.org === n.id; });
      if (fl.length) {
        pts += 3; hasSignal = true;
        var dm = fl.filter(function (f) { return a.dom && (f.doms || []).indexOf(a.dom) > -1; });
        if (dm.length) pts += 2;
        why.push('Runs ' + (dm.length ? dm : fl).slice(0, 2).map(function (f) { return f.name; }).join(', ') + (dm.length ? ' (tagged for this area).' : '.'));
      }
    }
    if (a.trans) {
      var ps = DATA.pathways.filter(function (p) { return p.org === n.id; });
      var at = ps.filter(function (p) { return p.from === a.have; });
      if (at.length) { pts += 4; hasSignal = true; why.push('Offers a route from your stage: ' + at[0].name + (at[0].to ? ' (to ' + at[0].to + ')' : '') + '.'); }
      else if (ps.length) { pts += 2; hasSignal = true; why.push('Offers transition routes: ' + ps.slice(0, 2).map(function (p) { return p.name; }).join(', ') + '.'); }
    }
    if (a.talk && eng.intake) { pts += 3; hasSignal = true; why.push('Has an intake page: ' + (eng.intake[0].length > 70 ? eng.intake[0].slice(0, 67) + '...' : eng.intake[0]) + '.'); }
    if (n.fresh === 'verified') { pts += 1; why.push('Details verified recently.'); }
    return { pts: pts, why: why, signal: hasSignal && (!a.dom || (n.domains || []).indexOf(a.dom) > -1 || pts >= 6) };
  }
  function navRun() {
    var a = { have: $('n-have').value, dom: $('n-dom').value, who: $('n-who').value, fund: $('n-fund').checked, test: $('n-test').checked, trans: $('n-trans').checked, talk: $('n-talk').checked };
    var res = DATA.nodes.map(function (n) { var r = navScore(n, a); return { n: n, pts: r.pts, why: r.why, ok: r.signal }; })
      .filter(function (r) { return r.ok && r.pts >= 5; })
      .sort(function (x, y) { return y.pts - x.pts || x.n.label.localeCompare(y.n.label); }).slice(0, 10);
    navLast = { a: a, res: res, date: new Date().toISOString().slice(0, 10) };
    var area = a.dom ? DOM[a.dom].name : 'any area';
    $('navsummary').textContent = res.length ? 'Top ' + res.length + ' matches for ' + HAVE[a.have] + ' in ' + area : 'No strong match yet for ' + HAVE[a.have] + ' in ' + area;
    var ol = $('navlist'); ol.textContent = '';
    res.forEach(function (r) {
      var li = el('li', 'fcard navitem'), b = el('button', 'fname', r.n.label); b.type = 'button';
      b.addEventListener('click', function () { navOpen = false; $('navview').hidden = true; $('navbtn').setAttribute('aria-pressed', 'false'); select(r.n.id, true); });
      li.appendChild(b); li.appendChild(el('div', 'fmeta', [r.n.group, r.n.type].filter(Boolean).join(' · ')));
      var ul = el('ul'); r.why.forEach(function (w) { ul.appendChild(el('li', null, w)); }); li.appendChild(ul);
      var ln = el('div', 'fsrc'), any = false, add = function (u, t) { if (u && safeUrl(u)) { if (any) ln.appendChild(document.createTextNode(' · ')); linkTo(ln, u, t); any = true; } };
      add(r.n.eng && r.n.eng.intake && r.n.eng.intake[1], 'Intake page'); add(DATA.funding[r.n.id] && DATA.funding[r.n.id].calls && DATA.funding[r.n.id].calls.url, 'Open calls page'); add(r.n.website, 'Official site');
      if (any) li.appendChild(ln); ol.appendChild(li);
    });
    var st = $('navsteps'); st.textContent = '';
    if (res.length) {
      st.appendChild(el('h4', null, 'Next steps'));
      var o = el('ol'), steps = navSteps(a, res); steps.forEach(function (t) { o.appendChild(el('li', null, t)); }); st.appendChild(o);
    } else st.appendChild(el('p', null, 'Try another technology area, or tick "Someone to talk to". Orgs not researched yet are not matched.'));
    $('navfoot').textContent = 'Built from public pages the orgs publish. Matches are leads to check, not endorsements. Independent project, not an official Army or DoW product. ' + navLast.date;
    $('navresult').hidden = false; $('navresult').scrollIntoView({ block: 'nearest' });
  }
  function navSteps(a, res) {
    var out = [], top = res[0].n, intake = res.filter(function (r) { return r.n.eng && r.n.eng.intake; })[0];
    if (intake) out.push('Start with ' + intake.n.label + ': use its intake page (' + intake.n.eng.intake[0] + ') and describe your ' + HAVE[a.have].replace(/^an? /, '') + ' in a few plain sentences.');
    else out.push('Start with ' + top.label + ': open its official site and find its contact or "work with us" page.');
    var call = res.filter(function (r) { return DATA.funding[r.n.id] && DATA.funding[r.n.id].calls; })[0];
    if (a.fund && call) out.push('Funding: check ' + call.n.label + '\'s open-calls page to see what is open now, and read the eligibility before you spend time on a proposal.');
    var tf = res.filter(function (r) { return DATA.facilities.some(function (f) { return f.org === r.n.id; }); })[0];
    if (a.test && tf) out.push('Testing: look at the facilities ' + tf.n.label + ' runs (Resources > Where to test) and ask about access rules and lead time.');
    if (a.trans) out.push('Adoption: ask each org above who takes the work past ' + a.have + ', and what evidence they need (Resources > Transition).');
    out.push('Check every contact on the org\'s own page before you reach out. WayPoint lists what orgs publish; it cannot confirm who will answer.');
    return out;
  }
  function navText(md) {
    var L = [], a = navLast.a, nl = '\n';
    L.push((md ? '# ' : '') + 'WayPoint Innovation Navigator (pilot)'); L.push('Date: ' + navLast.date);
    L.push('You have: ' + HAVE[a.have] + ' · Area: ' + (a.dom ? DOM[a.dom].name : 'any') + ' · You are: ' + (WHO[a.who] || a.who) + ' (' + a.who + ')'); L.push('');
    navLast.res.forEach(function (r, i) {
      L.push((md ? '## ' : '') + (i + 1) + '. ' + r.n.label); r.why.forEach(function (w) { L.push((md ? '- ' : '  - ') + w); });
      var u = [r.n.eng && r.n.eng.intake && r.n.eng.intake[1], DATA.funding[r.n.id] && DATA.funding[r.n.id].calls && DATA.funding[r.n.id].calls.url, r.n.website].filter(function (x) { return x && safeUrl(x); });
      if (u.length) L.push('  Links: ' + u.join(' ')); L.push('');
    });
    L.push((md ? '## ' : '') + 'Next steps'); navSteps(a, navLast.res).forEach(function (t, i) { L.push((i + 1) + '. ' + t); });
    L.push(''); L.push('Built from public pages the orgs publish. Matches are leads to check, not endorsements. Independent project, not an official Army or DoW product.');
    return L.join(nl);
  }
  function download(name, text, type) {
    var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: type })); a.download = name;
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  }
  // Phase 6: Learn (approved case studies + the thresholded "stuck" summary)
  var learnOpen = false;
  var STYPE = { official: 'Official', research: 'Research', commentary: 'Commentary' };
  function caseCard(c) {
    var li = el('li', 'fcard');
    li.appendChild(el('div', 'fname', c.title));
    var meta = [];
    if (c.stype) meta.push(STYPE[c.stype] || c.stype);
    if (c.role) meta.push(c.role);
    if (c.stage && c.stage.length) meta.push(c.stage.map(cap1).join(' → '));
    if (meta.length) li.appendChild(el('div', 'fmeta', meta.join(' · ')));
    li.appendChild(el('p', 'fdesc', c.what));
    li.appendChild(el('blockquote', 'casequote', '“' + c.quote + '”'));
    if (c.lesson) li.appendChild(el('p', 'caselesson', 'Takeaway: ' + c.lesson));
    if (c.fix) {
      var fx = el('p', 'caselesson', 'What has changed: ' + c.fix + ' ');
      if (c.fixweb && safeUrl(c.fixweb)) linkTo(fx, c.fixweb, 'Source');
      li.appendChild(fx);
    }
    var os = (c.orgs || []).filter(function (id) { return byId[id]; });
    if (os.length) {
      var row = el('div', 'fmeta', 'On the map: ');
      os.forEach(function (id, i) {
        var b = el('button', 'fname', byId[id].label); b.type = 'button'; b.style.display = 'inline'; b.style.fontSize = '12px';
        b.addEventListener('click', function () { $('learnbtn').click(); select(id, true); });
        row.appendChild(b); if (i < os.length - 1) row.appendChild(document.createTextNode(', '));
      });
      li.appendChild(row);
    }
    var fs = el('div', 'fsrc'); fs.appendChild(document.createTextNode('Source' + (c.published ? ' (' + c.published + ')' : '') + ': '));
    if (c.web && safeUrl(c.web)) linkTo(fs, c.web, c.src); else fs.appendChild(document.createTextNode(c.src));
    if (c.checked) fs.appendChild(document.createTextNode(' · checked ' + c.checked));
    li.appendChild(fs); return li;
  }
  function renderLearn() {
    var all = DATA.cases || [], fr = all.filter(function (c) { return c.kind === 'friction'; }), cs = all.filter(function (c) { return c.kind !== 'friction'; });
    var fl = $('frictionlist'); fl.textContent = '';
    $('learncount').textContent = all.length ? all.length + ' entries' : '';
    if (!fr.length) fl.appendChild(el('li', 'fcard', 'The first documented examples are being checked against their sources and will appear here.'));
    var themes = []; fr.forEach(function (c) { if (themes.indexOf(c.theme) < 0) themes.push(c.theme); });
    themes.forEach(function (t) { fl.appendChild(el('li', 'fmeta learntheme', t)); fr.filter(function (c) { return c.theme === t; }).forEach(function (c) { fl.appendChild(caseCard(c)); }); });
    var ul = $('caselist'); ul.textContent = '';
    if (!cs.length) ul.appendChild(el('li', 'fcard', 'The first case studies are being checked against their sources and will appear here.'));
    cs.forEach(function (c) { ul.appendChild(caseCard(c)); });
    var st = DATA.stuck || {}, items = st.items || [], sl = $('stucklist'); sl.textContent = '';
    if (!items.length) $('stuckmsg').textContent = 'Not enough anonymous answers yet. To protect privacy, results appear only after at least 10 people have answered, and a topic shows only once at least 5 chose it.';
    else {
      $('stuckmsg').textContent = 'At least ' + st.atleast + ' anonymous answers (updated ' + st.updated + '). Topics chosen by fewer than 5 people are not shown.';
      var mx = Math.max.apply(null, items.map(function (i) { return i.n; }));
      items.slice().sort(function (a, b) { return b.n - a.n; }).forEach(function (i) {
        var li = el('li'), lab = el('div', 'lab'); lab.appendChild(el('span', null, i.cat)); lab.appendChild(el('span', null, String(i.n))); li.appendChild(lab);
        var bar = el('div', 'bar'); bar.style.width = Math.round(100 * i.n / mx) + '%'; li.appendChild(bar); sl.appendChild(li);
      });
    }
    var f = safeUrl(CONFIG.stuckForm); $('stuckform').hidden = !f; $('stuckmissing').hidden = !!f; if (f) $('stuckform').href = f;
  }
  function initLearn() {
    $('learnbtn').addEventListener('click', function () {
      learnOpen = $('learnview').hidden; $('learnview').hidden = !learnOpen; this.setAttribute('aria-pressed', learnOpen ? 'true' : 'false');
      if (learnOpen) {
        ['testview', 'fundview', 'transview', 'navview', 'listview'].forEach(function (id) { $(id).hidden = true; });
        ['testbtn', 'fundbtn', 'transbtn', 'navbtn', 'listbtn'].forEach(function (id) { $(id).setAttribute('aria-pressed', 'false'); }); testOpen = false; fundOpen = false; transOpen = false; navOpen = false; paintLayer();
        $('drawer').hidden = true; document.body.classList.remove('nodrawer'); renderLearn();
      } else if (current) $('drawer').hidden = false; else document.body.classList.add('nodrawer');
    });
    $('learnclose').addEventListener('click', function () { $('learnbtn').click(); });
    // any other panel button closes Learn first (capture phase, so it runs before their own handlers)
    ['testbtn', 'fundbtn', 'transbtn', 'navbtn', 'listbtn'].forEach(function (id) {
      $(id).addEventListener('click', function () { if (learnOpen) { learnOpen = false; $('learnview').hidden = true; $('learnbtn').setAttribute('aria-pressed', 'false'); } }, true);
    });
  }

  function initNav() {
    var sel = $('n-dom'); (DATA.domains || []).forEach(function (d) { var o = el('option', null, d.name); o.value = d.id; sel.appendChild(o); });
    var comms = (DATA.domains || []).filter(function (d) { return d.id === 'dom-comms'; })[0]; if (comms) sel.value = comms.id;
    $('navform').addEventListener('submit', function (e) { e.preventDefault(); navRun(); });
    $('navbtn').addEventListener('click', function () {
      navOpen = $('navview').hidden; $('navview').hidden = !navOpen; this.setAttribute('aria-pressed', navOpen ? 'true' : 'false');
      if (navOpen) {
        ['testview', 'fundview', 'transview', 'listview'].forEach(function (id) { $(id).hidden = true; });
        ['testbtn', 'fundbtn', 'transbtn', 'listbtn'].forEach(function (id) { $(id).setAttribute('aria-pressed', 'false'); }); testOpen = false; fundOpen = false; transOpen = false; paintLayer();
        $('drawer').hidden = true; document.body.classList.remove('nodrawer');
      } else if (current) $('drawer').hidden = false; else document.body.classList.add('nodrawer');
    });
    $('navclose').addEventListener('click', function () { $('navbtn').click(); });
    $('navprint').addEventListener('click', function () { document.body.classList.add('printnav'); window.print(); });
    window.addEventListener('afterprint', function () { document.body.classList.remove('printnav'); });
    $('navmd').addEventListener('click', function () { if (navLast) download('waypoint-navigator.md', navText(true), 'text/markdown'); });
    $('navcsv').addEventListener('click', function () {
      if (!navLast) return; var q = function (v) { return '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"'; };
      var rows = [['rank', 'org', 'group', 'why it matched', 'intake page', 'open calls page', 'official site'].map(q).join(',')];
      navLast.res.forEach(function (r, i) {
        var u = function (x) { return x && safeUrl(x) ? x : ''; };
        rows.push([i + 1, r.n.label, r.n.group, r.why.join(' '), u(r.n.eng && r.n.eng.intake && r.n.eng.intake[1]), u(DATA.funding[r.n.id] && DATA.funding[r.n.id].calls && DATA.funding[r.n.id].calls.url), u(r.n.website)].map(q).join(','));
      });
      download('waypoint-navigator.csv', rows.join('\r\n') + '\r\n', 'text/csv');
    });
  }

  function search(q) {
    q = q.trim().toLowerCase(); if (q.length < 2) return [];
    var scored = [];
    DATA.nodes.forEach(function (n) {
      var s = 0, name = (n.label + ' | ' + n.name).toLowerCase(), ac = (n.acronym || '').toLowerCase();
      if (ac === q || n.label.toLowerCase() === q || n.name.toLowerCase() === q) s = 100; else if (name.indexOf(q) === 0 || ac.indexOf(q) === 0) s = 60;
      else if (name.indexOf(q) > -1) s = 40; else if ((n.description || '').toLowerCase().indexOf(q) > -1) s = 15;
      else if ((n.type + ' ' + n.owner + ' ' + (n.location || '')).toLowerCase().indexOf(q) > -1) s = 10;
      if (s) scored.push([s + Math.min(n.deg, 20) / 10, n]);
    });
    return scored.sort(function (a, b) { return b[0] - a[0]; }).slice(0, 12).map(function (x) { return x[1]; });
  }

  function wireUi() {
    var q = $('q'), res = $('results'), active = -1, hits = [];
    var render = function () {
      res.textContent = '';
      hits.forEach(function (n, i) {
        var li = el('li'); li.setAttribute('role', 'option'); li.id = 'opt-' + i; li.setAttribute('aria-selected', i === active ? 'true' : 'false');
        li.appendChild(el('span', 'r-name', n.label)); li.appendChild(el('span', 'r-sub', [n.group, n.type].join(' · ')));
        li.addEventListener('mousedown', function (e) { e.preventDefault(); pick(n); });
        res.appendChild(li);
      });
      res.hidden = !hits.length; q.setAttribute('aria-expanded', hits.length ? 'true' : 'false');
      if (active > -1) q.setAttribute('aria-activedescendant', 'opt-' + active); else q.removeAttribute('aria-activedescendant');
    };
    var pick = function (n) { hits = []; active = -1; render(); q.value = n.label; q.blur(); select(n.id, true); };
    q.addEventListener('input', function () { hits = search(q.value); active = hits.length ? 0 : -1; render(); });
    q.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' && hits.length) { active = (active + 1) % hits.length; render(); e.preventDefault(); }
      else if (e.key === 'ArrowUp' && hits.length) { active = (active - 1 + hits.length) % hits.length; render(); e.preventDefault(); }
      else if (e.key === 'Enter' && active > -1) { pick(hits[active]); e.preventDefault(); }
      else if (e.key === 'Escape') { hits = []; render(); }
    });
    q.addEventListener('blur', function () { setTimeout(function () { hits = []; render(); }, 120); });
    $('closebtn').addEventListener('click', clearSelection);
    $('zin').addEventListener('click', function () { cy.zoom({ level: cy.zoom() * 1.3, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } }); });
    $('zout').addEventListener('click', function () { cy.zoom({ level: cy.zoom() / 1.3, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } }); });
    $('zfit').addEventListener('click', fit);
    $('listbtn').addEventListener('click', function () {
      var open = $('listview').hidden; if (open) { $('navview').hidden = true; $('navbtn').setAttribute('aria-pressed', 'false'); navOpen = false; $('transview').hidden = true; $('transbtn').setAttribute('aria-pressed', 'false'); transOpen = false; $('fundview').hidden = true; $('fundbtn').setAttribute('aria-pressed', 'false'); fundOpen = false; }
      $('listview').hidden = !open; this.setAttribute('aria-pressed', open ? 'true' : 'false');
      if (open) { $('drawer').hidden = true; document.body.classList.remove('nodrawer'); }
      else if (current) { $('drawer').hidden = false; } else document.body.classList.add('nodrawer');
    });
    $('listclose').addEventListener('click', function () { $('listbtn').click(); });
    $('suggestnew').href = CONFIG.googleForm || CONFIG.repo + '/issues/new?template=suggest-edit.yml&title=' + encodeURIComponent('New org: ');
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && document.activeElement !== q) clearSelection(); });
    var drops = ['typefilter', 'domainfilter', 'stagefilter', 'soldierfilter', 'resmenu'].map($);
    // Resources menu: shows what is on in its own label, and closes after a pick
    var resItems = ['testbtn', 'fundbtn', 'transbtn', 'learnbtn', 'facbtn'].map($);
    var resLabel = function () {
      var on = resItems.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; });
      setSummary('resmenu', !on.length ? '' : on.length === 1 ? on[0].querySelector('span').textContent : on.length + ' on');
    };
    resItems.forEach(function (b) {
      new MutationObserver(resLabel).observe(b, { attributes: true, attributeFilter: ['aria-pressed'] });
      b.addEventListener('click', function () { $('resmenu').open = false; });
    });
    wireLegend();
    document.addEventListener('click', function (e) { drops.forEach(function (d) { if (d.open && !d.contains(e.target)) d.open = false; }); });
    // size each open menu to the space that's actually there, so it always ends above the bottom bar
    var fitMenu = function (d) {
      var list = d.querySelector('.typelist'); if (!list || !d.open) return;
      if (isPhone()) { list.style.maxHeight = ''; return; }
      var bar = window.innerHeight - 56;   // top of the Legend tab
      list.style.maxHeight = Math.max(160, bar - list.getBoundingClientRect().top - 12) + 'px';
    };
    drops.forEach(function (d) { d.addEventListener('toggle', function () { if (d.open) { drops.forEach(function (o) { if (o !== d) o.open = false; }); fitMenu(d); } }); });
    window.addEventListener('resize', function () { drops.forEach(fitMenu); });
    $('o-compare').addEventListener('click', function () { if (current) toggleCompare(current); });
    $('trayopen').addEventListener('click', function () { renderCompare(); $('compare').hidden = false; });
    $('trayclear').addEventListener('click', function () { compareIds = []; renderTray(); $('compare').hidden = true; if (current) showCard(byId[current]); });
    $('compareclose').addEventListener('click', function () { $('compare').hidden = true; });
    window.addEventListener('hashchange', openFromHash);
  }

  // Desktop: the legend is up for 25 seconds, then tucks into a tab on the left edge. Never while it is being used.
  // Phones start with the tab. Once someone opens it, it stays until they close it.
  function wireLegend() {
    var bar = $('statbar'), tab = $('stattab'), timer;
    [['DoW', false], ['Outside DoW', true]].forEach(function (c) {
      var col = el('div'), ul = el('ul'); col.appendChild(el('h3', 'lgsub', c[0]));
      GROUPS.forEach(function (g) {
        if (!!g.outside !== c[1]) return;
        var li = el('li'), dot = el('span', 'dot'); dot.style.background = g.color; dot.setAttribute('aria-hidden', 'true');
        li.appendChild(dot); li.appendChild(document.createTextNode(g.name)); ul.appendChild(li);
      });
      col.appendChild(ul); $('lggroups').appendChild(col);
    });
    var inUse = function () {
      return bar.contains(document.activeElement) || (matchMedia('(hover: hover)').matches && bar.matches(':hover'));
    };
    var arm = function (ms) { clearTimeout(timer); timer = setTimeout(function () { if (inUse()) arm(5000); else tuck(); }, ms); };
    var tuck = function () { clearTimeout(timer); bar.classList.add('tucked'); tab.hidden = false; };
    var show = function () { clearTimeout(timer); tab.hidden = true; bar.classList.remove('tucked'); };
    $('stathide').addEventListener('click', function () { tuck(); tab.focus({ preventScroll: true }); });
    tab.addEventListener('click', show);
    // an open filter menu needs the same space; on phones a tap on the map also puts the legend away
    document.querySelectorAll('.typefilter').forEach(function (d) { d.addEventListener('toggle', function () { if (d.open) tuck(); }); });
    $('map').addEventListener('pointerdown', function () { if (isPhone()) tuck(); });
    if (isPhone()) tuck(); else { show(); arm(25000); }
  }

  function openFromHash() {
    var m = location.hash.match(/^#\/org\/(elem-[A-Za-z0-9]+)/);
    if (m && byId[m[1]] && m[1] !== current) select(m[1], true);
  }
})();
