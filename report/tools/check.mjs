// Reports, for each .page in report.html, whether its content overflows the fixed A4 height.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FILE = path.resolve(HERE, '..', 'report.html');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'report-check-'));
const chrome = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe'),
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find((p) => p && fs.existsSync(p));
const child = spawn(chrome, ['--headless=new', `--user-data-dir=${profile}`, '--remote-debugging-port=0', '--no-first-run', '--disable-extensions', '--hide-scrollbars', '--window-size=1200,900', 'about:blank'], { stdio: 'ignore', windowsHide: true });
const kill = () => { if (child.exitCode != null) return; try { execFileSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' }); } catch {} };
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
const S = async (m, p) => { const r = await send(m, p, sessionId); if (r.error) throw new Error(m + ': ' + r.error.message); return r.result; };
const ev = async (x) => (await S('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true })).result.value;
await S('Page.enable'); await S('Runtime.enable');
await S('Emulation.setDeviceMetricsOverride', { width: 1100, height: 900, deviceScaleFactor: 1, mobile: false });
const loaded = new Promise((r) => { const sub = (m) => { if (m.method === 'Page.loadEventFired') { r(); } }; subs.push(sub); });
await S('Page.navigate', { url: pathToFileURL(FILE).href });
await Promise.race([loaded, sleep(8000)]);
await sleep(1500);
await ev("document.fonts ? document.fonts.ready.then(() => 1) : 1");
const out = await ev(`(() => {
  const sel = ${JSON.stringify(process.env.SEL || 'section.page')};
  return [...document.querySelectorAll(sel)].map((el, i) => {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    let maxBottom = 0, worst = '';
    for (const ch of el.children) {
      if (ch.classList.contains('pfoot') || ch.classList.contains('mesh')) continue;
      const b = ch.getBoundingClientRect().bottom - r.top + parseFloat(cs.paddingBottom || 0);
      if (b > maxBottom) { maxBottom = b; worst = ch.className || ch.tagName; }
    }
    const fonts = [...el.querySelectorAll('img')].map(im => im.complete && im.naturalWidth > 0);
    const kids = ${process.env.CHILDREN ? 'true' : 'false'} ? [...el.children].filter(ch => !ch.classList.contains('pfoot') && !ch.classList.contains('mesh')).map(ch => { const b = ch.getBoundingClientRect(); return (ch.getAttribute('class') || ch.tagName).slice(0, 18) + ':' + Math.round(b.height) + (ch.querySelectorAll ? '[' + [...ch.querySelectorAll('pre')].map(x => Math.round(x.getBoundingClientRect().height) + 'w' + Math.round(x.querySelector('code').scrollWidth)).join(',') + ']' : ''); }).join(' | ') : '';
    return { i: i + 1, h: Math.round(r.height), scrollH: el.scrollHeight, clientH: el.clientHeight, contentBottom: Math.round(maxBottom), overflow: el.scrollHeight - el.clientHeight, worst, kids, imagesOk: fonts.every(Boolean) };
  });
})()`);
for (const p of out) { console.log(`page ${String(p.i).padStart(2)} h=${p.h} scrollH=${p.scrollH} overflow=${p.overflow > 0 ? '+' + p.overflow : p.overflow} contentBottom=${p.contentBottom} imgs=${p.imagesOk ? 'ok' : 'MISSING'} ${p.overflow > 0 ? '<< ' + p.worst : ''}`); if (p.kids) console.log('        ' + p.kids); }
ws.close(); kill();
process.exit(0);
