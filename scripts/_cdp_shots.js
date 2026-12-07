// 重新截取 docs/img 截图（新握手 Logo 版）——Edge headless + CDP
// 用法: COOKIE=<session值> node scripts/_cdp_shots.js
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const PORT = 9224;
const PROFILE = path.join(process.env.TEMP, "easycrm_edge_profile3");
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const BASE = "http://127.0.0.1:8081";
const OUT_DIR = path.resolve(__dirname, "..", "docs", "img");
const COOKIE = process.env.COOKIE || "";

const PAGES = [
  ["/dashboard", "dashboard.png"],
  ["/customers", "customers.png"],
  ["/opportunities", "opportunities.png"],
  ["/reports", "reports.png"],
  ["/services", "services.png"],
];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getJson(url) {
  const res = await fetch(url);
  return res.json();
}

async function waitHttp(url, tries = 60) {
  for (let i = 0; i < tries; i++) {
    try { return await getJson(url); } catch (e) { await sleep(200); }
  }
  throw new Error("CDP not ready: " + url);
}

class WS {
  constructor(url) { this.url = url; this.id = 0; this.pending = new Map(); }
  open() {
    return new Promise((resolve, reject) => {
      const ws = new WebSocket(this.url);
      this.ws = ws;
      ws.onopen = () => resolve();
      ws.onerror = (e) => reject(e);
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve: r, reject: j } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          msg.error ? j(new Error(JSON.stringify(msg.error))) : r(msg.result);
        }
      };
    });
  }
  send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++this.id;
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() { try { this.ws.close(); } catch (e) {} }
}

(async () => {
  const child = spawn(EDGE, [
    "--headless=new",
    "--remote-debugging-port=" + PORT,
    "--user-data-dir=" + PROFILE,
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-gpu",
    "--hide-scrollbars",
    "about:blank",
  ], { stdio: "ignore" });

  try {
    const ver = await waitHttp("http://127.0.0.1:" + PORT + "/json/version");
    const bws = new WS(ver.webSocketDebuggerUrl);
    await bws.open();
    const { targetId } = await bws.send("Target.createTarget", { url: "about:blank" });
    await sleep(300);
    const list = await getJson("http://127.0.0.1:" + PORT + "/json/list");
    const target = list.find((t) => t.id === targetId);
    const pws = new WS(target.webSocketDebuggerUrl);
    await pws.open();

    await pws.send("Page.enable");
    await pws.send("Network.enable");
    await pws.send("Emulation.setDeviceMetricsOverride", {
      width: 1440, height: 900, deviceScaleFactor: 2, mobile: false,
    });
    await pws.send("Emulation.setScrollbarsHidden", { hidden: true });
    await pws.send("Network.clearBrowserCookies");

    const shot = async (file) => {
      const res = await pws.send("Page.captureScreenshot", {
        format: "png",
        clip: { x: 0, y: 0, width: 1440, height: 900, scale: 1 },
        fromSurface: true,
      });
      fs.writeFileSync(path.join(OUT_DIR, file), Buffer.from(res.data, "base64"));
      console.log("SAVED", file, fs.statSync(path.join(OUT_DIR, file)).size);
    };

    // 1) 登录页（无会话）
    await pws.send("Page.navigate", { url: BASE + "/login" });
    await sleep(1500);
    await shot("login.png");

    // 2) 登录后各页
    await pws.send("Network.setCookie", {
      name: "session", value: COOKIE, domain: "127.0.0.1", path: "/",
    });
    for (const [url, file] of PAGES) {
      await pws.send("Page.navigate", { url: BASE + url });
      await sleep(1600);
      const { result } = await pws.send("Runtime.evaluate", {
        expression: "location.pathname + '|' + document.title", returnByValue: true,
      });
      console.log("PAGE", url, "->", result.value);
      await shot(file);
    }
    bws.close(); pws.close();
  } finally {
    child.kill();
  }
})().catch((e) => { console.error("FAILED", e); process.exit(1); });
