/* WayPoint map. Plain JS, no build step. Data: data/waypoint.json (built by pipeline/build_site_data.py). */
(function () {
  'use strict';
  var CONFIG = {
    repo: 'https://github.com/waypoint-ecosystem/waypoint',
    googleForm: 'https://docs.google.com/forms/d/e/1FAIpQLSeY2B34UiSTSNofHdKAoMF0EGXqBSnXF1rICU6DTNqK1G4u9Q/viewform' // project Gmail's suggestion form
  };
  // Applied Systems dark-theme chart colors, one per branch group (canvas cannot read CSS variables)
  var GROUPS = [
    { name: 'Army', color: '#9fb39a' },
    { name: 'Navy / USMC', color: '#86afd0' },
    { name: 'Air Force / Space Force', color: '#e0b166' },
    { name: 'OSD / Joint', color: '#aab3ae' },
    { name: 'Partners', color: '#ee9a9a' }
  ];
  var COLOR = {}; GROUPS.forEach(function (g) { COLOR[g.name] = g.color; });
  var FRESH = {
    verified: ['b-verified', '✓ Verified'], aging: ['b-aging', 'Aging'],
    stale: ['b-stale', '▲ Stale'], unverified: ['b-unverified', '○ Unverified']
  };
  var $ = function (id) { return document.getElementById(id); };
  var el = function (tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  var DATA, byId = {}, cy, hiddenGroups = {}, hiddenTypes = {}, current = null;

  fetch('data/waypoint.json').then(function (r) { return r.json(); }).then(init).catch(function () {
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
    buildChips(); buildTypes(); buildList(); buildGraph(); wireUi();
    document.body.classList.add('nodrawer');
    openFromHash();
  }

  function inverse(rel) {
    return { 'reports to': 'oversees', 'funds': 'funded by', 'runs': 'run by', 'feeds into': 'fed by' }[rel] || rel;
  }

  function buildGraph() {
    var maxDeg = Math.max.apply(null, DATA.nodes.map(function (n) { return n.deg; }));
    var els = DATA.nodes.map(function (n) {
      return { group: 'nodes', data: { id: n.id, label: n.label, color: COLOR[n.group], size: 14 + 46 * Math.sqrt(n.deg / maxDeg), big: n.deg >= 8 ? 1 : 0 }, position: { x: n.x, y: n.y } };
    }).concat(DATA.edges.map(function (e) { return { group: 'edges', data: { id: e.id, source: e.source, target: e.target } }; }));
    cy = cytoscape({
      container: $('map'), elements: els, layout: { name: 'preset' },
      minZoom: 0.08, maxZoom: 3, wheelSensitivity: 0.25, boxSelectionEnabled: false, autoungrabify: true,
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
        { selector: '.hidden', style: { display: 'none' } }
      ]
    });
    cy.on('tap', 'node', function (ev) { select(ev.target.id(), false); });
    cy.on('tap', function (ev) { if (ev.target === cy) clearSelection(); });
    fit();
  }

  function fit() { cy.fit(cy.elements(':visible'), window.innerWidth < 860 ? 16 : 60); }

  function select(id, center) {
    var n = byId[id]; if (!n) return;
    current = id;
    cy.elements().removeClass('faded hot nbr sel');
    var node = cy.getElementById(id), hood = node.closedNeighborhood();
    cy.elements().not(hood).addClass('faded');
    node.connectedEdges().addClass('hot');
    hood.nodes().addClass('nbr'); node.addClass('sel');
    if (center) cy.animate({ center: { eles: node }, zoom: Math.max(cy.zoom(), 0.9) }, { duration: 350 });
    showCard(n);
    if (location.hash !== '#/org/' + id) history.replaceState(null, '', '#/org/' + id);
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
      else if (opts.href) { var a = el('a', null, value); a.href = opts.href; a.target = '_blank'; a.rel = 'noopener'; dd.appendChild(a); }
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
      if (n.poc_email) { var m = el('a', null, n.poc_email); m.href = 'mailto:' + n.poc_email; box.appendChild(el('div')).appendChild(m); }
      if (n.poc_phone) box.appendChild(el('div', 'mono', n.poc_phone));
      add('POC', box, { node: true });
    } else add('POC', '', { empty: 'Not yet listed' });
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
  }

  function suggestUrl(n) {
    if (CONFIG.googleForm) return CONFIG.googleForm;
    var u = CONFIG.repo + '/issues/new?template=suggest-edit.yml';
    if (n) u += '&title=' + encodeURIComponent('Edit: ' + n.name) + '&org=' + encodeURIComponent(n.name + ' (' + n.id + ')');
    return u;
  }

  function buildChips() {
    var wrap = $('chips');
    GROUPS.forEach(function (g) {
      var count = DATA.nodes.filter(function (n) { return n.group === g.name; }).length;
      var b = el('button', 'chip'); b.type = 'button'; b.setAttribute('aria-pressed', 'true');
      var dot = el('span', 'dot'); dot.style.background = g.color; dot.setAttribute('aria-hidden', 'true');
      b.appendChild(dot); b.appendChild(document.createTextNode(g.name)); b.appendChild(el('span', 'n', String(count)));
      b.addEventListener('click', function () {
        var on = b.getAttribute('aria-pressed') === 'true';
        b.setAttribute('aria-pressed', on ? 'false' : 'true');
        if (on) hiddenGroups[g.name] = 1; else delete hiddenGroups[g.name];
        applyFilters();
      });
      wrap.appendChild(b);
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

  function visible(n) { return !hiddenGroups[n.group] && !hiddenTypes[n.type]; }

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
      var open = $('listview').hidden;
      $('listview').hidden = !open; this.setAttribute('aria-pressed', open ? 'true' : 'false');
      if (open) { $('drawer').hidden = true; document.body.classList.remove('nodrawer'); }
      else if (current) { $('drawer').hidden = false; } else document.body.classList.add('nodrawer');
    });
    $('listclose').addEventListener('click', function () { $('listbtn').click(); });
    $('suggestnew').href = CONFIG.googleForm || CONFIG.repo + '/issues/new?template=suggest-edit.yml&title=' + encodeURIComponent('New org: ');
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && document.activeElement !== q) clearSelection(); });
    document.addEventListener('click', function (e) { var d = $('typefilter'); if (d.open && !d.contains(e.target)) d.open = false; });
    window.addEventListener('hashchange', openFromHash);
  }

  function openFromHash() {
    var m = location.hash.match(/^#\/org\/(elem-[A-Za-z0-9]+)/);
    if (m && byId[m[1]] && m[1] !== current) select(m[1], true);
  }
})();
