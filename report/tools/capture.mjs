// Drives headless Edge/Chrome over CDP to capture the report evidence:
// public notes list, owner edit success (Mina) and refused edit (Kai), admin list.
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

fs.mkdirSync(OUT, { recursive: true });
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'blog-report-'));

function findChrome() {
  const lp = process.env.LOCALAPPDATA;
  const list = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    lp && path.join(lp, 'Google/Chrome/Application/chrome.exe'),
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/google-chrome',
  ];
  const f = list.find((p) => p && fs.existsSync(p));
  if (!f) throw new Error('no Chrome/Edge found');
  return f;
}

const child = spawn(findChrome(), ['--headless=new', `--user-data-dir=${profile}`, '--remote-debugging-port=0', '--no-first-run',
  '--no-default-browser-check', '--disable-extensions', '--hide-scrollbars', '--mute-audio', '--disable-gpu',
  '--use-angle=swiftshader', '--enable-unsafe-swiftshader', `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore', windowsHide: true });
const kill = () => { if (child.exitCode != null) return; try { execFileSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' }); } catch { try { child.kill(); } catch {} } };
process.on('exit', kill);

const portFile = path.join(profile, 'DevToolsActivePort');
let port = null;
for (let i = 0; i < 150 && !port; i++) { await sleep(100); try { port = parseInt(fs.readFileSync(portFile, 'utf8'), 10) || null; } catch {} }
if (!port) throw new Error('browser did not start');

const ver = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json();
const ws = new WebSocket(ver.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.addEventListener('open', r, { once: true }); ws.addEventListener('error', j, { once: true }); });
let id = 0; const pend = new Map(); const subs = [];
ws.addEventListener('message', (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } else subs.forEach((f) => f(m));
});
const send = (method, params = {}, sessionId) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
const { result: { targetId } } = await send('Target.createTarget', { url: 'about:blank' });
const { result: { sessionId } } = await send('Target.attachToTarget', { targetId, flatten: true });
const S = async (m, p) => { const r = await send(m, p, sessionId); if (r.error) throw new Error(`${m}: ${r.error.message}`); return r.result; };
const ev = async (x) => { const r = await S('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error('js: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text)); return r.result.value; };

await S('Page.enable'); await S('Runtime.enable'); await S('Network.enable');
await S('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });

const waitLoad = (ms = 20000) => new Promise((resolve) => {
  let done = false; const t0 = Date.now();
  const timer = setTimeout(() => { if (!done) { done = true; resolve(false); } }, ms);
  const sub = (m) => { if (!done && m.method === 'Page.loadEventFired') { done = true; clearTimeout(timer); resolve(true); } };
  subs.push(sub);
});
const settle = async (ms = 1000) => {
  try { await ev('document.fonts ? document.fonts.ready.then(() => 1) : 1'); } catch {}
  await sleep(ms);
};
async function nav(url, wait = 1100) {
  const p = waitLoad();
  await S('Page.navigate', { url });
  await p;
  await settle(wait);
  return ev('location.href');
}
async function click(selector, wait = 1200) {
  const p = waitLoad();
  const ok = await ev(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return 0; el.click(); return 1; })()`);
  if (!ok) throw new Error('missing ' + selector);
  await p;
  await settle(wait);
  return ev('location.href');
}
async function fillLogin(user, pass) {
  await ev(`(() => {
    const u = document.querySelector('#id_username, input[name=username]');
    const p = document.querySelector('#id_password, input[name=password]');
    if (!u || !p) return 0;
    u.value = ${JSON.stringify(user)}; u.dispatchEvent(new Event('input', { bubbles: true }));
    p.value = ${JSON.stringify(pass)}; p.dispatchEvent(new Event('input', { bubbles: true }));
    return 1;
  })()`);
  return click('form button[type=submit], form input[type=submit]');
}
async function shot(name, full = false) {
  let params = { format: 'png', fromSurface: true };
  if (full) {
    const m = await S('Page.getLayoutMetrics');
    const w = Math.ceil(m.cssContentSize.width), h = Math.ceil(m.cssContentSize.height);
    params = { ...params, captureBeyondViewport: true, clip: { x: 0, y: 0, width: w, height: h, scale: 1 } };
  }
  const { data } = await S('Page.captureScreenshot', params);
  const file = path.join(OUT, name);
  fs.writeFileSync(file, Buffer.from(data, 'base64'));
  console.log('saved', name);
  return file;
}

// ---------------------------------------------------------------- 1. guest
await nav(`${BASE}/journal/`, 1600);
await shot('01-public-notes.png', true);

// guest trying to write -> login with ?next=
await nav(`${BASE}/journal/new/`);
const guestUrl = await ev('location.href');
console.log('guest redirected to', guestUrl);
await shot('02-guest-login-required.png', false);

// ---------------------------------------------------------------- 2. Mina publishes
await fillLogin('mina', 'MinaBlog!2026');
await settle(1200);
console.log('after mina login', await ev('location.href'));
await shot('03-mina-new-note-empty.png', false);

const noteTitle = 'A short note from Mina';
const noteTitle2 = 'A short note from Mina, retitled';
const noteText = [
  'Mina wrote this short note after signing in, to show that a signed-in account can publish a new post.',
  '',
  'The first paragraph becomes the summary on the notes list. The next step edits only the title, and the post keeps the same address and author.',
  '',
  '## What this note checks',
  '',
  'It is the working example for the permission table: publish as Mina, change the title as Mina, then let Kai try the same edit link.',
].join('\n');
const fillEditor = async (title, text) => ev(`(() => {
  const t = document.querySelector('#id_title'), x = document.querySelector('#id_text');
  if (!t || !x) return 0;
  t.focus(); t.value = ${JSON.stringify(title)}; t.dispatchEvent(new Event('input', { bubbles: true }));
  x.focus(); x.value = ${JSON.stringify(text)}; x.dispatchEvent(new Event('input', { bubbles: true }));
  return 1;
})()`);
if (!(await fillEditor(noteTitle, noteText))) throw new Error('editor fields missing');
await sleep(300);
await shot('04-mina-new-note-filled.png', false);
await click('form.jform button[type=submit]', 900);
const createdUrl = await ev('location.href');
console.log('created', createdUrl);
await sleep(200);
await shot('05-mina-published.png', false);

// ---------------------------------------------------------------- 3. Mina edits the title
const editUrl = createdUrl.replace(/\/$/, '') + '/edit/';
await nav(editUrl, 900);
await shot('06-mina-edit-form.png', false);
if (!(await fillEditor(noteTitle2, noteText))) throw new Error('editor fields missing');
// keep only the title changed; submit
await click('form.jform button[type=submit]', 700);
const savedUrl = await ev('location.href');
console.log('after save', savedUrl);
await shot('07-mina-edit-saved.png', false);

// refresh to prove persistence
await nav(savedUrl, 1200);
await shot('08-mina-reloaded.png', false);

// ---------------------------------------------------------------- 4. Kai is refused
await S('Network.clearBrowserCookies');
await nav(`${BASE}/accounts/login/?next=${encodeURIComponent(editUrl)}`, 900);
await fillLogin('kai', 'KaiBlog!2026');
const kaiLanded = await ev('location.href');
console.log('kai landed', kaiLanded);
// Kai opens the edit URL again on purpose
await nav(editUrl, 900);
const kaiStatus = await ev('document.title');
console.log('kai edit page title:', kaiStatus);
await shot('09-kai-edit-refused.png', true);

// Kai reads the note: no edit button
await nav(createdUrl, 1000);
await shot('10-kai-reads-note.png', false);

// ---------------------------------------------------------------- 5. admin (as Mina)
await S('Network.clearBrowserCookies');
await nav(`${BASE}/admin/login/?next=/admin/blogs/blogpost/`, 900);
await fillLogin('mina', 'MinaBlog!2026');
console.log('admin at', await ev('location.href'));
await settle(800);
await shot('11-admin-blogposts.png', false);
await nav(`${BASE}/admin/blogs/blogpost/add/`, 900);
await shot('12-admin-add-post.png', false);

console.log(JSON.stringify({ createdUrl, savedUrl, editUrl, guestUrl, kaiLanded }, null, 2));
ws.close(); kill();
process.exit(0);
