import { initChip } from './layout3d.js?v=19';
import { initAdcSim } from './adc-sim.js?v=19';
import { initMeasurementCharts } from './charts.js?v=19';

// ---- scroll tour: the step nearest the middle of the viewport picks the scene ----
const chipEl = document.getElementById('chip');
const steps = [...document.querySelectorAll('.step[data-scene]')];
let chip = null;
let scene = 'hero';

// ---- block tour: one screen, six tabs; steps through automatically until clicked ----
const tourEl = document.getElementById('tour');
const tabs = [...document.querySelectorAll('.tour-tab')];
const panes = [...document.querySelectorAll('.tour-pane')];
let tourScene = tabs[0]?.dataset.scene || 'rdac';
let tourAuto = !matchMedia('(prefers-reduced-motion: reduce)').matches;

function showBlock(name) {
  tourScene = name;
  tabs.forEach((t) => t.setAttribute('aria-selected', String(t.dataset.scene === name)));
  panes.forEach((p) => { p.hidden = p.dataset.scene !== name; });
  pickScene();
}
tabs.forEach((t, i) => {
  t.addEventListener('click', () => { tourAuto = false; showBlock(t.dataset.scene); });
  t.addEventListener('keydown', (e) => {
    const k = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!k) return;
    const n = tabs[(i + k + tabs.length) % tabs.length];
    tourAuto = false; n.focus(); showBlock(n.dataset.scene);
  });
});
tourEl?.addEventListener('pointerenter', () => { tourAuto = false; });
tourEl?.addEventListener('focusin', () => { tourAuto = false; });
setInterval(() => {
  if (!tourAuto || !tourEl?.classList.contains('current') || document.hidden) return;
  const i = tabs.findIndex((t) => t.dataset.scene === tourScene);
  showBlock(tabs[(i + 1) % tabs.length].dataset.scene);
}, 6500);

function pickScene() {
  const mid = innerHeight * 0.5;
  let best = steps[0], bestD = Infinity;
  for (const s of steps) {
    const r = s.getBoundingClientRect();
    const d = mid < r.top ? r.top - mid : mid > r.bottom ? mid - r.bottom : 0;
    if (d < bestD) { bestD = d; best = s; }
  }
  const name = best === tourEl ? tourScene : best.dataset.scene;
  if (name !== scene) {
    scene = name;
    chipEl.classList.toggle('at-hero', name === 'hero');
  }
  steps.forEach((s) => s.classList.toggle('current', s === best));
  chip?.setScene(scene);
}
addEventListener('scroll', pickScene, { passive: true });
addEventListener('resize', pickScene);

initChip('data/layout3d.json?v=19').then((c) => { chip = c; pickScene(); });
pickScene();

// ---- the title's thin-film sheen follows the pointer ----
const title = document.getElementById('hero-title');
if (title && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
  addEventListener('pointermove', (e) => {
    title.style.setProperty('--sheen', `${(e.clientX / innerWidth) * 100}%`);
  }, { passive: true });
}

initAdcSim();
initMeasurementCharts('data/sim_data.json?v=19');

// ---- architecture diagrams & core schematics ----
const SCH = {
  arch:   { img: 'assets/fig1_arch.png?v=19',   alt: 'System and signal-flow architecture', cap: 'System signal flow: mirrored 20 MHz second-order loops with gain-boosted linear V-to-I, 4× matched NRZ DAC drivers, zero-static-power active clamp, and dual-mode on-chip Sinc³ CIC decimator.' },
  layout: { img: 'assets/fig5_layout.png?v=19', alt: 'Annotated 1x2 die floorplan', cap: 'Annotated 1×2 die floorplan (161.0 × 225.76 µm²): symmetric analog core above the hardened 467-cell Sinc³ CIC decimator, separated by a quiet decoupling row.' },
  loop:   { img: 'assets/sch_loop.png?v=19',    alt: 'Integrator and resistor DAC core schematic', cap: 'Core OTA-C integrator and 7-element NRZ resistor DAC with intrinsic first-order DEM and dual parallel 2.02 pF MIM integration capacitors.' },
  ota:    { img: 'assets/sch_ota5t.png?v=19',   alt: 'Common-centroid 5T OTA and active clamp schematic', cap: 'Low-noise common-centroid 5T OTA with the zero-static-power Miller-compensated active clamp on the control voltage.' },
  vco:    { img: 'assets/sch_vco.png?v=19',     alt: '7-stage current-starved ring VCO schematic', cap: 'Seven-stage current-starved ring VCO driven by the gain-boosted auxiliary-OTA linear V-to-I stage and interdigitated 3:3:4 resistor array.' },
};
const schImg = document.getElementById('sch-img');
const schCap = document.getElementById('sch-cap');
const schTabs = [...document.querySelectorAll('#sch-tabs .tab-btn')];
function showSch(key) {
  const s = SCH[key];
  schTabs.forEach((b) => {
    const on = b.dataset.sch === key;
    b.classList.toggle('active', on);
    b.setAttribute('aria-selected', String(on));
  });
  schImg.src = s.img;
  schImg.alt = s.alt;
  schCap.textContent = s.cap;
}
schTabs.forEach((b) => b.addEventListener('click', () => showSch(b.dataset.sch)));
showSch('arch');

// ---- lightbox ----
const lb = document.getElementById('lightbox');
const lbImg = document.getElementById('lightbox-img');
function openLb(im) {
  lbImg.src = im.src;
  lbImg.alt = im.alt;
  lb.classList.add('open');
  lb.setAttribute('aria-hidden', 'false');
}
function closeLb() {
  lb.classList.remove('open');
  lb.setAttribute('aria-hidden', 'true');
  lbImg.removeAttribute('src');
}
document.querySelectorAll('img[data-zoom="true"]').forEach((im) => {
  im.addEventListener('click', () => openLb(im));
  im.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openLb(im); }
  });
});
lb.addEventListener('click', closeLb);
addEventListener('keydown', (e) => { if (e.key === 'Escape') closeLb(); });
