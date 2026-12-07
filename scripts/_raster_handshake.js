// 栅格化握手 SVG（白色、透明底、1024x1024，可用 env 指定 svg 尺寸）——Edge headless + CDP
// 用法: SVG_SIZE=640 OUT=...glyph_raw.png node scripts/_raster_handshake.js
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const PORT = 9223;
const PROFILE = path.join(process.env.TEMP, "easycrm_edge_profile2");
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const HTML = path.resolve(__dirname, "..", "docs", "logo_v2", "handshake.html");
const OUT = process.env.OUT || path.resolve(__dirname, "..", "docs", "logo_v2", "glyph_raw.png");
const SVG_SIZE = process.env.SVG_SIZE || "640";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getJson(url) {
  const res = await fetch(url);
  return res.json();
}

async function waitHttp(url, tries = 50) {
  for (let i = 0; i < tries; i++) {
    try { return await getJson(url); } catch (e) { await sleep(200); }
  }
  throw new Error("CDP not ready: " + url);
}

class WS {
  constructor(url) {
    this.url = url; this.id = 0; this.pending = new Map();
  }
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
    await pws.send("Emulation.setDeviceMetricsOverride", {
      width: 1024, height: 1024, deviceScaleFactor: 1, mobile: false,
    });
    await pws.send("Emulation.setDefaultBackgroundColorOverride", {
      color: { r: 0, g: 0, b: 0, a: 0 },
    });
    await pws.send("Page.navigate", { url: "file:///" + HTML.replace(/\\/g, "/") });
    await sleep(900);
    await pws.send("Runtime.evaluate", {
      expression: `document.querySelector('svg').setAttribute('width', '${SVG_SIZE}');document.querySelector('svg').setAttribute('height', '${SVG_SIZE}');`,
    });
    await sleep(200);
    const shot = await pws.send("Page.captureScreenshot", {
      format: "png",
      clip: { x: 0, y: 0, width: 1024, height: 1024, scale: 1 },
      fromSurface: true,
    });
    fs.writeFileSync(OUT, Buffer.from(shot.data, "base64"));
    console.log("SAVED", OUT, "bytes=", fs.statSync(OUT).size, "svg=", SVG_SIZE);
    bws.close(); pws.close();
  } finally {
    child.kill();
  }
})().catch((e) => { console.error("FAILED", e); process.exit(1); });
