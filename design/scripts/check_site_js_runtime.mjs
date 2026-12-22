#!/usr/bin/env node
// Runtime ES-module import check for ALL site/js/*.js browser modules (#98, #112).
// `node --check` only checks syntax and misses dangling module-scope identifiers like deleted globals.
// This script dynamically discovers every *.js file under site/js/, stubs Three.js bare imports and
// browser globals (document/window/location/fetch/matchMedia), and evaluates every module in Node to
// guarantee zero top-level ReferenceError / TypeError / SyntaxError on import.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..', '..');
const jsDir = path.join(repo, 'site', 'js');
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'tt-vco-js-check-'));

// Minimal browser global stubs so side-effect entrypoints (`main.js`, `visits.js`) evaluate cleanly.
const ctxProxy = new Proxy(
  {
    measureText: () => ({ width: 40 }),
    createLinearGradient: () => ({ addColorStop() {} }),
  },
  { get: (t, k) => (k in t ? t[k] : () => {}) },
);

function makeEl(id = '', scene = 'hero') {
  return {
    id,
    hidden: false,
    src: '',
    alt: '',
    textContent: '',
    innerHTML: '',
    value: '0.5',
    width: 600,
    height: 300,
    clientWidth: 600,
    clientHeight: 300,
    dataset: { scene, sch: 'arch', tab: 'spectra' },
    style: { setProperty() {}, display: '', transform: '' },
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {},
    removeAttribute() {},
    addEventListener() {},
    appendChild() {},
    focus() {},
    getContext: () => ctxProxy,
    getBoundingClientRect: () => ({ top: 0, bottom: 500, left: 0, right: 500, width: 500, height: 500 }),
  };
}

const dummyEl = makeEl('dummy');
const dummySteps = [makeEl('step-hero', 'hero'), makeEl('step-tour', 'rdac')];
const noop = () => {};

globalThis.window = globalThis;
globalThis.devicePixelRatio = 1;
globalThis.innerWidth = 1280;
globalThis.innerHeight = 800;
globalThis.addEventListener = noop;
globalThis.removeEventListener = noop;
globalThis.matchMedia = () => ({ matches: true, addEventListener: noop });
globalThis.requestAnimationFrame = () => 0;
globalThis.setInterval = () => 0;
globalThis.clearInterval = noop;
globalThis.setTimeout = () => 0;
globalThis.clearTimeout = noop;
globalThis.location = {
  hostname: 'vco-dsm.tokenzhang.com',
  protocol: 'https:',
  pathname: '/',
  search: '',
};
globalThis.localStorage = { getItem: () => null, setItem: noop, removeItem: noop };
globalThis.fetch = async () => ({
  ok: true,
  status: 200,
  json: async () => ({ pv: 100, uv: 50 }),
});
globalThis.IntersectionObserver = class { observe() {} disconnect() {} };
globalThis.ResizeObserver = class { observe() {} disconnect() {} };
const skipDomIds = new Set(['chip-canvas', 'meas-stage']);
globalThis.document = {
  hidden: true,
  cookie: '',
  referrer: '',
  getElementById: (id) => (skipDomIds.has(id) ? null : makeEl(id)),
  querySelector: () => dummyEl,
  querySelectorAll: (sel) => (sel.includes('step') ? dummySteps : []),
  addEventListener: noop,
  createElement: () => makeEl(),
};

try {
  const stubPath = path.join(tmpDir, '_three_stub.mjs');
  const proxyStub = `
const P = new Proxy(function () {}, {
  get: (_t, k) => (k === '__esModule' ? true : P),
  construct: () => P,
  apply: () => P,
});
export default P;
export const Vector3 = P, Color = P, MathUtils = P, WebGLRenderer = P, Scene = P, Fog = P,
  PMREMGenerator = P, PerspectiveCamera = P, BoxGeometry = P, Object3D = P,
  MeshStandardMaterial = P, InstancedMesh = P, Group = P, EdgesGeometry = P,
  OrbitControls = P, RoomEnvironment = P, EffectComposer = P, RenderPass = P,
  UnrealBloomPass = P, OutputPass = P, ShaderPass = P, FXAAShader = P;
`;
  fs.writeFileSync(stubPath, proxyStub);

  // Dynamically discover ALL *.js files under site/js/ (zero hardcoded omissions)
  const files = fs.readdirSync(jsDir).filter((f) => f.endsWith('.js')).sort();
  if (files.length < 5) {
    throw new Error(`Expected >= 5 JS files under site/js/, found: ${files.join(', ')}`);
  }

  for (const name of files) {
    let src = fs.readFileSync(path.join(jsDir, name), 'utf8');
    src = src.replace(/from\s+['"]three(?:\/[^'"]*)?['"]/g, `from './_three_stub.mjs'`);
    src = src.replace(/from\s+['"](\.\/[^'"]+)\.js(\?[^'"]*)?['"]/g, `from '$1.mjs$2'`);
    fs.writeFileSync(path.join(tmpDir, name.replace(/\.js$/, '.mjs')), src);
  }

  const sideEffectEntries = new Set(['main.js', 'visits.js']);
  for (const name of files) {
    const modUrl = pathToFileURL(path.join(tmpDir, name.replace(/\.js$/, '.mjs'))).href;
    const mod = await import(modUrl);
    const exports = Object.keys(mod);
    if (!sideEffectEntries.has(name) && !exports.length) {
      throw new Error(`${name} exported no symbols`);
    }
    const label = exports.length ? `exports: ${exports.join(', ')}` : 'side-effect entrypoint';
    console.log(`OK runtime import: site/js/${name} (${label})`);
  }
  console.log(`OK: all ${files.length}/${files.length} site/js/*.js modules imported cleanly at runtime.`);
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
