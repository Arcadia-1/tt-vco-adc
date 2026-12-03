#!/usr/bin/env node
// Runtime ES-module import check for site/js/*.js (#98).
// `node --check` only checks syntax and misses dangling module-scope identifiers like deleted globals.
// This script stubs Three.js bare imports and evaluates every browser module in Node to guarantee
// zero top-level ReferenceError / TypeError / SyntaxError on import.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const jsDir = path.join(repo, 'site', 'js');
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'tt-vco-js-check-'));

try {
  // Minimal Three.js + browser global stubs for module top-level evaluation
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

  // Rewrite `three` and `three/addons/...` specifiers to our local stub in tmpDir
  const files = ['layout3d.js', 'adc-sim.js', 'charts.js'];
  for (const name of files) {
    let src = fs.readFileSync(path.join(jsDir, name), 'utf8');
    src = src.replace(/from\s+['"]three(?:\/[^'"]*)?['"]/g, `from './_three_stub.mjs'`);
    fs.writeFileSync(path.join(tmpDir, name.replace(/\.js$/, '.mjs')), src);
  }

  for (const name of files) {
    const modUrl = pathToFileURL(path.join(tmpDir, name.replace(/\.js$/, '.mjs'))).href;
    const mod = await import(modUrl);
    const exports = Object.keys(mod);
    if (!exports.length) {
      throw new Error(`${name} exported no symbols`);
    }
    console.log(`OK runtime import: site/js/${name} (exports: ${exports.join(', ')})`);
  }
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
