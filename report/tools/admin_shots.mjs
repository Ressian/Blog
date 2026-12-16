// Logs into /admin/ as Mina, zooms the admin UI so it stays legible in print, and captures
// the BlogPost changelist and the add form.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..', '..');
const OUT = path.join(ROOT, 'report', 'shots');
const BASE = process.env.BLOG_BASE || 'http://127.0.0.1:8000';
const W = 1440, H = 900;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'admin-shot-'));
const chrome = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe'),
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find((p) => p && fs.existsSync(p));
const child = spawn(chrome, ['--headless=new', `--user-data-dir=${profile}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check',
  '--disable-extensions', '--hide-scrollbars', '--disable-gpu', `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore', windowsHide: true });
const kill = () => { if (child.exitCode != null) return; try { execFileSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' }); } catch { try { child.kill(); } catch {} } };
process.on('exit', kill);
const portFile = path.join(profile, 'DevToolsActivePort');
let port = null;
for (let i = 0; i < 150 && !port; i++) { await sleep(100); try { port = parseInt(fs.readFileSync(portFile, 'utf8'), 10) || null; } catch {} }
const ver = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
const ws = new WebSocket(ver.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.addEventListener('open', r, { once: true }); ws.addEventListener('error', j, { once: true }); });
let id = 0; const pend = new Map(); const subs = [];
ws.addEventListener('message', (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } else subs.forEach((f) => f(m)); });
const send = (method, params = {}, sessionId) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
const { result: { targetId } } = await send('Target.createTarget', { url: 'about:blank' });
const { result: { sessionId } } = await send('Target.attachToTarget', { targetId, flatten: true });
const S = async (m, p) => { const r = await send(m, p, sessionId); if (r.error) throw new Error(`${m}: ${r.error.message}`); return r.result; };
const ev = async (x) => { const r = await S('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error('js: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text)); return r.result.value; };
await S('Page.enable'); await S('Runtime.enable');
await S('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
const waitLoad = (ms = 20000) => new Promise((resolve) => { let done = false; const t = setTimeout(() => { if (!done) { done = true; resolve(); } }, ms); const sub = (m) => { if (!done && m.method === 'Page.loadEventFired') { done = true; clearTimeout(t); resolve(); } }; subs.push(sub); });
async function nav(url, wait = 900) { const p = waitLoad(); await S('Page.navigate', { url }); await p; await sleep(wait); }
async function shot(name) {
  const { data } = await S('Page.captureScreenshot', { format: 'png', fromSurface: true });
  fs.writeFileSync(path.join(OUT, name), Buffer.from(data, 'base64'));
  console.log('saved', name);
}
await nav(`${BASE}/admin/login/?next=/admin/blogs/blogpost/`);
await ev(`(() => { const u = document.querySelector('#id_username'), p = document.querySelector('#id_password'); u.value = 'mina'; p.value = 'MinaBlog!2026'; document.querySelector('form [type=submit]').click(); return 1; })()`);
await sleep(1800);
console.log('at', await ev('location.href'));
// zoom the admin UI so the table text stays readable when printed
await ev(`document.body.style.zoom = '1.45'; 1`);
await sleep(500);
await shot('16-admin-list-zoom.png');
await nav(`${BASE}/admin/blogs/blogpost/add/`, 1100);
await ev(`document.body.style.zoom = '1.45'; 1`);
await sleep(500);
await shot('17-admin-add-zoom.png');
ws.close(); kill(); process.exit(0);
