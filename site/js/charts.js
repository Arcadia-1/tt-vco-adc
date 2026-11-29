/**
 * Interactive SVG Measurement Charts (100% Real V3 ngspice-47 Sign-Off Data)
 * Visual-first presentation: zero dense numeric tables, crisp interactive vector charts
 * with live hover crosshairs, tooltips, and series toggles.
 */

const C = {
  navy: '#0B3C5D',
  teal: '#147D64',
  amber: '#D97706',
  crimson: '#B91C1C',
  purple: '#6D28D9',
  blue: '#2563EB',
  slate: '#475569',
  grid: 'rgba(15,23,42,0.10)',
  band: '#DBEAFE',
  danger: '#FEE2E2',
};

function el(tag, attrs = {}, text = '') {
  const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text) n.textContent = text;
  return n;
}

function drawPlot(container, cfg) {
  const W = cfg.width || 620;
  const H = cfg.height || 300;
  const pad = cfg.pad || { l: 56, r: 18, t: 24, b: 40 };
  const pw = W - pad.l - pad.r;
  const ph = H - pad.t - pad.b;

  const xMap = cfg.logX
    ? (v) => pad.l + ((Math.log10(Math.max(v, 1e-12)) - Math.log10(cfg.xMin)) / (Math.log10(cfg.xMax) - Math.log10(cfg.xMin))) * pw
    : (v) => pad.l + ((v - cfg.xMin) / (cfg.xMax - cfg.xMin)) * pw;
  const yMap = cfg.logY
    ? (v) => pad.t + ph - ((Math.log10(Math.max(v, 1e-12)) - Math.log10(cfg.yMin)) / (Math.log10(cfg.yMax) - Math.log10(cfg.yMin))) * ph
    : (v) => pad.t + ph - ((v - cfg.yMin) / (cfg.yMax - cfg.yMin)) * ph;

  const invX = cfg.logX
    ? (px) => Math.pow(10, Math.log10(cfg.xMin) + ((px - pad.l) / pw) * (Math.log10(cfg.xMax) - Math.log10(cfg.xMin)))
    : (px) => cfg.xMin + ((px - pad.l) / pw) * (cfg.xMax - cfg.xMin);

  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': cfg.title || 'Chart' });

  if (cfg.bands) {
    for (const b of cfg.bands) {
      const x0 = b.x0 !== undefined ? Math.max(xMap(b.x0), pad.l) : pad.l;
      const x1 = b.x1 !== undefined ? Math.min(xMap(b.x1), pad.l + pw) : pad.l + pw;
      const y0 = b.y1 !== undefined ? Math.max(yMap(b.y1), pad.t) : pad.t;
      const y1 = b.y0 !== undefined ? Math.min(yMap(b.y0), pad.t + ph) : pad.t + ph;
      svg.appendChild(el('rect', { x: x0, y: y0, width: Math.max(0, x1 - x0), height: Math.max(0, y1 - y0), fill: b.fill, opacity: b.opacity ?? 0.5 }));
      if (b.label) {
        svg.appendChild(el('text', { x: (x0 + x1) / 2, y: y0 + 13, 'text-anchor': 'middle', fill: b.labelColor || C.slate, 'font-size': 10.5, 'font-family': 'Geist Mono, ui-monospace, monospace', 'font-weight': 600 }, b.label));
      }
    }
  }

  for (const xt of cfg.xTicks) {
    const x = xMap(xt.v);
    if (x < pad.l - 1 || x > pad.l + pw + 1) continue;
    svg.appendChild(el('line', { x1: x, y1: pad.t, x2: x, y2: pad.t + ph, stroke: C.grid, 'stroke-width': 1 }));
    svg.appendChild(el('text', { x, y: pad.t + ph + 16, 'text-anchor': 'middle', fill: C.slate, 'font-size': 10.5, 'font-family': 'Geist Mono, ui-monospace, monospace' }, xt.l));
  }
  for (const yt of cfg.yTicks) {
    const y = yMap(yt.v);
    if (y < pad.t - 1 || y > pad.t + ph + 1) continue;
    svg.appendChild(el('line', { x1: pad.l, y1: y, x2: pad.l + pw, y2: y, stroke: C.grid, 'stroke-width': 1 }));
    svg.appendChild(el('text', { x: pad.l - 8, y: y + 3.5, 'text-anchor': 'end', fill: C.slate, 'font-size': 10.5, 'font-family': 'Geist Mono, ui-monospace, monospace' }, yt.l));
  }

  if (cfg.vLines) {
    for (const vl of cfg.vLines) {
      const x = xMap(vl.x);
      svg.appendChild(el('line', { x1: x, y1: pad.t, x2: x, y2: pad.t + ph, stroke: vl.color || C.slate, 'stroke-dasharray': vl.dash || '4 3', 'stroke-width': 1.1 }));
      if (vl.label) {
        const align = vl.align || 'start';
        const dx = align === 'end' ? -4 : 4;
        const dy = vl.dy ?? 13;
        svg.appendChild(el('text', { x: x + dx, y: pad.t + dy, 'text-anchor': align, fill: vl.color || C.slate, 'font-size': 10, 'font-family': 'Geist Mono, ui-monospace, monospace', 'font-weight': 600 }, vl.label));
      }
    }
  }
  if (cfg.hLines) {
    for (const hl of cfg.hLines) {
      const y = yMap(hl.y);
      svg.appendChild(el('line', { x1: pad.l, y1: y, x2: pad.l + pw, y2: y, stroke: hl.color || C.slate, 'stroke-dasharray': hl.dash || '4 3', 'stroke-width': 1.1 }));
      if (hl.label) {
        const align = hl.align || 'end';
        const tx = align === 'start' ? pad.l + 6 : pad.l + pw - 6;
        const dy = hl.dy ?? -5;
        svg.appendChild(el('text', { x: tx, y: y + dy, 'text-anchor': align, fill: hl.color || C.slate, 'font-size': 10, 'font-family': 'Geist Mono, ui-monospace, monospace', 'font-weight': 600 }, hl.label));
      }
    }
  }

  svg.appendChild(el('rect', { x: pad.l, y: pad.t, width: pw, height: ph, fill: 'none', stroke: 'rgba(15,23,42,0.35)', 'stroke-width': 1 }));

  const clipId = 'clip-' + Math.random().toString(36).slice(2, 8);
  const defs = el('defs');
  const cp = el('clipPath', { id: clipId });
  cp.appendChild(el('rect', { x: pad.l, y: pad.t, width: pw, height: ph }));
  defs.appendChild(cp);
  svg.appendChild(defs);

  const traceGroup = el('g', { 'clip-path': `url(#${clipId})` });
  for (const s of cfg.series) {
    if (s.hidden) continue;
    const pts = [];
    for (let i = 0; i < s.x.length; i++) {
      const xv = s.x[i], yv = s.y[i];
      if (!Number.isFinite(xv) || !Number.isFinite(yv)) continue;
      if (cfg.logX && xv <= 0) continue;
      if (cfg.logY && yv <= 0) continue;
      if (s.step && i > 0) pts.push(`${xMap(xv).toFixed(1)},${yMap(s.y[i - 1]).toFixed(1)}`);
      pts.push(`${xMap(xv).toFixed(1)},${yMap(yv).toFixed(1)}`);
    }
    if (pts.length > 1) {
      traceGroup.appendChild(el('polyline', {
        points: pts.join(' '),
        fill: 'none',
        stroke: s.color,
        'stroke-width': s.lw || 1.8,
        'stroke-dasharray': s.dash || '',
        'stroke-linejoin': 'round',
        opacity: s.opacity ?? 1,
      }));
    }
    if (s.markers) {
      for (let i = 0; i < s.x.length; i++) {
        traceGroup.appendChild(el('circle', {
          cx: xMap(s.x[i]), cy: yMap(s.y[i]), r: s.r || 3.4,
          fill: s.color, stroke: '#ffffff', 'stroke-width': 1,
        }));
      }
    }
  }
  if (cfg.extra) cfg.extra(traceGroup, xMap, yMap);
  svg.appendChild(traceGroup);

  if (cfg.title) {
    svg.appendChild(el('text', { x: pad.l, y: 15, fill: '#111827', 'font-size': 12.5, 'font-weight': 600, 'font-family': 'Geist, -apple-system, sans-serif' }, cfg.title));
  }
  if (cfg.xLabel) {
    svg.appendChild(el('text', { x: pad.l + pw / 2, y: H - 6, 'text-anchor': 'middle', fill: '#475569', 'font-size': 11, 'font-family': 'Geist, -apple-system, sans-serif' }, cfg.xLabel));
  }
  if (cfg.yLabel) {
    svg.appendChild(el('text', {
      x: 14, y: pad.t + ph / 2, 'text-anchor': 'middle',
      transform: `rotate(-90 14 ${pad.t + ph / 2})`,
      fill: '#475569', 'font-size': 11, 'font-family': 'Geist, -apple-system, sans-serif',
    }, cfg.yLabel));
  }

  const cross = el('line', { x1: 0, y1: pad.t, x2: 0, y2: pad.t + ph, stroke: '#111827', 'stroke-dasharray': '3 3', 'stroke-width': 0.9, opacity: 0 });
  svg.appendChild(cross);

  container.innerHTML = '';
  if (cfg.showLegend) {
    const leg = document.createElement('div');
    leg.className = 'chart-legend';
    leg.innerHTML = cfg.series.filter((s) => !s.hidden).map((s) => {
      const cls = s.dash ? (s.dash.startsWith('2') ? 'dotted' : 'dashed') : '';
      return `<span class="legend-item"><span class="legend-line ${cls}" style="color:${s.color}"></span>${s.short || s.label}</span>`;
    }).join('');
    container.appendChild(leg);
  }
  const wrap = document.createElement('div');
  wrap.className = 'svg-chart-wrap';
  wrap.appendChild(svg);
  const tip = document.createElement('div');
  tip.className = 'chart-tooltip';
  wrap.appendChild(tip);
  container.appendChild(wrap);

  const hit = el('rect', { x: pad.l, y: pad.t, width: pw, height: ph, fill: 'transparent', style: 'cursor:crosshair' });
  svg.appendChild(hit);

  hit.addEventListener('pointermove', (ev) => {
    const rect = svg.getBoundingClientRect();
    const sx = ((ev.clientX - rect.left) / rect.width) * W;
    const xVal = invX(sx);
    cross.setAttribute('x1', sx);
    cross.setAttribute('x2', sx);
    cross.setAttribute('opacity', 0.45);

    const lines = [`<strong>${cfg.fmtX ? cfg.fmtX(xVal) : xVal.toFixed(2)}</strong>`];
    for (const s of cfg.series) {
      if (s.hidden || !s.x.length) continue;
      let bestI = 0, bestD = Infinity;
      for (let i = 0; i < s.x.length; i++) {
        const d = Math.abs(s.x[i] - xVal);
        if (d < bestD) { bestD = d; bestI = i; }
      }
      lines.push(`<span style="color:${s.color}">●</span> ${s.short || s.label}: ${cfg.fmtY ? cfg.fmtY(s.y[bestI]) : s.y[bestI].toFixed(1)}`);
    }
    tip.innerHTML = lines.join('<br>');
    tip.style.display = 'block';
    const leftPx = ev.clientX - rect.left + 12;
    const topPx = ev.clientY - rect.top - 12;
    tip.style.left = `${Math.min(leftPx, rect.width - 210)}px`;
    tip.style.top = `${Math.max(8, topPx)}px`;
  });
  hit.addEventListener('pointerleave', () => {
    cross.setAttribute('opacity', 0);
    tip.style.display = 'none';
  });
}

function drawHorizontalBars(container, title, items, maxVal = 80, suffix = '%', padR = 138) {
  const W = 600, H = 260, pad = { l: 152, r: padR, t: 30, b: 28 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': title });
  svg.appendChild(el('text', { x: 8, y: 18, fill: '#111827', 'font-size': 12.5, 'font-weight': 600, 'font-family': 'Geist, -apple-system, sans-serif' }, title));
  const rowH = ph / items.length;
  for (let t = 0; t <= maxVal; t += maxVal / 4) {
    const x = pad.l + (t / maxVal) * pw;
    svg.appendChild(el('line', { x1: x, y1: pad.t, x2: x, y2: pad.t + ph, stroke: C.grid, 'stroke-width': 1 }));
    svg.appendChild(el('text', { x, y: pad.t + ph + 16, 'text-anchor': 'middle', fill: C.slate, 'font-size': 10, 'font-family': 'Geist Mono, ui-monospace, monospace' }, `${Math.round(t)}${suffix}`));
  }
  items.forEach((it, i) => {
    const y = pad.t + i * rowH + rowH * 0.18;
    const bh = rowH * 0.62;
    const bw = Math.max(2, (it.val / maxVal) * pw);
    svg.appendChild(el('text', { x: pad.l - 10, y: y + bh / 2 + 4, 'text-anchor': 'end', fill: '#111827', 'font-size': 11, 'font-family': 'Geist, -apple-system, sans-serif' }, it.label));
    svg.appendChild(el('rect', { x: pad.l, y, width: bw, height: bh, rx: 3, fill: it.color, opacity: 0.9 }));
    svg.appendChild(el('text', { x: pad.l + bw + 6, y: y + bh / 2 + 4, fill: it.color, 'font-size': 10.4, 'font-weight': 600, 'font-family': 'Geist Mono, ui-monospace, monospace' }, it.text || `${it.val.toFixed(1)}${suffix}`));
  });
  container.innerHTML = '';
  container.appendChild(svg);
}

function drawStackedPower(container, rows) {
  const W = 560, H = 280, pad = { l: 50, r: 16, t: 36, b: 44 };
  const pw = W - pad.l - pad.r, ph = H - pad.t - pad.b;
  const maxY = 660;
  const ym = (v) => pad.t + ph - (v / maxY) * ph;
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'V2 vs V3 Power Breakdown' });
  svg.appendChild(el('text', { x: pad.l, y: 16, fill: '#111827', 'font-size': 12.5, 'font-weight': 600, 'font-family': 'Geist, -apple-system, sans-serif' }, 'Power Budget @ 1.80 V (CIC Mode Saves 97 µW vs. Raw Pads)'));

  for (const v of [0, 150, 300, 450, 600]) {
    const y = ym(v);
    svg.appendChild(el('line', { x1: pad.l, y1: y, x2: pad.l + pw, y2: y, stroke: C.grid, 'stroke-width': 1 }));
    svg.appendChild(el('text', { x: pad.l - 8, y: y + 3.5, 'text-anchor': 'end', fill: C.slate, 'font-size': 10, 'font-family': 'Geist Mono, ui-monospace, monospace' }, `${v}`));
  }

  const slot = pw / rows.length;
  const bw = slot * 0.52;
  rows.forEach((r, i) => {
    const x = pad.l + i * slot + (slot - bw) / 2;
    let acc = 0;
    for (const [val, col] of [[r.analog_uw, C.navy], [r.fb_dig_uw, C.blue], [r.io_cic_uw, C.teal]]) {
      if (val <= 0) continue;
      const y1 = ym(acc), y2 = ym(acc + val);
      svg.appendChild(el('rect', { x, y: y2, width: bw, height: y1 - y2, fill: col, opacity: 0.9 }));
      acc += val;
    }
    svg.appendChild(el('text', { x: x + bw / 2, y: ym(acc) - 6, 'text-anchor': 'middle', fill: C.navy, 'font-size': 11, 'font-weight': 700, 'font-family': 'Geist Mono, ui-monospace, monospace' }, `${Math.round(acc)} µW`));
    svg.appendChild(el('text', { x: x + bw / 2, y: pad.t + ph + 16, 'text-anchor': 'middle', fill: '#111827', 'font-size': 10.2, 'font-family': 'Geist, -apple-system, sans-serif' }, r.label));
  });

  const leg = document.createElement('div');
  leg.className = 'chart-legend';
  leg.innerHTML = [
    [C.navy, 'Analog Core'], [C.blue, 'Feedback Digital'], [C.teal, 'On-Chip CIC / Pad I/O'],
  ].map(([col, lbl]) => `<span class="legend-item"><span class="series-swatch" style="background:${col}"></span>${lbl}</span>`).join('');
  container.innerHTML = '';
  container.appendChild(leg);
  container.appendChild(svg);
}

export async function initMeasurementCharts(dataUrl = 'data/sim_data.json') {
  const root = document.getElementById('meas-stage');
  if (!root) return;
  let sim;
  try {
    const r = await fetch(dataUrl);
    sim = await r.json();
  } catch (e) {
    root.innerHTML = `<p style="color:var(--muted);font-family:var(--font-mono);font-size:13px;">Could not load sim_data.json (${e.message}).</p>`;
    return;
  }

  const tabs = document.querySelectorAll('#meas-tabs .tab-btn');
  let activeTab = 'spectra';

  const specDefs = [
    { key: 'v3_bsim4_14k', short: 'V3 ALL-BSIM4 14.7 kHz (77.2 dB)', color: C.navy,    lw: 2.2, on: true },
    { key: 'v3_ss_85',     short: 'V3 PEX ss/85°C (80.0 dB)',        color: C.teal,    lw: 1.8, on: true },
    { key: 'v2_pex_tt',    short: 'V2 Flat-PEX tt (70.1 dB)',        color: C.slate,   lw: 1.6, dash: '5 3', on: true },
    { key: 'v3_bsim4_9k',  short: 'V3 ALL-BSIM4 9.8 kHz (79.5 dB)',  color: C.blue,    lw: 1.7, on: false },
    { key: 'v3_xor1_9k',   short: 'V3 (1× XOR A/B, 72.7 dB)',        color: C.crimson, lw: 1.5, dash: '3 2', on: false },
    { key: 'v3_ff_1v98',   short: 'V3 PEX ff/1.98 V (74.3 dB)',      color: C.amber,   lw: 1.5, on: false },
  ];

  function renderSpectra() {
    root.innerHTML = `
      <div class="chart-card">
        <div class="chart-controls" id="spec-toggles"></div>
        <div id="chart-psd"></div>
        <p style="margin:12px 0 0;font-size:12.8px;color:var(--muted);">
          100% ALL-BSIM4 flat-PEX spectra (1,840 transistors, zero behavioral digital gates). Coherent <code>14.65 kHz</code> puts both <code>HD2 = 29.3 kHz</code> and <code>HD3 = 43.95 kHz</code> strictly inside the 50 kHz band. Click pills above to compare V3 against V2 or the 1× vs. 4× XOR A/B run.
        </p>
      </div>
    `;
    const tog = document.getElementById('spec-toggles');
    const draw = () => {
      tog.innerHTML = specDefs.map((d, i) => `
        <button class="series-pill ${d.on ? '' : 'off'}" data-idx="${i}">
          <span class="series-swatch" style="background:${d.color}"></span>${d.short}
        </button>
      `).join('');
      tog.querySelectorAll('.series-pill').forEach((btn) => {
        btn.addEventListener('click', () => {
          specDefs[+btn.dataset.idx].on = !specDefs[+btn.dataset.idx].on;
          draw();
        });
      });

      drawPlot(document.getElementById('chart-psd'), {
        width: 960, height: 340,
        title: 'Post-Layout Output PSD: V3 ALL-BSIM4 PEX (20 MHz) vs. V2 Baseline (10 MHz)',
        xLabel: 'Frequency (kHz)', yLabel: 'Normalized PSD (dBc / bin)',
        logX: true, xMin: 4.5, xMax: 10000, yMin: -120, yMax: 6,
        xTicks: [
          { v: 5, l: '5' }, { v: 10, l: '10' }, { v: 20, l: '20' }, { v: 50, l: '50' },
          { v: 100, l: '100' }, { v: 500, l: '500' }, { v: 1000, l: '1M' }, { v: 5000, l: '5M' }, { v: 10000, l: '10M' },
        ],
        yTicks: [-120, -100, -80, -60, -40, -20, 0].map((v) => ({ v, l: String(v) })),
        bands: [{ x0: 4.5, x1: 50, fill: C.band, opacity: 0.45, label: '50 kHz Signal Band', labelColor: C.navy }],
        vLines: [
          { x: 50, color: C.navy, dash: '5 3', label: 'BW=50k', align: 'start', dy: 13 },
          { x: 43.95, color: C.crimson, dash: '2 3', label: 'HD3', align: 'end', dy: 28 },
        ],
        series: specDefs.map((d) => ({
          short: d.short, color: d.color, lw: d.lw, dash: d.dash, hidden: !d.on,
          x: sim.spectra[d.key].f_khz, y: sim.spectra[d.key].dbc,
        })),
        extra: (g, xm, ym) => {
          g.appendChild(el('line', { x1: xm(35), y1: ym(-102), x2: xm(2200), y2: ym(-102 + 40 * Math.log10(2200 / 35)), stroke: C.slate, 'stroke-dasharray': '3 3', 'stroke-width': 1.2 }));
          g.appendChild(el('text', { x: xm(260), y: ym(-18), fill: C.slate, 'font-size': 10.5, 'font-family': 'Geist Mono, ui-monospace, monospace', 'font-weight': 600 }, '+40 dB/dec (2nd-order)'));
        },
        fmtX: (v) => v >= 1000 ? `${(v / 1000).toFixed(2)} MHz` : `${v.toFixed(1)} kHz`,
        fmtY: (v) => `${v.toFixed(1)} dBc`,
      });
    };
    draw();
  }

  function renderNoiseStb() {
    root.innerHTML = `
      <div class="chart-grid-2">
        <div class="chart-card"><div id="chart-noise"></div></div>
        <div class="chart-card"><div id="chart-stb"></div></div>
      </div>
      <div class="chart-card" style="margin-top:16px;"><div id="chart-noise-bar"></div></div>
    `;
    drawPlot(document.getElementById('chart-noise'), {
      width: 560, height: 280, showLegend: true,
      title: 'V3 BSIM4 + Thermal Diff. Noise PSD (23.9 µVrms, 85.0 dB FS DR)',
      xLabel: 'Frequency (Hz)', yLabel: 'Input Noise (nV / √Hz)',
      logX: true, logY: true, xMin: 10, xMax: 5e5, yMin: 30, yMax: 5000,
      xTicks: [{ v: 10, l: '10' }, { v: 100, l: '100' }, { v: 1e3, l: '1k' }, { v: 1e4, l: '10k' }, { v: 5e4, l: '50k' }, { v: 5e5, l: '500k' }],
      yTicks: [{ v: 50, l: '50' }, { v: 100, l: '100' }, { v: 500, l: '500' }, { v: 1000, l: '1k' }, { v: 5000, l: '5k' }],
      bands: [{ x0: 100, x1: 5e4, fill: C.band, opacity: 0.4, label: '100 Hz – 50 kHz' }],
      series: [
        { short: `V3 tt (${sim.noise.v3_tt.vrms_uv} µVrms)`, color: C.navy, lw: 2.2, x: sim.noise.v3_tt.f_hz, y: sim.noise.v3_tt.n_nv },
        { short: `ss/85°C/1.62V (${sim.noise.v3_ss_hh.vrms_uv})`, color: C.crimson, dash: '5 3', lw: 1.6, x: sim.noise.v3_ss_hh.f_hz, y: sim.noise.v3_ss_hh.n_nv },
        { short: `ff/−20°C/1.98V (${sim.noise.v3_ff_ll.vrms_uv})`, color: C.teal, dash: '3 2', lw: 1.6, x: sim.noise.v3_ff_ll.f_hz, y: sim.noise.v3_ff_ll.n_nv },
      ],
      fmtX: (v) => v >= 1e3 ? `${(v / 1e3).toFixed(1)} kHz` : `${v.toFixed(0)} Hz`,
      fmtY: (v) => `${v.toFixed(0)} nV/√Hz`,
    });

    const stb = sim.aux_stb;
    drawPlot(document.getElementById('chart-stb'), {
      width: 560, height: 280, showLegend: true,
      title: 'V3 Aux-OTA Linear V-to-I Loop Gain (A₀ = 34.9 dB, PM = 68.3°)',
      xLabel: 'Frequency (MHz)', yLabel: 'Loop Gain |T(f)| (dB)',
      logX: true, xMin: 0.01, xMax: 100, yMin: -25, yMax: 42,
      xTicks: [{ v: 0.01, l: '10k' }, { v: 0.1, l: '100k' }, { v: 1, l: '1M' }, { v: 10, l: '10M' }, { v: 100, l: '100M' }],
      yTicks: [-20, -10, 0, 10, 20, 30, 40].map((v) => ({ v, l: String(v) })),
      hLines: [{ y: 0, color: C.slate, dash: '4 3', label: '0 dB (UGB = 9.1 MHz)', align: 'start', dy: 13 }],
      series: [
        { short: `tt (PM ${stb.tt_27_1v80.pm_deg}°)`, color: C.navy, lw: 2.2, x: stb.tt_27_1v80.f_mhz, y: stb.tt_27_1v80.mag_db },
        { short: `ss/85°C/1.62V (${stb.ss_85_1v62.pm_deg}°)`, color: C.teal, dash: '5 3', lw: 1.7, x: stb.ss_85_1v62.f_mhz, y: stb.ss_85_1v62.mag_db },
        { short: `ff/−20°C/1.98V (${stb.ff_m20_1v98.pm_deg}°)`, color: C.crimson, dash: '3 2', lw: 1.7, x: stb.ff_m20_1v98.f_mhz, y: stb.ff_m20_1v98.mag_db },
      ],
      fmtX: (v) => v < 1 ? `${(v * 1e3).toFixed(0)} kHz` : `${v.toFixed(2)} MHz`,
      fmtY: (v) => `${v.toFixed(1)} dB`,
    });

    const brk = sim.noise_breakdown;
    drawHorizontalBars(document.getElementById('chart-noise-bar'), 'In-Band Noise Variance Breakdown (100 Hz – 50 kHz, TT)', [
      { label: 'OTA Input Pair (1/f)', val: brk['OTA Input Pair (1/f)'], color: C.navy },
      { label: 'OTA Load (1/f + Th.)', val: brk['OTA Load (1/f + Thermal)'], color: C.purple },
      { label: 'Rin & RDAC Resistors', val: brk['Input & DAC Resistors'], color: C.blue },
      { label: 'OTA Input (Thermal)',  val: brk['OTA Input Pair (Thermal)'], color: C.slate },
      { label: 'V3 Linear V-to-I',     val: brk['Linear V-to-I & Aux-OTA'], color: C.amber, text: `${brk['Linear V-to-I & Aux-OTA'].toFixed(1)}% (+0.16 dB)` },
      { label: 'Active Clamp',         val: brk['Active Clamp'], color: C.teal, text: '0.0% (no penalty)' },
    ], 80, '%');
  }

  function renderClampCic() {
    root.innerHTML = `
      <div class="chart-grid-2">
        <div class="chart-card"><div id="chart-ovl"></div></div>
        <div class="chart-card"><div id="chart-cic"></div></div>
      </div>
      <div class="chart-card" style="margin-top:16px;"><div id="chart-pwr"></div></div>
    `;
    const st = sim.stress;
    drawPlot(document.getElementById('chart-ovl'), {
      width: 560, height: 280, showLegend: true,
      title: '4/4 Post-Layout Flat-PEX Anti-Latchup Recovery (< 15 MHz Ceiling)',
      xLabel: 'Time (µs)', yLabel: 'Instantaneous f_VCO (MHz)',
      xMin: 0.5, xMax: 28, yMin: 0, yMax: 18,
      xTicks: [0, 5, 10, 15, 20, 25].map((v) => ({ v, l: String(v) })),
      yTicks: [0, 5, 10, 15].map((v) => ({ v, l: String(v) })),
      bands: [
        { y0: 15, y1: 18, fill: C.danger, opacity: 0.75, label: 'Aliasing Latch-Up (> 0.75 fs = 15 MHz)', labelColor: C.crimson },
        { x0: 4, x1: 16, y0: 0, y1: 15, fill: '#FEF3C7', opacity: 0.55, label: 'Rail OVL', labelColor: C.amber },
      ],
      hLines: [{ y: 5.0, color: C.slate, dash: '2 3', label: 'Lock = 5.0 MHz', align: 'end', dy: 24 }],
      series: [
        { short: `OVL ss/1.62V (pk ${st.ovl_ss162.f_max} MHz)`, color: C.crimson, lw: 2.0, x: st.ovl_ss162.t_us, y: st.ovl_ss162.f_mhz },
        { short: `OVL fs_ll/1.98V (pk ${st.ovl_fsll198.f_max})`, color: C.navy, lw: 2.1, x: st.ovl_fsll198.t_us, y: st.ovl_fsll198.f_mhz },
        { short: 'No-Reset fs_ll/1.98V', color: C.teal, dash: '5 3', lw: 1.7, x: st.norst_fsll198.t_us, y: st.norst_fsll198.f_mhz },
      ],
      fmtX: (v) => `${v.toFixed(1)} µs`,
      fmtY: (v) => `${v.toFixed(2)} MHz`,
    });

    const cl = sim.cic_live;
    drawPlot(document.getElementById('chart-cic'), {
      width: 560, height: 280, showLegend: true,
      title: 'Live 9,395-FET Full-Chip On-Chip Sinc³ CIC (312.5 kS/s PCM + DRDY)',
      xLabel: 'Time (µs)', yLabel: '15-bit Signed PCM Output',
      xMin: 0, xMax: 20, yMin: -400, yMax: 7200,
      xTicks: [0, 4, 8, 12, 16, 20].map((v) => ({ v, l: String(v) })),
      yTicks: [0, 2000, 4000, 6000].map((v) => ({ v, l: `${v / 1000}k` })),
      series: [
        { short: '15-bit PCM output', color: C.navy, lw: 2.2, step: true, x: cl.t_us, y: cl.pcm },
        { short: 'Scaled analog sine', color: C.amber, dash: '5 3', lw: 1.6, x: cl.t_us, y: cl.vin_mv.map((v) => v * 22.2) },
        { short: 'DRDY strobe (312.5 kS/s)', color: C.teal, lw: 1.5, step: true, x: cl.t_us, y: cl.drdy.map((d) => d * 1100) },
      ],
      fmtX: (v) => `${v.toFixed(2)} µs`,
      fmtY: (v) => `${Math.round(v)}`,
    });

    drawStackedPower(document.getElementById('chart-pwr'), sim.power_budget);
  }

  function renderPvtFom() {
    root.innerHTML = `
      <div class="chart-grid-2">
        <div class="chart-card"><div id="chart-corners"></div></div>
        <div class="chart-card"><div id="chart-fom"></div></div>
      </div>
      <div class="chart-card" style="margin-top:16px;"><div id="chart-xor-ab"></div></div>
    `;
    const cs = sim.corners;
    const labels = cs.map((c) => c.name.replace('_27_1v80', '').replace('_m20_1v80', ' −20°').replace('_85_1v80', ' 85°').replace('_85_1v62', ' 1.62V').replace('_m20_1v98', ' 1.98V'));
    drawPlot(document.getElementById('chart-corners'), {
      width: 560, height: 270, showLegend: true,
      title: '8-Corner Flat-PEX PVT + VDD ±10% (14.65 kHz, All > 74 dB)',
      xLabel: 'Process / Temperature / Supply Corner', yLabel: 'dB / dBc',
      xMin: -0.5, xMax: cs.length - 0.5, yMin: 68, yMax: 84,
      xTicks: labels.map((l, i) => ({ v: i, l })),
      yTicks: [70, 74, 78, 82].map((v) => ({ v, l: String(v) })),
      hLines: [{ y: 70.1, color: C.crimson, dash: '5 3', label: 'V2 TT PEX Baseline (70.1 dB)', align: 'end', dy: -6 }],
      series: [
        { short: 'V3 SNDR (dB)', color: C.navy, lw: 2.0, markers: true, r: 4.5, x: cs.map((_, i) => i), y: cs.map((c) => c.sndr) },
        { short: 'V3 |HD3| (dBc)', color: C.teal, lw: 1.8, dash: '4 2', markers: true, r: 4.0, x: cs.map((_, i) => i), y: cs.map((c) => Math.abs(c.hd3)) },
      ],
      fmtX: (v) => {
        const c = cs[Math.max(0, Math.min(cs.length - 1, Math.round(v)))];
        return c ? `${c.name} (${c.idd_ua} µA)` : '';
      },
      fmtY: (v) => `${v.toFixed(1)} dB`,
    });

    drawHorizontalBars(document.getElementById('chart-fom'), 'Schreier FoM_S Evolution (V2 → V3, Incl. BSIM4+Thermal Noise)', [
      { label: 'V2 PEX (10 MHz)',      val: 151.7, color: C.slate, text: '151.7 dB (1264 fJ)' },
      { label: 'V3 Full (w/ Live CIC)', val: 156.3, color: C.teal,  text: '156.3 dB (DR 165.1)' },
      { label: 'V3 ADC (Core + FB)',    val: 158.4, color: C.navy,  text: '158.4 dB (571 fJ, −55%)' },
      { label: 'V3 ADC Dynamic Range',  val: 167.2, color: C.amber, text: '167.2 dB DR FoM_S' },
    ], 180, ' dB', 162);

    const ab = sim.xor_ab;
    drawHorizontalBars(document.getElementById('chart-xor-ab'), 'ALL-BSIM4 A/B Proof: 1× vs. 4× Matched XOR Drivers (9.77 kHz)', [
      { label: '1× XOR: SE |HD2|',       val: Math.abs(ab.xor1.se_hd2),   color: C.slate, text: '46.1 dBc' },
      { label: '4× XOR: SE |HD2|',       val: Math.abs(ab.xor4.se_hd2),   color: C.blue,  text: '55.3 dBc (+9.2 dB)' },
      { label: '1× XOR: Diff. |HD2|',    val: Math.abs(ab.xor1.diff_hd2), color: C.slate, text: '74.0 dBc (373 ps)' },
      { label: '4× XOR: Diff. |HD2|',    val: Math.abs(ab.xor4.diff_hd2), color: C.teal,  text: '93.9 dBc (+19.9 dB)' },
      { label: '4× XOR: DAC Area |HD2|', val: Math.abs(ab.xor4.area_hd2), color: C.navy,  text: '99.3 dBc (+24.8 dB)' },
    ], 120, ' dBc', 155);
  }

  function render() {
    if (activeTab === 'spectra') renderSpectra();
    else if (activeTab === 'noise') renderNoiseStb();
    else if (activeTab === 'clamp') renderClampCic();
    else renderPvtFom();
  }

  tabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      activeTab = btn.dataset.tab;
      tabs.forEach((b) => b.classList.toggle('active', b === btn));
      render();
    });
  });
  render();
}
