/* ==========================================================================
   Signal field — one neural network drawn down the whole page, behind the
   content. A few input nodes sit at the head of the page; each layer below
   widens the graph out and the last layers narrow to a few output nodes at
   the foot. Hairline edges, ink-white pulses that travel down the layers and
   branch at nodes; scrolling sends new pulses in from the visible top.
   The canvas is a fixed viewport window onto the page-sized graph, so cost
   stays flat however long the page is. Static under reduced motion.
   ========================================================================== */
(function () {
  'use strict';

  var doc = document;
  var root = doc.documentElement;
  if (!doc.body) return;
  var reduceMQ = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;

  var canvas = doc.createElement('canvas');
  canvas.id = 'flow-field';
  canvas.setAttribute('aria-hidden', 'true');
  doc.body.insertBefore(canvas, doc.body.firstChild);
  var ctx = canvas.getContext('2d');
  if (!ctx) return;

  var INK = '245,242,237';
  var W = 0, H = 0, DPR = 1, docH = 0;
  var layers = [], pulses = [];
  var maxPulses = 56;
  var energy = 0, emit = 0;
  var scrollY = 0, lastScrollY = 0;
  var running = false, raf = 0, lastT = 0, resizeTimer = 0;

  function rand(a, b) { return a + Math.random() * (b - a); }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function rgba(a) { return 'rgba(' + INK + ',' + a.toFixed(3) + ')'; }
  function reduced() { return !!(reduceMQ && reduceMQ.matches); }

  /* ---------- graph: layers stacked down the document ---------- */
  function build() {
    W = Math.max(1, window.innerWidth);
    H = Math.max(1, window.innerHeight);
    DPR = Math.min(window.devicePixelRatio || 1, 1.6);
    canvas.width = Math.round(W * DPR);
    canvas.height = Math.round(H * DPR);
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);

    layers = [];
    pulses.length = 0;

    docH = Math.max(root.scrollHeight, doc.body.scrollHeight, H);

    /* the graph starts just past the hero (or under the top bar) and ends near the foot */
    var heroEl = doc.querySelector('#hero');
    var startY = heroEl ? (heroEl.offsetTop + heroEl.offsetHeight - 14) : 92;
    var endY = Math.max(startY + H * 0.55, docH - 92);

    var gap = clamp(H * 0.46, 280, 430);
    var count = clamp(Math.round((endY - startY) / gap) + 1, 5, 40);
    var maxN = W < 640 ? 5 : W < 1024 ? 8 : 10;
    var padX = Math.max(26, W * 0.055);
    var spanX = W - padX * 2;

    for (var i = 0; i < count; i++) {
      var t = i / (count - 1);
      /* few nodes at the head, full width mid-page, few output nodes at the foot */
      var bell = Math.pow(Math.sin(Math.PI * t), 0.72);
      var n = Math.max(2, Math.round(3 + (maxN - 3) * bell));
      var ly = startY + (endY - startY) * t + rand(-1, 1) * gap * 0.04;
      var L = { i: i, y: ly, nodes: [], out: [], skip: [] };
      for (var k = 0; k < n; k++) {
        var fx = n === 1 ? 0.5 : k / (n - 1);
        L.nodes.push({
          x: padX + spanX * fx + rand(-1, 1) * (spanX / Math.max(2, n)) * 0.15,
          y: ly + rand(-1, 1) * gap * (n > 3 ? 0.09 : 0.015),
          layer: i,
          flare: 0,
          out: []
        });
      }
      layers.push(L);
    }

    function nearest(list, a, n) {
      return list.slice().sort(function (p, q) {
        return (Math.abs(p.x - a.x) + Math.abs(p.y - a.y) * 0.35) -
               (Math.abs(q.x - a.x) + Math.abs(q.y - a.y) * 0.35);
      }).slice(0, n);
    }

    for (var c = 0; c < count - 1; c++) {
      var A = layers[c], B = layers[c + 1];
      for (var j = 0; j < A.nodes.length; j++) {
        var a = A.nodes[j];
        var picks = nearest(B.nodes, a, 3);
        var num = Math.random() < 0.44 ? 2 : 1;
        for (var m = 0; m < num && m < picks.length; m++) addEdge(a, picks[m], A, false);
        if (c + 2 < count && Math.random() < 0.2) {
          var far = nearest(layers[c + 2].nodes, a, 1)[0];
          if (far) addEdge(a, far, A, true);
        }
      }
    }
  }

  function addEdge(a, b, L, skip) {
    var dx = b.x - a.x, dy = b.y - a.y;
    var len = Math.sqrt(dx * dx + dy * dy) || 1;
    var bend = rand(-1, 1) * len * 0.085;
    var e = {
      a: a, b: b,
      mx: (a.x + b.x) / 2 - (dy / len) * bend,
      my: (a.y + b.y) / 2 + (dx / len) * bend,
      len: len
    };
    a.out.push(e);
    (skip ? L.skip : L.out).push(e);
  }

  function layerNear(y) {
    var best = 0, bd = Infinity;
    for (var i = 0; i < layers.length; i++) {
      var d = Math.abs(layers[i].y - y);
      if (d < bd) { bd = d; best = i; }
    }
    return best;
  }

  /* ---------- pulses: one signal travelling an edge, branching at nodes ---------- */
  function spawn(li) {
    if (pulses.length >= maxPulses) return;
    if (li === undefined) {
      var top = layerNear(scrollY - 40);
      var bot = Math.max(top + 1, layerNear(scrollY + H * 0.82));
      li = Math.floor(rand(top, Math.max(top + 0.99, bot)));
    }
    li = clamp(li, 0, layers.length - 2);
    var L = layers[li];
    if (!L) return;
    for (var tries = 0; tries < 6; tries++) {
      var nd = L.nodes[Math.floor(Math.random() * L.nodes.length)];
      if (nd.out.length) {
        pulses.push({
          e: nd.out[Math.floor(Math.random() * nd.out.length)],
          t: 0,
          depth: li,
          speed: rand(0.85, 1.35)
        });
        return;
      }
    }
  }

  function step(dt) {
    energy *= Math.exp(-dt / 0.42);
    if (energy < 0.002) energy = 0;

    var speed = 1 + energy * 2.4;
    if (pulses.length < maxPulses) {
      emit += dt * (2.6 + energy * 30);
      while (emit >= 1) {
        emit -= 1;
        if (energy > 0.04 && Math.random() < 0.72) {
          /* bursts enter from the top of what is on screen, so they cascade down with the scroll */
          spawn(clamp(layerNear(scrollY - 30) + (Math.random() < 0.65 ? 0 : 1), 0, layers.length - 2));
        } else {
          spawn();
        }
      }
    } else {
      emit = 0;
    }

    for (var i = pulses.length - 1; i >= 0; i--) {
      var p = pulses[i];
      p.t += (p.speed * speed * dt * 155) / p.e.len;
      if (p.t >= 1) {
        var node = p.e.b;
        node.flare = 1;
        var outs = node.out;
        p.depth++;
        if (!outs.length || p.depth >= layers.length - 1) { pulses.splice(i, 1); continue; }
        p.e = outs[Math.floor(Math.random() * outs.length)];
        p.t = 0;
        if (outs.length > 1 && Math.random() < 0.42 && pulses.length < maxPulses) {
          var other = outs[Math.floor(Math.random() * outs.length)];
          if (other !== p.e) pulses.push({ e: other, t: 0, depth: p.depth, speed: p.speed * rand(0.8, 1.05) });
        }
      }
    }

    /* drop pulses that travelled off the current window */
    for (var q = pulses.length - 1; q >= 0; q--) {
      var py = quadY(pulses[q].e, Math.max(0, pulses[q].t - 0.02));
      if (py < scrollY - 160 || py > scrollY + H + 180) pulses.splice(q, 1);
    }

    for (var j = 0; j < layers.length; j++) {
      var L = layers[j];
      if (L.y < scrollY - H * 0.4 || L.y > scrollY + H * 1.4) continue;
      for (var m = 0; m < L.nodes.length; m++) {
        if (L.nodes[m].flare > 0) L.nodes[m].flare = Math.max(0, L.nodes[m].flare - dt * 2.6);
      }
    }
  }

  function quadX(e, t) { var u = 1 - t; return u * u * e.a.x + 2 * u * t * e.mx + t * t * e.b.x; }
  function quadY(e, t) { var u = 1 - t; return u * u * e.a.y + 2 * u * t * e.my + t * t * e.b.y; }

  /* ---------- draw the visible window of the document-sized graph ---------- */
  function draw() {
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.clearRect(0, 0, W, H);
    if (!layers.length) return;

    var vTop = scrollY - H * 0.12, vBot = scrollY + H * 1.12;
    var base = 0.06 + energy * 0.055;

    ctx.save();
    ctx.lineWidth = 1;

    for (var i = 0; i < layers.length; i++) {
      var L = layers[i];
      if (L.y < vTop - 180 || L.y > vBot + 180) continue;

      /* a soft band of light follows the middle of the viewport */
      var focus = 1 - Math.min(1, Math.abs((L.y - scrollY) - H * 0.5) / (H * 0.62));
      if (focus < 0) focus = 0;

      var e, ed;
      if (L.out.length) {
        ctx.strokeStyle = rgba(base * 0.62 + focus * 0.03);
        ctx.beginPath();
        for (e = 0; e < L.out.length; e++) {
          ed = L.out[e];
          ctx.moveTo(ed.a.x, ed.a.y - scrollY);
          ctx.quadraticCurveTo(ed.mx, ed.my - scrollY, ed.b.x, ed.b.y - scrollY);
        }
        ctx.stroke();
      }
      if (L.skip.length) {
        ctx.strokeStyle = rgba(base * 0.3 + focus * 0.015);
        ctx.beginPath();
        for (e = 0; e < L.skip.length; e++) {
          ed = L.skip[e];
          ctx.moveTo(ed.a.x, ed.a.y - scrollY);
          ctx.quadraticCurveTo(ed.mx, ed.my - scrollY, ed.b.x, ed.b.y - scrollY);
        }
        ctx.stroke();
      }

      var terminal = (L.i === 0 || L.i === layers.length - 1) ? 0.4 : 0;
      for (var k = 0; k < L.nodes.length; k++) {
        var n = L.nodes[k], ny = n.y - scrollY, f = n.flare;
        if (ny < -24 || ny > H + 24) continue;
        if (f > 0.01) {
          ctx.fillStyle = rgba((0.08 + focus * 0.03) * f);
          ctx.beginPath();
          ctx.arc(n.x, ny, 7 + (1 - f) * 7, 0, 6.2832);
          ctx.fill();
        }
        ctx.fillStyle = rgba(0.24 + focus * 0.14 + f * 0.55);
        ctx.beginPath();
        ctx.arc(n.x, ny, 1.3 + terminal + f * 0.9, 0, 6.2832);
        ctx.fill();
      }
    }

    ctx.lineCap = 'round';
    for (var p = 0; p < pulses.length; p++) {
      var q = pulses[p], pe = q.e;
      var t1 = q.t, t0 = Math.max(0, t1 - Math.min(0.42, 64 / pe.len));
      if (t1 <= t0) continue;
      var ay = quadY(pe, t0) - scrollY, by = quadY(pe, t1) - scrollY;
      if (by < -30 || by > H + 30) continue;
      var bx = quadX(pe, t1);
      var u0 = 1 - t0, u1 = 1 - t1;
      var cx = u0 * u1 * pe.a.x + (t0 * u1 + t1 * u0) * pe.mx + t0 * t1 * pe.b.x;
      var cy = u0 * u1 * pe.a.y + (t0 * u1 + t1 * u0) * pe.my + t0 * t1 * pe.b.y - scrollY;
      ctx.strokeStyle = rgba(0.26);
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.moveTo(quadX(pe, t0), ay);
      ctx.quadraticCurveTo(cx, cy, bx, by);
      ctx.stroke();
      ctx.fillStyle = rgba(0.08);
      ctx.beginPath(); ctx.arc(bx, by, 5.5, 0, 6.2832); ctx.fill();
      ctx.fillStyle = rgba(0.55);
      ctx.beginPath(); ctx.arc(bx, by, 2.4, 0, 6.2832); ctx.fill();
      ctx.fillStyle = rgba(0.95);
      ctx.beginPath(); ctx.arc(bx, by, 1.3, 0, 6.2832); ctx.fill();
    }
    ctx.restore();
  }

  /* ---------- loop + scroll coupling ---------- */
  function loop(now) {
    raf = 0;
    if (!running) return;
    var t = now / 1000;
    var dt = Math.min(0.05, Math.max(0.001, t - lastT));
    lastT = t;
    step(dt);
    draw();
    raf = requestAnimationFrame(loop);
  }

  function start() {
    if (running) return;
    if (reduced()) {
      pulses.length = 0;
      energy = 0;
      draw();
      return;
    }
    running = true;
    lastT = performance.now() / 1000;
    raf = requestAnimationFrame(loop);
  }

  function stop() {
    running = false;
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
  }

  function readScroll() {
    scrollY = window.pageYOffset || root.scrollTop || 0;
  }

  function updateProgress() {
    var max = root.scrollHeight - window.innerHeight;
    var p = max > 0 ? clamp(scrollY / max, 0, 1) : 0;
    root.style.setProperty('--flow-progress', p.toFixed(4));
  }

  function onScroll() {
    readScroll();
    var d = Math.abs(scrollY - lastScrollY);
    lastScrollY = scrollY;
    updateProgress();
    if (running) {
      energy = Math.min(1, energy + Math.min(d, 140) / 240);
    } else if (reduced()) {
      draw();
    }
  }

  function rebuild() {
    build();
    readScroll();
    lastScrollY = scrollY;
    updateProgress();
    if (!running) draw();
  }

  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(rebuild, 140);
  }

  /* page height can change after fonts or content settle: keep the foot of the graph on the foot of the page */
  if (window.ResizeObserver) {
    var roTimer = 0;
    var ro = new ResizeObserver(function () {
      clearTimeout(roTimer);
      roTimer = setTimeout(function () {
        var h = Math.max(root.scrollHeight, doc.body.scrollHeight);
        if (Math.abs(h - docH) > 24) rebuild();
      }, 180);
    });
    ro.observe(doc.body);
  }

  if (reduceMQ) {
    var onPref = function () {
      stop();
      if (reduced()) {
        pulses.length = 0;
        energy = 0;
        draw();
      } else {
        start();
      }
    };
    if (reduceMQ.addEventListener) reduceMQ.addEventListener('change', onPref);
    else if (reduceMQ.addListener) reduceMQ.addListener(onPref);
  }

  doc.addEventListener('visibilitychange', function () {
    if (doc.hidden) stop();
    else start();
  });

  build();
  readScroll();
  lastScrollY = scrollY;
  updateProgress();
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onResize);
  if (doc.fonts && doc.fonts.ready) {
    doc.fonts.ready.then(function () {
      var h = Math.max(root.scrollHeight, doc.body.scrollHeight);
      if (Math.abs(h - docH) > 24) rebuild();
    });
  }
  start();
})();
