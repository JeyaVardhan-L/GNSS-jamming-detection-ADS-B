// Every interactive figure. A page places <figure class="fig" data-fig="name">; the loader at the bottom builds it.
(function () {
  'use strict';
  var figures = {};
  var REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---------- helpers ----------
  function setup(node, attrs, kids) {
    Object.keys(attrs || {}).forEach(function (k) {
      if (k.slice(0, 2) === 'on') node.addEventListener(k.slice(2), attrs[k]);
      else if (k === 'text') node.textContent = attrs[k];
      else if (k === 'html') node.innerHTML = attrs[k];
      else node.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { node.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return node;
  }
  function el(tag, attrs, kids) { return setup(document.createElement(tag), attrs, kids); }
  function sv(tag, attrs, kids) { return setup(document.createElementNS('http://www.w3.org/2000/svg', tag), attrs, kids); }
  function btn(label, onclick, pressed) {
    var a = { type: 'button', class: 'btn', text: label, onclick: onclick };
    if (pressed !== undefined) a['aria-pressed'] = String(pressed);
    return el('button', a);
  }
  // a row of toggle buttons; calls pick(value) and keeps aria-pressed right
  function segmented(options, initial, pick) {
    var buttons = options.map(function (o) {
      return btn(o[1], function () {
        buttons.forEach(function (b, i) { b.setAttribute('aria-pressed', String(options[i][0] === o[0])); });
        pick(o[0]);
      }, o[0] === initial);
    });
    return el('div', { class: 'controls' }, buttons);
  }
  function slider(label, min, max, step, value, format, onchange) {
    var out = el('output', { text: format(value) });
    var input = el('input', { type: 'range', min: min, max: max, step: step, value: value, 'aria-label': label });
    input.addEventListener('input', function () { out.textContent = format(+input.value); onchange(+input.value); });
    return el('label', { class: 'slider' }, [el('span', { text: label }), input, out]);
  }
  function stepper(count, show) {
    var i = 0, label = el('span', { class: 'stepper-count' });
    var prev = btn('← Prev', function () { go(i - 1); }), next = btn('Next →', function () { go(i + 1); });
    function go(n) {
      i = Math.max(0, Math.min(count - 1, n));
      label.textContent = (i + 1) + ' / ' + count;
      prev.disabled = i === 0; next.disabled = i === count - 1;
      show(i);
    }
    return { node: el('div', { class: 'controls' }, [prev, label, next]), go: go };
  }
  // ease-out tween between two numbers; jumps straight to the end with reduced motion
  function tween(from, to, set, ms) {
    if (REDUCED || from === to) { set(to); return; }
    var t0 = performance.now();
    function frame(t) {
      var k = Math.max(0, Math.min(1, (t - t0) / (ms || 450))), e = 1 - Math.pow(1 - k, 3);
      set(from + (to - from) * e);
      if (k < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }
  function readout(tag) {
    var body = el('div');
    return { node: el('div', { class: 'readout', 'aria-live': 'polite' }, [el('span', { class: 'tag', text: tag }), body]), body: body };
  }
  function json(path) {
    return fetch(path).then(function (r) { if (!r.ok) throw new Error(r.status + ' ' + path); return r.json(); });
  }
  function fmt(n) { return Math.round(n).toLocaleString('en-US'); }
  function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
  // mouse or touch position in an SVG's viewBox coordinates
  function toView(svg, e) {
    var p = svg.createSVGPoint();
    p.x = e.clientX; p.y = e.clientY;
    return p.matrixTransform(svg.getScreenCTM().inverse());
  }
  // drag an SVG group with pointer or arrow keys; pos is updated in place, then moved() redraws
  function draggable(svg, node, pos, moved) {
    var box = svg.viewBox.baseVal;
    function set(x, y) {
      pos.x = Math.max(10, Math.min(box.width - 10, x));
      pos.y = Math.max(10, Math.min(box.height - 10, y));
      moved();
    }
    node.setAttribute('tabindex', '0');
    node.classList.add('drag');
    node.style.touchAction = 'none';
    node.addEventListener('pointerdown', function (e) { node.setPointerCapture(e.pointerId); e.preventDefault(); });
    node.addEventListener('pointermove', function (e) {
      if (node.hasPointerCapture(e.pointerId)) { var p = toView(svg, e); set(p.x, p.y); }
    });
    node.addEventListener('keydown', function (e) {
      var d = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] }[e.key];
      if (d) { e.preventDefault(); set(pos.x + d[0], pos.y + d[1]); }
    });
  }

  // ---------- map of one day (chapter 00) ----------
  var VIEWS = [['world', 'World', [-180, -60, 180, 75]], ['baltic', 'Baltic', [13, 52, 33, 62]], ['emed', 'East Med', [27, 30, 42, 38]],
    ['black', 'Black Sea', [27, 40, 42, 47]], ['hormuz', 'Hormuz', [50, 22, 60, 29]], ['india', 'North India', [68, 23, 83, 36]]];
  var STATE_VARS = ['--st-few', '--st-clean', '--st-deg', '--st-high'];
  var STATE_NAMES = ['too few aircraft', 'clean', 'degraded 2-10%', 'degraded over 10%'];
  figures.daymap = function (body) {
    return json('assets/data/map.json').then(function (data) {
      var W = 1000, H = 440, view = VIEWS[0], out = readout('Hexagon');
      var cv = el('canvas', { width: W * 2, height: H * 2, role: 'img', 'aria-label': 'Map of hexagons by state' });
      var ctx = cv.getContext('2d');
      function frame() {
        var b = view[2], s = Math.min(W / (b[2] - b[0]), H / (b[3] - b[1]));
        return { s: s, x0: (W - s * (b[2] - b[0])) / 2 - s * b[0], y0: (H - s * (b[3] - b[1])) / 2 + s * b[3] };
      }
      function draw() {
        var f = frame(), r = Math.max(1.1, 0.24 * f.s);
        ctx.setTransform(2, 0, 0, 2, 0, 0);
        ctx.fillStyle = css('--card'); ctx.fillRect(0, 0, W, H);
        ctx.strokeStyle = css('--rule'); ctx.lineWidth = 1;
        for (var x = 0; x < W + H; x += 9) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x - H, H); ctx.stroke(); }
        data.cells.forEach(function (c) {
          var px = f.x0 + f.s * c[0], py = f.y0 - f.s * c[1];
          if (px < -r || px > W + r || py < -r || py > H + r) return;
          ctx.fillStyle = css(STATE_VARS[c[2]]); ctx.fillRect(px - r, py - r, 2 * r, 2 * r);
        });
      }
      function inspect(e) {
        var rect = cv.getBoundingClientRect(), f = frame();
        var mx = (e.clientX - rect.left) * W / rect.width, my = (e.clientY - rect.top) * H / rect.height;
        var lon = (mx - f.x0) / f.s, lat = (f.y0 - my) / f.s, k = Math.cos(lat * Math.PI / 180), best = null, bd = Infinity;
        data.cells.forEach(function (c) {
          var d = Math.pow((c[0] - lon) * k, 2) + Math.pow(c[1] - lat, 2);
          if (d < bd) { bd = d; best = c; }
        });
        var limit = Math.max(0.3, Math.pow(5 / f.s, 2));  // degrees squared: about one hexagon, or a few pixels
        if (!best || bd > limit) { out.body.textContent = 'No coverage here: no aircraft was heard. That is not the same as clean.'; return; }
        out.body.textContent = 'Near ' + best[1].toFixed(1) + '°, ' + best[0].toFixed(1) + '°: ' + best[3] + ' aircraft, ' + best[4] + '% degraded (' + STATE_NAMES[best[2]] + ').';
      }
      cv.addEventListener('click', inspect);
      body.appendChild(segmented(VIEWS.map(function (v) { return [v[0], v[1]]; }), 'world', function (k) {
        view = VIEWS.filter(function (v) { return v[0] === k; })[0];
        draw();
        out.body.textContent = 'Tap the map to read a hexagon.';
      }));
      body.appendChild(cv);
      body.appendChild(el('div', { class: 'legend', html: '<span><i style="background:repeating-linear-gradient(45deg,var(--rule) 0 2px,var(--card) 2px 4px)"></i>no coverage</span>' +
        STATE_NAMES.map(function (n, i) { return '<span><i style="background:var(' + STATE_VARS[i] + ')"></i>' + n + '</span>'; }).join('') }));
      out.body.textContent = 'Tap the map to read a hexagon. Day shown: ' + data.date + ', faulty transponders removed.';
      body.appendChild(out.node);
      draw();
    });
  };

  // ---------- trilateration (chapter 01) ----------
  // small least squares: solve (J'J) x = J'r by Gaussian elimination
  function lstsq(J, r) {
    var n = J[0].length, A = [], i, j, k;
    for (i = 0; i < n; i++) {
      A.push(new Array(n + 1).fill(0));
      for (k = 0; k < J.length; k++) { for (j = 0; j < n; j++) A[i][j] += J[k][i] * J[k][j]; A[i][n] += J[k][i] * r[k]; }
      A[i][i] += 1e-6;
    }
    for (i = 0; i < n; i++) {
      if (Math.abs(A[i][i]) < 1e-9) return null;
      for (k = i + 1; k < n; k++) { var f = A[k][i] / A[i][i]; for (j = i; j <= n; j++) A[k][j] -= f * A[i][j]; }
    }
    var x = new Array(n);
    for (i = n - 1; i >= 0; i--) { var s = A[i][n]; for (j = i + 1; j < n; j++) s -= A[i][j] * x[j]; x[i] = s / A[i][i]; }
    return x;
  }
  figures.trilateration = function (body) {
    var W = 900, H = 460, M = 100;  // toy scale: one drawing unit is 100 m
    var sats = [{ x: 140, y: 90 }, { x: 760, y: 80 }, { x: 470, y: 400 }], rx = { x: 430, y: 220 };
    var clock = 30, solveClock = false;
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, 'aria-label': 'Three satellites and one receiver that can be dragged' });
    var out = readout('Position fix');
    var circles = sats.map(function () { return sv('circle', { class: 's-faint' }); });
    var lines = sats.map(function () { return sv('line', { class: 's-faint' }); });
    function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
    // Gauss-Newton on (x, y, clock bias). Measured range = true range + clock bias.
    function solve() {
      var ranges = sats.map(function (s) { return dist(s, rx) + clock; });
      var x = W / 2, y = H / 2, b = 0;
      for (var it = 0; it < 40; it++) {
        var J = [], r = [];
        for (var i = 0; i < sats.length; i++) {
          var d = Math.max(1e-6, Math.hypot(x - sats[i].x, y - sats[i].y));
          var row = [(x - sats[i].x) / d, (y - sats[i].y) / d];
          if (solveClock) row.push(1);
          J.push(row);
          r.push(ranges[i] - d - b);
        }
        var step = lstsq(J, r);
        if (!step) break;
        x += step[0]; y += step[1];
        if (solveClock) b += step[2];
      }
      return { x: x, y: y, b: b, ranges: ranges };
    }
    function group(name, shape) {
      return sv('g', { 'aria-label': name + ', move with arrow keys', role: 'button' }, [shape, sv('text', { class: 's-text', x: 16, y: 4, text: name })]);
    }
    var satNodes = sats.map(function (s, i) { return group('SAT ' + (i + 1), sv('rect', { class: 's-box', x: -10, y: -10, width: 20, height: 20, rx: 3 })); });
    var rxNode = group('YOU', sv('circle', { class: 's-box-soft', r: 10 }));
    var est = sv('g', {}, [sv('path', { class: 's-bad', d: 'M-9,-9 L9,9 M-9,9 L9,-9' }), sv('text', { class: 's-text-red', x: -14, y: 34, 'text-anchor': 'end', text: 'FIX' })]);
    function draw() {
      var fix = solve();
      sats.forEach(function (s, i) {
        satNodes[i].setAttribute('transform', 'translate(' + s.x + ',' + s.y + ')');
        circles[i].setAttribute('cx', s.x); circles[i].setAttribute('cy', s.y);
        circles[i].setAttribute('r', Math.max(0, fix.ranges[i] - (solveClock ? fix.b : 0)));
        lines[i].setAttribute('x1', s.x); lines[i].setAttribute('y1', s.y); lines[i].setAttribute('x2', rx.x); lines[i].setAttribute('y2', rx.y);
      });
      rxNode.setAttribute('transform', 'translate(' + rx.x + ',' + rx.y + ')');
      est.setAttribute('transform', 'translate(' + fix.x + ',' + fix.y + ')');
      var err = dist(fix, rx) * M;
      out.body.textContent = solveClock
        ? 'Solving for position and clock error together: the fix is ' + fmt(err) + ' m from you. This flat toy has three unknowns (two coordinates and the clock), so three satellites are enough.'
        : 'Treating your clock as perfect: the fix is ' + fmt(err) + ' m from you. Every range is off by the same ' + fmt(clock * M) + ' m, so the circles do not meet at your position.';
    }
    lines.concat(circles).forEach(function (n) { svg.appendChild(n); });
    satNodes.forEach(function (n, i) { svg.appendChild(n); draggable(svg, n, sats[i], draw); });
    svg.appendChild(rxNode); svg.appendChild(est);
    draggable(svg, rxNode, rx, draw);
    body.appendChild(el('div', { class: 'sliders' }, [slider('Your clock error', -60, 60, 1, clock,
      function (v) { return fmt(v * M) + ' m'; }, function (v) { clock = v; draw(); })]));
    body.appendChild(segmented([[0, 'Trust my clock'], [1, 'Solve for clock too']], 0, function (v) { solveClock = !!v; draw(); }));
    body.appendChild(svg); body.appendChild(out.node);
    draw();
  };

  // ---------- jammer power and distance (chapter 02) ----------
  figures.linkbudget = function (body) {
    var F_MHZ = 1575.42, S_DBM = -128.5, CN0 = 45, RC = 1.023e6, Q = 2, LOSE = 28;
    var watts = [0.01, 0.1, 1, 10, 100, 1000], wi = 2, km = 20, alt = 10000, shown = CN0;
    var svg = sv('svg', { viewBox: '0 0 900 150', 'aria-label': 'Effective signal quality against the tracking limit' });
    var bar = sv('rect', { x: 0, y: 44, height: 30, width: 810, class: 's-fill' });
    var out = readout('The numbers');
    function X(v) { return Math.max(0, Math.min(900, v / 50 * 900)); }
    var status = sv('text', { class: 's-text', x: 0, y: 136 });
    [sv('rect', { x: 0, y: 44, width: 900, height: 30, class: 's-box' }), bar,
      sv('line', { class: 's-bad', x1: X(LOSE), x2: X(LOSE), y1: 30, y2: 90 }),
      sv('text', { class: 's-text-sm', x: 0, y: 24, text: 'EFFECTIVE C/N0, 0 TO 50 dB-Hz' }),
      sv('text', { class: 's-text-red', x: X(LOSE) - 4, y: 108, 'text-anchor': 'end', text: 'tracking lost below ' + LOSE }),
      status].forEach(function (n) { svg.appendChild(n); });
    function draw() {
      var pdbm = 10 * Math.log10(watts[wi] * 1000);
      var fspl = 20 * Math.log10(km) + 20 * Math.log10(F_MHZ) + 32.45;
      var j = pdbm - fspl, js = j - S_DBM;
      var horizon = 4.12 * (Math.sqrt(alt) + Math.sqrt(10));
      var seen = km <= horizon;
      var eff = seen ? -10 * Math.log10(Math.pow(10, -CN0 / 10) + Math.pow(10, js / 10) / (Q * RC)) : CN0;
      tween(shown, eff, function (v) { bar.setAttribute('width', X(v)); });
      shown = eff;
      status.textContent = !seen ? 'Beyond the radio horizon: the Earth blocks the jammer.' : eff < LOSE ? 'The receiver loses the satellites.' : eff < 38 ? 'Still tracking, with a worse signal.' : 'Little effect.';
      out.body.innerHTML = '';
      ['path loss = 20·log10(' + km + ' km) + 20·log10(1575.42 MHz) + 32.45 = ' + fspl.toFixed(1) + ' dB',
        'jammer at receiver = ' + pdbm.toFixed(0) + ' dBm − ' + fspl.toFixed(1) + ' = ' + j.toFixed(1) + ' dBm',
        'jammer over signal = ' + j.toFixed(1) + ' − (' + S_DBM + ') = ' + js.toFixed(1) + ' dB',
        'radio horizon from a 10 m mast ≈ ' + horizon.toFixed(0) + ' km'
      ].forEach(function (t) { out.body.appendChild(el('span', { class: 'formula', text: t })); });
    }
    body.appendChild(el('div', { class: 'sliders' }, [
      slider('Jammer power', 0, watts.length - 1, 1, wi, function (v) { return watts[v] + ' W'; }, function (v) { wi = v; draw(); }),
      slider('Distance', 1, 500, 1, km, function (v) { return v + ' km'; }, function (v) { km = v; draw(); }),
      slider('Aircraft altitude', 100, 12000, 100, alt, function (v) { return fmt(v) + ' m'; }, function (v) { alt = v; draw(); })]));
    body.appendChild(svg); body.appendChild(out.node);
    draw();
  };

  // ---------- normal, jammed, spoofed (chapter 03) ----------
  figures.threetracks = function (body) {
    var svg = sv('svg', { viewBox: '0 0 900 300', 'aria-label': 'One flight under three conditions' });
    var out = readout('What happens');
    var MODES = {
      normal: { d: 'M40,210 L860,90', nacp: 'NACp 10', note: 'The reported track follows the real one and the aircraft says it trusts the position.' },
      jam: { d: 'M40,210 L330,168 M610,128 L860,90', nacp: 'NACp 0', note: 'Inside the shaded area the receiver cannot hear the satellites. Stated accuracy falls to 0 and position reports stop or drift. The aircraft knows something is wrong and says so.' },
      spoof: { d: 'M40,210 L330,168 L352,70 Q450,20 548,70 L610,128 L860,90', nacp: 'NACp 10', note: 'The receiver locks onto a counterfeit signal. The reported track leaves the real one, often with an impossible jump, while the aircraft can still claim high accuracy. A map built on NACp alone would call this clean.' }
    };
    var zone = sv('circle', { cx: 470, cy: 150, r: 140, class: 's-fill-soft' });
    var rep = sv('path', { class: 's-line' });
    rep.style.strokeWidth = '3';
    var label = sv('text', { class: 's-text-blue', x: 380, y: 290 });
    [zone, sv('path', { class: 's-faint', d: 'M40,210 L860,90' }), rep, label,
      sv('text', { class: 's-text-sm', x: 40, y: 236, text: 'DOTTED: REAL PATH. SOLID: REPORTED.' })].forEach(function (n) { svg.appendChild(n); });
    function show(k) {
      var m = MODES[k];
      rep.setAttribute('d', m.d);
      zone.style.display = k === 'normal' ? 'none' : '';
      label.textContent = 'reported: ' + m.nacp;
      out.body.textContent = m.note;
    }
    body.appendChild(segmented([['normal', 'Normal'], ['jam', 'Jammed'], ['spoof', 'Spoofed']], 'normal', show));
    body.appendChild(svg); body.appendChild(out.node);
    show('normal');
  };

  // ---------- receivers and line of sight (chapter 04) ----------
  figures.receivers = function (body) {
    var W = 900, H = 320, KM = 2, GROUND = 290, rxs = [150], alt = 10000;  // one drawing unit is 2 km across
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, 'aria-label': 'Ground receivers and the airspace they hear. Tap to add one.' });
    var layer = sv('g'), out = readout('Coverage at this altitude');
    function draw() {
      layer.innerHTML = '';
      var range = 4.12 * (Math.sqrt(alt) + Math.sqrt(10)), half = range / KM, y = GROUND - alt / 12000 * 230;
      var covered = new Array(W).fill(false), start = null, i;
      rxs.forEach(function (x) {
        layer.appendChild(sv('path', { class: 's-faint', d: 'M' + x + ',' + GROUND + ' L' + (x - half) + ',' + y + ' M' + x + ',' + GROUND + ' L' + (x + half) + ',' + y }));
        layer.appendChild(sv('rect', { class: 's-box', x: x - 6, y: GROUND - 12, width: 12, height: 12 }));
        for (var j = Math.max(0, Math.round(x - half)); j < Math.min(W, x + half); j++) covered[j] = true;
      });
      layer.appendChild(sv('line', { class: 's-dash', x1: 0, x2: W, y1: y, y2: y }));
      for (i = 0; i <= W; i++) {
        if (covered[i] && start === null) start = i;
        if (!covered[i] && start !== null) { layer.appendChild(sv('rect', { class: 's-fill', x: start, y: y - 3, width: i - start, height: 6 })); start = null; }
      }
      var share = covered.filter(Boolean).length / W;
      out.body.textContent = rxs.length + ' receiver(s), each reaching about ' + Math.round(range) + ' km for an aircraft at ' + fmt(alt) + ' m. ' +
        Math.round(share * 100) + '% of this ' + fmt(W * KM) + ' km strip is heard. The rest has no data, which says nothing about jamming there.';
    }
    svg.appendChild(sv('line', { class: 's-line', x1: 0, x2: W, y1: GROUND, y2: GROUND }));
    svg.appendChild(sv('text', { class: 's-text-sm', x: 4, y: 312, text: 'GROUND. TAP TO ADD A RECEIVER. HEIGHT IS EXAGGERATED.' }));
    svg.appendChild(layer);
    svg.addEventListener('click', function (e) { rxs.push(toView(svg, e).x); draw(); });
    body.appendChild(el('div', { class: 'sliders' }, [slider('Aircraft altitude', 500, 12000, 100, alt, function (v) { return fmt(v) + ' m'; }, function (v) { alt = v; draw(); })]));
    body.appendChild(el('div', { class: 'controls' }, [btn('Add receiver', function () { rxs.push((rxs.length * 263 + 150) % W); draw(); }), btn('Reset', function () { rxs = [150]; draw(); })]));
    body.appendChild(svg); body.appendChild(out.node);
    draw();
  };

  // ---------- pick a NACp row (chapter 05) ----------
  var NACP = [[11, '3 m'], [10, '10 m'], [9, '30 m'], [8, '92.6 m (0.05 NM)'], [7, '185.2 m (0.1 NM)'], [6, '555.6 m (0.3 NM)'],
    [5, '926 m (0.5 NM)'], [4, '1,852 m (1 NM)'], [3, '3,704 m (2 NM)'], [2, '7,408 m (4 NM)'], [1, '18,520 m (10 NM)'], [0, null]];
  figures.nacp = function (body) {
    return json('assets/data/guide.json').then(function (g) {
      var dist = g.nacp.share_pct, out = readout('This row'), rows = [];
      var tbody = el('tbody', { class: 'rows' });
      NACP.forEach(function (r) {
        var share = (dist[String(r[0])] || 0).toFixed(2) + '%';
        var tr = el('tr', { tabindex: '0', 'aria-selected': 'false' }, [el('td', { text: String(r[0]) }),
          el('td', { text: r[1] ? 'under ' + r[1] : '18,520 m or more, or unknown' }), el('td', { text: share })]);
        function pick() {
          rows.forEach(function (x) { x.setAttribute('aria-selected', String(x === tr)); });
          out.body.textContent = 'NACp ' + r[0] + ': ' + (r[1] ? 'the aircraft states that its true position is, with 95% probability, within ' + r[1] + '. ' : 'the aircraft cannot bound its position error. ') +
            (r[0] < g.thresholds.nacp_below ? 'This project counts it as degraded. ' : 'This project counts it as normal. ') + 'Share of airborne reports on ' + g.nacp.date + ': ' + share + '.';
        }
        tr.addEventListener('click', pick);
        tr.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
        rows.push(tr);
        tbody.appendChild(tr);
      });
      body.appendChild(el('div', { class: 'table-wrap' }, [el('table', {}, [el('thead', {}, [el('tr', {}, [el('th', { text: 'NACp' }),
        el('th', { text: '95% horizontal accuracy' }), el('th', { text: 'Share of reports' })])]), tbody])]));
      body.appendChild(out.node);
      rows[3].click();
    });
  };

  // ---------- threshold sweep against labels (chapter 09) ----------
  figures.sweep = function (body) {
    return json('assets/data/sensitivity.json').then(function (d) {
      var names = { nacp_below: 'NACp cutoff', bad_share: 'Share of reports', min_aircraft: 'Min aircraft', z_min: 'z cutoff', window: 'Baseline days' };
      var out = readout('This setting'), holder = el('div', { class: 'table-wrap' });
      function show(name) {
        var pts = d.sweeps[name], rows = [], maxFa = Math.max.apply(null, pts.map(function (p) { return p.results.all.labels.control_false_alarm_rate; }));
        var tbody = el('tbody', { class: 'rows' });
        pts.forEach(function (p) {
          var a = p.results.all, isDef = p.value === d.defaults[name], fa = a.labels.control_false_alarm_rate;
          var bar = el('span', { 'aria-hidden': 'true', style: 'display:inline-block;height:6px;background:var(--blue);margin-right:8px;width:' + Math.max(2, Math.round(80 * fa / maxFa)) + 'px' });
          var tr = el('tr', { tabindex: '0', 'aria-selected': 'false' }, [el('td', { text: String(p.value) + (isDef ? ' (default)' : '') }),
            el('td', { text: fmt(a.flagged) }), el('td', {}, [bar, document.createTextNode((100 * fa).toFixed(3) + '%')]), el('td', { text: a.labels.recall.toFixed(2) })]);
          function pick() {
            rows.forEach(function (x) { x.setAttribute('aria-selected', String(x === tr)); });
            out.body.textContent = names[name] + ' = ' + p.value + ': ' + fmt(a.flagged) + ' flagged hex-days, ' + a.events + ' events, ' +
              a.labels.control_flagged + ' of them inside the three quiet control regions (' + (100 * fa).toFixed(3) + '% of measured hex-days). Recall over the ' + a.labels.n_scored + ' dated labels: ' + a.labels.recall.toFixed(2) + '.';
          }
          tr.addEventListener('click', pick);
          tr.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
          rows.push(tr); tbody.appendChild(tr);
        });
        holder.innerHTML = '';
        holder.appendChild(el('table', {}, [el('thead', {}, [el('tr', {}, [el('th', { text: names[name] }), el('th', { text: 'Flagged hex-days' }),
          el('th', { text: 'Control false alarms' }), el('th', { text: 'Recall' })])]), tbody]));
        rows[pts.map(function (p) { return p.value; }).indexOf(d.defaults[name])].click();
      }
      body.appendChild(segmented(Object.keys(names).map(function (k) { return [k, names[k]]; }), 'nacp_below', show));
      body.appendChild(holder); body.appendChild(out.node);
      show('nacp_below');
    });
  };

  // ---------- detectors against labels (chapter 17) ----------
  figures.scoreboard = function (body) {
    return json('assets/data/validation.json').then(function (v) {
      var names = { statistics: 'Statistical rule', forest_same_alert_count: 'Forest, same alert count', forest_default_rate: 'Forest, default rate', red_threshold_baseline: 'Plain red threshold' };
      var out = readout('This detector'), rows = [], tbody = el('tbody', { class: 'rows' });
      Object.keys(names).forEach(function (k) {
        var r = v.detectors[k];
        var tr = el('tr', { tabindex: '0', 'aria-selected': 'false' }, [el('td', { text: names[k] }), el('td', { text: fmt(r.alerts) }),
          el('td', { text: Math.round(r.recall * r.n_scored) + ' of ' + r.n_scored }), el('td', { text: (100 * r.control_false_alarm_rate).toFixed(3) + '%' })]);
        function pick() {
          rows.forEach(function (x) { x.setAttribute('aria-selected', String(x === tr)); });
          out.body.textContent = names[k] + ': ' + fmt(r.alerts) + ' alerts over the window. It flagged the labelled Gulf area on ' + Math.round(r.recall * r.n_scored) + ' of ' + r.n_scored +
            ' label days, and raised ' + r.control_flagged + ' alerts in the quiet control regions.';
        }
        tr.addEventListener('click', pick);
        tr.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
        rows.push(tr); tbody.appendChild(tr);
      });
      body.appendChild(el('div', { class: 'table-wrap' }, [el('table', {}, [el('thead', {}, [el('tr', {}, [el('th', { text: 'Detector' }), el('th', { text: 'Alerts' }),
        el('th', { text: 'Label days found' }), el('th', { text: 'Control false alarms' })])]), tbody])]));
      body.appendChild(out.node);
      rows[0].click();
    });
  };

  // ---------- circles from transition points (chapter 12) ----------
  figures.circles = function (body) {
    var W = 860, H = 420, PX = 0.86, CX = W / 2, CY = H / 2, n = 8, noise = 10, scale = 1, full = true, seed = 3;
    var svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': 'Horizon circles around aircraft transition points and the fitted jammer position' });
    var layer = sv('g'), out = readout('Fit');
    function rng(s) { return function () { s |= 0; s = s + 0x6D2B79F5 | 0; var t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
    function horizon(h) { return 4.12 * (Math.sqrt(h) + 3.2); }
    function draw() {
      layer.innerHTML = '';
      var r = rng(seed), pts = [], i, g;
      function gauss() { return Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r()); }
      for (i = 0; i < n; i++) {
        var a = r() * 2 * Math.PI, h = 8000 + r() * 4000, R = horizon(h);
        pts.push({ x: R * scale * Math.cos(a) + noise * gauss(), y: R * scale * Math.sin(a) + noise * gauss(), R: R });
      }
      var best = null, x, y, s, c;
      for (x = -150; x <= 150; x += 6) for (y = -150; y <= 150; y += 6) {
        for (s = full ? 1 : 0.4; s <= 1.001; s += 0.05) {
          c = 0;
          pts.forEach(function (p) { var d = Math.hypot(p.x - x, p.y - y) - s * p.R; c += d * d; });
          if (!best || c < best.c) best = { x: x, y: y, s: s, c: c };
        }
      }
      pts.forEach(function (p) {
        layer.appendChild(sv('circle', { class: 's-faint', cx: CX + p.x * PX, cy: CY - p.y * PX, r: (full ? p.R : p.R * best.s) * PX }));
        layer.appendChild(sv('circle', { class: 's-box', cx: CX + p.x * PX, cy: CY - p.y * PX, r: 4 }));
      });
      layer.appendChild(sv('rect', { class: 's-box-soft', x: CX - 6, y: CY - 6, width: 12, height: 12 }));
      layer.appendChild(sv('text', { class: 's-text-sm', x: CX + 10, y: CY - 10, text: 'TRUE JAMMER' }));
      layer.appendChild(sv('circle', { class: 's-fill', cx: CX + best.x * PX, cy: CY - best.y * PX, r: 5 }));
      layer.appendChild(sv('text', { class: 's-text-blue', x: CX + best.x * PX + 10, y: CY - best.y * PX + 18, text: 'ESTIMATE' }));
      var err = Math.hypot(best.x, best.y);
      out.body.textContent = n + ' transition points, ' + noise + ' km of position noise, jammer reaching ' + Math.round(scale * 100) + '% of its horizon. ' +
        (full ? 'The fit assumes the full horizon.' : 'The fit also solves for how much of the horizon is reached (found ' + Math.round(best.s * 100) + '%).') +
        ' The estimate is ' + Math.round(err) + ' km from the true position.' + (full && scale < 0.9 ? ' The assumption is wrong here, so the estimate is too.' : '');
    }
    body.appendChild(el('div', { class: 'sliders' }, [
      slider('Transition points', 3, 40, 1, n, function (v) { return String(v); }, function (v) { n = v; draw(); }),
      slider('Position noise', 0, 40, 1, noise, function (v) { return v + ' km'; }, function (v) { noise = v; draw(); }),
      slider('Share of horizon reached', 50, 100, 5, 100, function (v) { return v + '%'; }, function (v) { scale = v / 100; draw(); })]));
    body.appendChild(el('div', { class: 'controls' }, [
      btn('Assume full horizon', function (e) { full = true; e.target.setAttribute('aria-pressed', 'true'); e.target.nextSibling.setAttribute('aria-pressed', 'false'); draw(); }, true),
      btn('Fit the share too', function (e) { full = false; e.target.setAttribute('aria-pressed', 'true'); e.target.previousSibling.setAttribute('aria-pressed', 'false'); draw(); }, false),
      btn('New aircraft', function () { seed += 1; draw(); })]));
    body.appendChild(svg); svg.appendChild(layer); body.appendChild(out.node);
    draw();
  };

  // ---------- one case study over the processed days (chapters 13 to 16) ----------
  figures.casestudy = function (body) {
    var fig = body.closest('figure'), names = (fig.getAttribute('data-boxes') || '').split('|').filter(Boolean);
    return json('assets/data/case_studies.json').then(function (d) {
      var study = fig.getAttribute('data-study'), boxes = d.studies[study].boxes, out = readout('This day'), holder = el('div');
      var ctl = d.controls['Contiguous US'];
      function show(name) {
        var b = boxes[name], days = Object.keys(b.per_day), max = 5;
        days.forEach(function (k) { var v = b.per_day[k].degraded_pct; if (v !== null && v > max) max = v; });
        var rows = el('div', { class: 'bars', role: 'list' }), btns = [];
        days.forEach(function (k, i) {
          var v = b.per_day[k], pct = v.degraded_pct, cov = v.coverage;
          var gap = (i > 0 && Math.round((new Date(k) - new Date(days[i - 1])) / 864e5) > 1);
          var bar = el('span', { 'aria-hidden': 'true', style: 'display:inline-block;height:10px;background:' + (pct === null ? 'var(--rule)' : 'var(--blue)') + ';width:' + (pct === null ? 4 : Math.max(2, Math.round(300 * pct / max))) + 'px;margin-right:8px' });
          var row = el('button', { type: 'button', class: 'btn', style: 'display:flex;align-items:center;width:100%;text-align:left;margin:2px 0' }, [
            el('span', { style: 'display:inline-block;width:72px', text: k.slice(5) }), bar, el('span', { text: pct === null ? 'not judged' : pct.toFixed(1) + '%' })]);
          function pick() {
            btns.forEach(function (x) { x.setAttribute('aria-pressed', String(x === row)); });
            out.body.textContent = k + ': ' + (pct === null ? 'no hexagon here had enough aircraft to judge, so nothing can be said.' :
              pct.toFixed(1) + '% of aircraft in judged hexagons were degraded, ' + v.red_hexes + ' of ' + v.judged_hexes + ' judged hexagons were red.') +
              (cov ? ' Coverage: ' + cov.no_coverage_pct + '% of the box heard nothing, ' + cov.too_few_pct + '% too few aircraft, ' + cov.judged_pct + '% judged.' : '') +
              (pct === null ? ' Spoofing cannot be assessed here.' : v.suspected_spoofing_hexes === null ? ' Spoofing scan not run on this day.' : ' Suspected spoofing hexagons: ' + v.suspected_spoofing_hexes + '.') + (v.jump_aircraft_full_res === null ? '' : ' Aircraft with an impossible-speed jump in full-resolution tracks: ' + v.jump_aircraft_full_res + '.') + ' Contiguous US control that day: ' + (ctl[k] === null ? 'n/a' : ctl[k].toFixed(1) + '%') + '.' +
              (k > '2025-07' ? ' This day stands alone: the detector has no 7-day history for it.' : '');
          }
          row.addEventListener('click', pick);
          if (gap) rows.appendChild(el('p', { class: 's-text-sm', text: 'DAYS BETWEEN THESE WERE NOT PROCESSED. THEY ARE NOT CLEAN, THEY ARE UNKNOWN.' }));
          btns.push(row); rows.appendChild(row);
        });
        holder.innerHTML = ''; holder.appendChild(rows); btns[0].click();
      }
      if (names.length > 1) body.appendChild(segmented(names.map(function (n) { return [n, n]; }), names[0], show));
      body.appendChild(holder); body.appendChild(out.node);
      show(names[0]);
    });
  };

  // ---------- calendar of processed and unsampled days (chapter 19) ----------
  figures.calendar = function (body) {
    return json('assets/data/trends.json').then(function (d) {
      var out = readout('This day'), grid = el('div', { role: 'group', 'aria-label': 'Calendar, one square per day', style: 'display:grid;grid-template-columns:48px repeat(7,minmax(0,1fr));gap:2px;max-width:560px' });
      var max = 1; d.calendar.forEach(function (c) { if (c.red_share > max) max = c.red_share; });
      var cells = d.calendar, first = new Date(cells[0].day + 'T00:00:00Z'), pad = (first.getUTCDay() + 6) % 7, i, row = -1;
      ['', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].forEach(function (t) { grid.appendChild(el('span', { class: 's-text-sm', text: t })); });
      for (i = -pad; i < cells.length; i++) {
        if ((i + pad) % 7 === 0) {
          var mon = new Date(first.getTime() + i * 864e5).toISOString().slice(5, 10);
          grid.appendChild(el('span', { class: 's-text-sm', text: mon }));
        }
        if (i < 0) { grid.appendChild(el('span')); continue; }
        (function (c) {
          var on = c.state === 'processed';
          var shade = on ? 'background:color-mix(in srgb,var(--blue) ' + Math.round(12 + 80 * (c.red_share || 0) / max) + '%,var(--card));border:1px solid var(--blue)'
            : 'background:repeating-linear-gradient(45deg,var(--rule) 0 2px,var(--card) 2px 4px);border:1px solid var(--rule)';
          var b = el('button', { type: 'button', style: 'height:22px;padding:0;cursor:pointer;' + shade, 'aria-label': c.day + (on ? ', processed, ' + c.red_share + ' percent of judged hexagons red' : ', not sampled') });
          b.addEventListener('click', function () {
            out.body.textContent = c.day + (on ? ': processed. ' + c.red_hexes + ' of ' + c.judged_hexes + ' judged hexagons were red (' + c.red_share + '%).'
              : ': not sampled. Nobody looked at this day, so it is unknown, not clean.');
          });
          grid.appendChild(b);
        })(cells[i]);
      }
      body.appendChild(grid);
      body.appendChild(el('div', { class: 'legend', html: '<span><i style="background:repeating-linear-gradient(45deg,var(--rule) 0 2px,var(--card) 2px 4px)"></i>not sampled (unknown)</span><span><i style="background:var(--blue)"></i>processed, darker means more red hexagons</span>' }));
      body.appendChild(out.node);
      out.body.textContent = 'Pick a square. Hatched squares were never processed.';
    });
  };

  // ---------- how long events last (chapter 19) ----------
  figures.durations = function (body) {
    return json('assets/data/trends.json').then(function (d) {
      var hist = d.durations.days, keys = Object.keys(hist), max = 1, out = readout('Duration');
      keys.forEach(function (k) { if (hist[k] > max) max = hist[k]; });
      var list = el('div', { role: 'list' });
      keys.forEach(function (k) {
        var row = el('button', { type: 'button', class: 'btn', style: 'display:flex;align-items:center;width:100%;text-align:left;margin:2px 0' }, [
          el('span', { style: 'display:inline-block;width:72px', text: k + (k === '1' ? ' day' : ' days') }),
          el('span', { 'aria-hidden': 'true', style: 'display:inline-block;height:10px;background:var(--blue);margin-right:8px;width:' + Math.round(260 * hist[k] / max) + 'px' }),
          el('span', { text: String(hist[k]) })]);
        row.addEventListener('click', function () {
          out.body.textContent = hist[k] + ' events lasted ' + k + (k === '1' ? ' day' : ' days') + '. In total ' + d.durations.touching_block_edge + ' of ' + d.durations.events +
            ' events touch the first or last day of a block, so their true length is at least what is shown. The sample has one block of 11 days and one single day.';
        });
        list.appendChild(row);
      });
      body.appendChild(list); body.appendChild(out.node);
      out.body.textContent = 'Pick a bar.';
    });
  };

  // ---------- events per sampled week by region (chapter 19) ----------
  figures.weekly = function (body) {
    return json('assets/data/trends.json').then(function (d) {
      var regions = Object.keys(d.events_per_week), holder = el('div'), out = readout('This week');
      function show(name) {
        var weeks = d.events_per_week[name], rows = el('div', { role: 'list' });
        Object.keys(weeks).forEach(function (wk) {
          var w = weeks[wk];
          var row = el('button', { type: 'button', class: 'btn', style: 'display:flex;gap:12px;width:100%;text-align:left;margin:2px 0' }, [
            el('span', { style: 'display:inline-block;width:96px', text: 'week of ' + wk.slice(5) }),
            el('span', { text: w.events + ' events in ' + w.days + ' sampled ' + (w.days === 1 ? 'day' : 'days') })]);
          row.addEventListener('click', function () {
            out.body.textContent = name + ', week starting ' + wk + ': ' + w.events + ' events started in ' + w.days + ' processed days of the 7, ' + w.per_day +
              ' per processed day. The other ' + (7 - w.days) + ' days were not sampled, so a low count here can mean fewer days looked at.';
          });
          rows.appendChild(row);
        });
        holder.innerHTML = ''; holder.appendChild(rows);
        out.body.textContent = 'Pick a week.';
      }
      body.appendChild(segmented(regions.map(function (r) { return [r, r]; }), regions[0], show));
      body.appendChild(holder); body.appendChild(out.node);
      show(regions[0]);
    });
  };

  // ---------- ledger of fixed, gap and risk (chapter 20) ----------
  figures.ledger = function (body) {
    return json('assets/data/ledger.json').then(function (d) {
      var holder = el('div'), out = readout('Item'), names = { all: 'All', fixed: 'Fixed', gap: 'Gap', risk: 'Risk' };
      function show(kind) {
        var rows = el('div', { role: 'list' });
        d.items.filter(function (i) { return kind === 'all' || i.status === kind; }).forEach(function (i) {
          var row = el('button', { type: 'button', class: 'btn', style: 'display:flex;gap:12px;width:100%;text-align:left;margin:2px 0' }, [
            el('span', { style: 'display:inline-block;width:56px;color:var(--blue)', text: names[i.status] }), el('span', { text: i.title })]);
          row.addEventListener('click', function () {
            out.body.innerHTML = '';
            out.body.appendChild(el('p', { text: i.what }));
            out.body.appendChild(el('p', { text: i.limit }));
            out.body.appendChild(el('p', { class: 's-text-sm', text: 'Where: ' + i.where }));
          });
          rows.appendChild(row);
        });
        holder.innerHTML = ''; holder.appendChild(rows);
        out.body.textContent = 'Pick an item.';
      }
      body.appendChild(segmented(Object.keys(names).map(function (k) { return [k, names[k]]; }), 'all', show));
      body.appendChild(holder); body.appendChild(out.node);
      show('all');
    });
  };

  // ---------- step through the commands (chapter 21) ----------
  figures.runbook = function (body) {
    return json('assets/data/runbook.json').then(function (steps) {
      var title = el('h4'), pre = el('pre', { tabindex: '0', style: 'overflow-x:auto;margin:8px 0' }), copy = btn('Copy commands', function () {}),
        out = readout('Expect'), cost = el('p', { class: 's-text-sm' }), current = 0;
      var st = stepper(steps.length, function (i) {
        current = i;
        title.textContent = (i + 1) + '. ' + steps[i].title;
        pre.textContent = steps[i].cmd.join('\n');
        out.body.textContent = steps[i].expect;
        cost.textContent = 'Cost: ' + steps[i].cost;
        copy.textContent = 'Copy commands';
      });
      copy.addEventListener('click', function () {
        var text = steps[current].cmd.join('\n');
        if (navigator.clipboard) navigator.clipboard.writeText(text).then(function () { copy.textContent = 'Copied'; }, function () { copy.textContent = 'Select the text and copy'; });
        else copy.textContent = 'Select the text and copy';
      });
      body.appendChild(st.node); body.appendChild(title); body.appendChild(pre); body.appendChild(copy); body.appendChild(out.node); body.appendChild(cost);
      st.go(0);
    });
  };

  // ---------- related work (chapter 22) ----------
  figures.related = function (body) {
    return json('assets/data/ledger.json').then(function (d) {
      var out = readout('Work'), opts = d.related.map(function (r, i) { return [String(i), r.name]; });
      function show(k) {
        var r = d.related[+k];
        out.body.innerHTML = '';
        [['Citation', r.cite], ['What it does', r.does], ['What I read', r.read], ['Against this project', r.versus]].forEach(function (p) {
          out.body.appendChild(el('p', {}, [el('strong', { text: p[0] + ': ' }), p[1]]));
        });
      }
      body.appendChild(segmented(opts, '0', show)); body.appendChild(out.node);
      show('0');
    });
  };

  // ---------- glossary (glossary.html) ----------
  figures.glossary = function (body) {
    return json('assets/data/glossary.json').then(function (terms) {
      var input = el('input', { type: 'search', class: 'field', placeholder: 'Search terms', 'aria-label': 'Search terms', style: 'width:100%;box-sizing:border-box;margin-bottom:12px' }),
        list = el('dl'), count = el('p', { class: 's-text-sm' });
      function show() {
        var q = input.value.toLowerCase(), n = 0;
        list.innerHTML = '';
        terms.forEach(function (t) {
          if (q && (t.term + ' ' + t.def).toLowerCase().indexOf(q) < 0) return;
          n++;
          list.appendChild(el('dt', { style: 'font:500 13px var(--mono);margin-top:14px' }, [el('a', { href: t.ch, text: t.term })]));
          list.appendChild(el('dd', { style: 'margin:2px 0 0;font-size:16px', text: t.def }));
        });
        count.textContent = n + ' of ' + terms.length + ' terms';
        if (!n) list.appendChild(el('p', { text: 'No term matches.' }));
      }
      input.addEventListener('input', show);
      body.appendChild(input); body.appendChild(count); body.appendChild(list);
      show();
    });
  };

  // ---------- pipeline funnel (chapter 06) ----------
  figures.pipeline = function (body) {
    return json('assets/data/guide.json').then(function (g) {
      var n = g.numbers;
      function num(s) { return typeof s === 'number' ? s : /million/.test(s) ? parseFloat(s) * 1e6 : parseFloat(String(s).replace(/,/g, '')); }
      var stages = [
        ['Parse', num(n.rows_day), 'reports kept at one per aircraft per minute, ' + n.rows_day + ' rows from ' + n.aircraft_day + ' aircraft.'],
        ['Bin', num(n.hexes_seen), 'hexagons that at least one report fell in (' + n.hexes_seen + ' of ' + n.hexes_world + ', ' + n.seen_share + ' of the Earth).'],
        ['Judge', num(n.judged), 'hexagons with enough aircraft to be judged (' + n.judged + '). The rest stay grey.'],
        ['Clean', num(n.red), 'red hexagons after faulty aircraft are removed: ' + n.red + ', down from ' + n.red_before + ' with them in (' + n.faulty + ' aircraft removed).'],
        ['Keep', num(n.events), 'events over the ' + n.n_days + ' processed days (' + n.events + '). Only the compact tables are kept; the raw day is deleted.']
      ];
      var W = 900, H = 230, svg = sv('svg', { viewBox: '0 0 ' + W + ' ' + H, 'aria-label': 'Counts at each pipeline stage on a logarithmic scale' }), out = readout('Stage'), rows = [];
      var max = Math.log10(stages[0][1]);
      stages.forEach(function (s, i) {
        var y = 14 + i * 42, w = Math.max(6, Math.log10(Math.max(1, s[1])) / max * 640);
        var bar = sv('rect', { x: 150, y: y, width: w, height: 26, class: 's-box-soft' });
        var label = sv('text', { class: 's-text', x: 0, y: y + 18, text: (i + 1) + '  ' + s[0] });
        var val = sv('text', { class: 's-text-sm', x: 150 + w + 8, y: y + 18, text: fmt(s[1]) });
        rows.push([bar, label]);
        [bar, label, val].forEach(function (x) { svg.appendChild(x); });
      });
      svg.appendChild(sv('text', { class: 's-text-sm', x: 150, y: H - 4, text: 'LOGARITHMIC SCALE: EACH STEP IS A DIFFERENT KIND OF THING, SO COMPARE THE ORDER OF MAGNITUDE' }));
      var st = stepper(stages.length, function (i) {
        rows.forEach(function (r, k) { r[0].setAttribute('class', k === i ? 's-fill' : 's-box-soft'); });
        out.body.textContent = stages[i][0] + ': ' + stages[i][2];
      });
      body.appendChild(st.node); body.appendChild(svg); body.appendChild(out.node);
      st.go(0);
    });
  };

  // ---------- leave-one-out (chapter 07) ----------
  figures.faulty = function (body) {
    var N = 8, bad = [true, false, false, false, false, false, false, false], FB = 0.6, FP = 0.10;
    var svg = sv('svg', { viewBox: '0 0 900 150', 'aria-label': 'Aircraft in one hexagon, click to mark as degraded' }), out = readout('Verdict');
    var nodes = [], labels = [];
    function draw() {
      var verdict = [];
      bad.forEach(function (b, i) {
        var peers = bad.filter(function (x, k) { return k !== i && x; }).length / (N - 1);
        verdict[i] = !b ? 'good' : peers <= FP ? 'faulty' : 'regional';
        var c = nodes[i];
        c.setAttribute('class', verdict[i] === 'good' ? 's-box-soft drag' : verdict[i] === 'faulty' ? 's-bad drag' : 's-fill drag');
        c.setAttribute('aria-label', 'Aircraft ' + (i + 1) + ', ' + (b ? 'degraded' : 'normal') + ', ' + verdict[i] + '. Press to toggle.');
        c.setAttribute('aria-pressed', String(b));
        labels[i].style.fill = verdict[i] === 'regional' ? '#fff' : '';
      });
      var nb = bad.filter(Boolean).length, f = verdict.filter(function (v) { return v === 'faulty'; }).length;
      out.body.innerHTML = '';
      out.body.appendChild(el('span', { class: 'formula', text: nb + ' of ' + N + ' aircraft degraded. Each is judged against the other ' + (N - 1) + '.' }));
      bad.forEach(function (b, i) {
        if (!b) return;
        var peers = bad.filter(function (x, k) { return k !== i && x; }).length;
        out.body.appendChild(el('span', { class: 'formula', text: 'Aircraft ' + (i + 1) + ': peers degraded ' + peers + ' of ' + (N - 1) + ' = ' + Math.round(100 * peers / (N - 1)) + '%, limit ' + Math.round(100 * FP) + '% → ' + verdict[i] }));
      });
      out.body.appendChild(el('p', { text: f ? f + ' aircraft would be removed as faulty. The hexagon is then judged on the rest.' : nb ? 'Nothing is removed. Aircraft that are bad together are treated as real interference.' : 'Everything normal.' }));
    }
    for (var i = 0; i < N; i++) (function (i) {
      var g = sv('g', { role: 'button', tabindex: '0', transform: 'translate(' + (80 + i * 106) + ',60)' }, [sv('circle', { r: 28, cx: 0, cy: 0 }), sv('text', { class: 's-text-sm', 'text-anchor': 'middle', y: 4, text: String(i + 1) })]);
      var circle = g.firstChild; circle.setAttribute('class', 's-box-soft');
      nodes.push(circle); labels.push(g.lastChild);
      function flip() { bad[i] = !bad[i]; draw(); }
      g.addEventListener('click', flip);
      g.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); } });
      svg.appendChild(g);
    })(i);
    svg.appendChild(sv('text', { class: 's-text-sm', x: 0, y: 140, text: 'CLICK AN AIRCRAFT TO MARK IT DEGRADED. RED OUTLINE = LOOKS FAULTY. BLUE = BAD TOGETHER WITH ITS PEERS.' }));
    body.appendChild(svg); body.appendChild(out.node);
    draw();
  };

  // ---------- robust z-score (chapter 08) ----------
  figures.zscore = function (body) {
    var past = [3, 4, 2, 5, 3, 6, 4], today = 28, Z = 4, MINPCT = 10, MINJUMP = 10, FLOOR = 3.0;
    var svg = sv('svg', { viewBox: '0 0 900 200', 'aria-label': 'Seven days of history and today' }), out = readout('The calculation');
    function med(a) { var s = a.slice().sort(function (x, y) { return x - y; }), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
    function draw() {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      var m = med(past), mad = med(past.map(function (v) { return Math.abs(v - m); })), sigma = Math.max(1.4826 * mad, FLOOR), z = (today - m) / sigma;
      var flagged = z >= Z && today >= MINPCT && today - m >= MINJUMP;
      var vals = past.concat([today]);
      vals.forEach(function (v, i) {
        var h = v / 100 * 150, isT = i === past.length;
        svg.appendChild(sv('rect', { x: 20 + i * 100, y: 170 - h, width: 70, height: h, class: isT ? (flagged ? 's-fill-red' : 's-fill') : 's-fill-soft' }));
        svg.appendChild(sv('text', { class: 's-text-sm', x: 20 + i * 100 + 35, y: 188, 'text-anchor': 'middle', text: isT ? 'today' : 'day −' + (past.length - i) }));
      });
      svg.appendChild(sv('line', { class: 's-dash', x1: 0, x2: 900, y1: 170 - m / 100 * 150, y2: 170 - m / 100 * 150 }));
      svg.appendChild(sv('text', { class: 's-text-sm', x: 4, y: 164 - m / 100 * 150, text: 'own median ' + m.toFixed(1) + '%' }));
      out.body.innerHTML = '';
      ['median of the last 7 days = ' + m.toFixed(1) + '%', 'MAD (median distance from the median) = ' + mad.toFixed(1) + ', sigma = max(1.4826 × MAD, ' + FLOOR.toFixed(1) + ') = ' + sigma.toFixed(2),
        'z = (' + today + ' − ' + m.toFixed(1) + ') / ' + sigma.toFixed(2) + ' = ' + z.toFixed(1) + '   (need ' + Z + ')',
        'level ' + today + '% (need ' + MINPCT + '%), ' + (today - m).toFixed(1) + ' points above own median (need ' + MINJUMP + ')'].forEach(function (t) { out.body.appendChild(el('span', { class: 'formula', text: t })); });
      out.body.appendChild(el('p', { text: flagged ? 'All three conditions hold: this hexagon-day is flagged.' : 'Not flagged: at least one condition fails.' }));
    }
    body.appendChild(el('div', { class: 'sliders' }, [
      slider('Today, % of aircraft degraded', 0, 100, 1, today, function (v) { return v + '%'; }, function (v) { today = v; draw(); }),
      slider('Normal level of the past week', 0, 100, 1, 4, function (v) { return v + '%'; }, function (v) { past = [-1, 0, 1, -1, 1, 0, 2].map(function (d) { return Math.max(0, Math.min(100, v + d)); }); draw(); })]));
    body.appendChild(svg); body.appendChild(out.node);
    draw();
  };

  // ---------- impossible jump (chapter 11) ----------
  figures.jump = function (body) {
    var km = 15, s = 60, MAXKT = 1000, MINKM = 10, MAXKM = 3000, MAXS = 300;
    var out = readout('Check'), svg = sv('svg', { viewBox: '0 0 900 90', 'aria-label': 'Implied speed against the limit' });
    var bar = sv('rect', { x: 0, y: 30, height: 26, class: 's-fill' });
    function X(v) { return Math.min(900, v / 3000 * 900); }
    [sv('rect', { x: 0, y: 30, width: 900, height: 26, class: 's-box' }), bar, sv('line', { class: 's-bad', x1: X(MAXKT), x2: X(MAXKT), y1: 16, y2: 70 }),
      sv('text', { class: 's-text-red', x: X(MAXKT) + 6, y: 84, text: 'limit 1,000 kt' }), sv('text', { class: 's-text-sm', x: 0, y: 14, text: 'IMPLIED SPEED, 0 TO 3,000 KNOTS' })].forEach(function (x) { svg.appendChild(x); });
    function draw() {
      var kt = km / 1.852 / (s / 3600);
      bar.setAttribute('width', X(kt));
      var inRange = km >= MINKM && km <= MAXKM && s <= MAXS, hit = inRange && kt > MAXKT;
      out.body.innerHTML = '';
      ['implied speed = ' + km + ' km / 1.852 / (' + s + ' s / 3600) = ' + fmt(kt) + ' kt'].forEach(function (t) { out.body.appendChild(el('span', { class: 'formula', text: t })); });
      out.body.appendChild(el('p', { text: km < MINKM ? 'Under 10 km: ignored as ordinary position noise.' : km > MAXKM ? 'Over 3,000 km: excluded. This is two aircraft sharing one address, not a moved position.' : s > MAXS ? 'More than 5 minutes apart: not consecutive, so no verdict.' : hit ? 'Faster than any civil aircraft: this step counts as a jump.' : 'Plausible: no jump.' }));
    }
    body.appendChild(el('div', { class: 'sliders' }, [
      slider('Distance between two reports', 1, 3500, 1, km, function (v) { return fmt(v) + ' km'; }, function (v) { km = v; draw(); }),
      slider('Time between them', 5, 400, 5, s, function (v) { return v + ' s'; }, function (v) { s = v; draw(); })]));
    body.appendChild(svg); body.appendChild(out.node);
    draw();
  };

  // ---------- forest against rule (chapter 09) ----------
  figures.overlap = function (body) {
    return json('assets/data/compare_ml.json').then(function (d) {
      var groups = [['both', 'Both flag it'], ['statistics_only', 'Only the statistical rule'], ['forest_only', 'Only the forest']], out = readout('Who flags what');
      var total = d.shared + d.statistics_only.count + d.forest_only.count, svg = sv('svg', { viewBox: '0 0 900 70', 'aria-label': 'Hexagon-days flagged by each detector' }), x = 0, rects = [];
      groups.forEach(function (g, i) {
        var w = d[g[0]].count / total * 900, r = sv('rect', { x: x, y: 10, width: w, height: 36, class: 's-box-soft' });
        rects.push(r); svg.appendChild(r);
        svg.appendChild(sv('text', { class: 's-text-sm', x: x + 6, y: 64, text: d[g[0]].count + '' }));
        x += w;
      });
      function show(k) {
        var g = d[k];
        rects.forEach(function (r, i) { r.setAttribute('class', groups[i][0] === k ? 's-fill' : 's-box-soft'); });
        out.body.innerHTML = '';
        [['Hexagon-days', g.count], ['Median share degraded', g.median_pct_degraded + '%'], ['Median points above own normal', g.median_points_above_own_normal], ['Median aircraft', g.median_aircraft],
          ['Usually degraded already', Math.round(100 * g.share_usually_degraded) + '%']].forEach(function (p) { out.body.appendChild(el('span', { class: 'formula', text: p[0] + ': ' + p[1] })); });
      }
      body.appendChild(segmented(groups.map(function (g) { return [g[0], g[1]]; }), 'both', show));
      body.appendChild(svg); body.appendChild(out.node);
      show('both');
    });
  };

  // ---------- loader ----------
  function fail(body, err) {
    body.innerHTML = '';
    body.appendChild(el('p', { class: 'fig-error', text: 'This figure failed to load.' }));
    if (window.console) console.warn(err);
  }
  document.querySelectorAll('figure[data-fig]').forEach(function (fig) {
    var body = fig.querySelector('.fig-body');
    body.innerHTML = '';  // drop the no-JavaScript notice
    try {
      var p = figures[fig.getAttribute('data-fig')](body);
      if (p && p.catch) p.catch(function (e) { fail(body, e); });
    } catch (e) { fail(body, e); }
  });
})();
