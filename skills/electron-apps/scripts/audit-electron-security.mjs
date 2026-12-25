#!/usr/bin/env node
// Static scan of an Electron project for risky security settings.
// Usage: node scripts/audit-electron-security.mjs <project-dir>
// Node 20+, no dependencies. Exits 1 if any HIGH finding is reported.
// It is a grep-level scan: it finds candidates for review, not proof of a vulnerability.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, extname } from 'node:path';

const root = process.argv[2];
if (!root) {
  console.error('usage: node audit-electron-security.mjs <project-dir>');
  process.exit(2);
}

const SKIP = new Set(['node_modules', '.git', 'dist', 'out', 'build', 'release', '.vite', '.webpack', 'coverage']);
const CODE = new Set(['.js', '.mjs', '.cjs', '.ts', '.mts', '.cts', '.jsx', '.tsx']);

const RULES = [
  ['HIGH', /nodeIntegration\s*:\s*true/, 'nodeIntegration: true gives renderer content full Node.js access'],
  ['HIGH', /nodeIntegrationInSubFrames\s*:\s*true/, 'nodeIntegrationInSubFrames: true exposes Node to iframes'],
  ['HIGH', /contextIsolation\s*:\s*false/, 'contextIsolation: false lets page scripts reach preload globals'],
  ['HIGH', /sandbox\s*:\s*false/, 'sandbox: false runs the renderer without the Chromium sandbox'],
  ['HIGH', /webSecurity\s*:\s*false/, 'webSecurity: false disables same-origin policy'],
  ['HIGH', /allowRunningInsecureContent\s*:\s*true/, 'allowRunningInsecureContent: true loads http content into https pages'],
  ['HIGH', /exposeInMainWorld\([^)]*\bipcRenderer\b\s*\)/, 'ipcRenderer exposed wholesale through contextBridge'],
  ['HIGH', /exposeInMainWorld\([\s\S]{0,200}?:\s*ipcRenderer\s*[,}]/, 'ipcRenderer object exposed as a property through contextBridge'],
  ['MEDIUM', /webviewTag\s*:\s*true/, '<webview> enabled; validate attributes in will-attach-webview'],
  ['MEDIUM', /experimentalFeatures\s*:\s*true/, 'experimentalFeatures enabled'],
  ['MEDIUM', /enableBlinkFeatures/, 'enableBlinkFeatures used; review each feature'],
  ['MEDIUM', /shell\.openExternal\(/, 'shell.openExternal: make sure the URL is validated (https allowlist)'],
  ['MEDIUM', /loadURL\(\s*['"`]http:\/\//, 'loadURL over plain http'],
  ['MEDIUM', /ipcRenderer\.sendSync\(/, 'sendSync blocks the renderer; prefer invoke/handle'],
  ['LOW', /\bremote\b.*require\(['"]@electron\/remote/, '@electron/remote in use; prefer explicit IPC'],
  ['LOW', /setPermissionRequestHandler/, 'permission handler present; confirm it denies by default'],
];

const findings = [];
const files = [];
let sawBrowserWindow = false;
let sawOpenHandler = false;
let sawNavigateGuard = false;
let sawIpcHandle = false;
let sawSenderCheck = false;

function walk(dir) {
  for (const name of readdirSync(dir)) {
    if (SKIP.has(name)) continue;
    const p = join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) walk(p);
    else if (st.size < 2_000_000) files.push(p);
  }
}

walk(root);

for (const file of files) {
  const ext = extname(file);
  const rel = relative(root, file);
  if (CODE.has(ext)) {
    const text = readFileSync(file, 'utf8');
    if (/new\s+BrowserWindow\s*\(/.test(text)) sawBrowserWindow = true;
    if (/setWindowOpenHandler/.test(text)) sawOpenHandler = true;
    if (/will-navigate/.test(text)) sawNavigateGuard = true;
    if (/ipcMain\.(handle|on)\(/.test(text)) sawIpcHandle = true;
    if (/senderFrame|event\.sender(Frame)?\.url|validateSender/.test(text)) sawSenderCheck = true;
    const lines = text.split('\n');
    for (const [sev, re, msg] of RULES) {
      const m = re.exec(text);
      if (!m) continue;
      const line = text.slice(0, m.index).split('\n').length;
      findings.push({ sev, where: `${rel}:${line}`, msg, code: lines[line - 1].trim().slice(0, 120) });
    }
  } else if (ext === '.html') {
    const text = readFileSync(file, 'utf8');
    if (!/Content-Security-Policy/i.test(text)) {
      findings.push({ sev: 'MEDIUM', where: rel, msg: 'HTML page without a Content-Security-Policy meta tag (fine only if CSP is set via headers)', code: '' });
    } else if (/unsafe-eval/.test(text)) {
      findings.push({ sev: 'MEDIUM', where: rel, msg: "CSP allows 'unsafe-eval'", code: '' });
    }
  }
}

if (sawBrowserWindow && !sawOpenHandler) findings.push({ sev: 'MEDIUM', where: '(project)', msg: 'No setWindowOpenHandler found: window.open and target=_blank are not controlled', code: '' });
if (sawBrowserWindow && !sawNavigateGuard) findings.push({ sev: 'MEDIUM', where: '(project)', msg: "No 'will-navigate' guard found: renderer can navigate to arbitrary origins", code: '' });
if (sawIpcHandle && !sawSenderCheck) findings.push({ sev: 'MEDIUM', where: '(project)', msg: 'IPC handlers found but no sender validation (event.senderFrame) detected', code: '' });

const order = { HIGH: 0, MEDIUM: 1, LOW: 2 };
findings.sort((a, b) => order[a.sev] - order[b.sev]);
for (const f of findings) {
  console.log(`${f.sev.padEnd(6)} ${f.where}  ${f.msg}${f.code ? `\n         ${f.code}` : ''}`);
}
const high = findings.filter((f) => f.sev === 'HIGH').length;
console.log(`\nScanned ${files.length} files: ${high} high, ${findings.length - high} other finding(s).`);
if (!sawBrowserWindow) console.log('Note: no new BrowserWindow() found; is this the right directory?');
process.exit(high ? 1 : 0);
