/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
import {spawn} from "node:child_process";
import assert from "node:assert/strict";
import {readFileSync, writeFileSync, mkdirSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {setTimeout as pause} from "node:timers/promises";
import {createHash} from "node:crypto";

const path = name => fileURLToPath(new URL(name, import.meta.url));
const trace = JSON.parse(readFileSync(path("interchange_pivot_click_trace.json")));
const html = readFileSync(path("review_packet.html"), "utf8");
assert.ok(Buffer.byteLength(html) <= 20_000_000 && !/<select\b|unsafe-inline|unsafe-eval/i.test(html));
const sha = data => createHash("sha256").update(data).digest("hex");
const payload = JSON.parse(html.split('id="ocs-review-payload">')[1].split("</script>")[0]);
assert.equal(sha(Buffer.from(payload.lods[0].b64, "base64")), trace.scene.sha256);
for (const [key, frame] of Object.entries(trace.frames)) {
  assert.equal(sha(Buffer.from(payload.ue5_shot[key].split(",")[1], "base64")), frame.sha256);
}

mkdirSync(path("_renders"), {recursive:true});
const chrome = spawn(process.env.CHROME_EXE || "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--remote-debugging-pipe", "--no-first-run", "--disable-extensions",
   "--disable-background-networking", "--user-data-dir="+path("_renders/packet-profile"), "about:blank"],
  {windowsHide:true, stdio:["ignore","ignore","ignore","pipe","pipe"]});
const pending = new Map(), problems = [];
let page, next = 0, inbox = "";
function request(method, params={}) {
  const id = ++next;
  return new Promise((resolve, reject) => {
    pending.set(id, {resolve, reject});
    chrome.stdio[3].write(JSON.stringify({id, method, params, sessionId:page})+"\0");
  });
}
chrome.stdio[4].setEncoding("utf8").on("data", bytes => {
  const entries = (inbox + bytes).split("\0");
  inbox = entries.pop();
  for (const entry of entries) {
    const {id, result, error, method, params} = JSON.parse(entry);
    if (id) {
      const caller = pending.get(id);
      pending.delete(id);
      if (error) caller.reject(new Error(error.message));
      else caller.resolve(result);
    } else if (method === "Network.requestWillBeSent" && !/^(data|file):/.test(params.request.url)) {
      problems.push(params.request.url);
    } else if (method === "Runtime.exceptionThrown") problems.push(params.exceptionDetails.text);
    else if (method === "Log.entryAdded" && params.entry.level === "error") problems.push(params.entry.text);
  }
});
const evaluate = async expression => {
  const reply = await request("Runtime.evaluate", {expression, returnByValue:true, awaitPromise:true});
  assert.ok(!reply.exceptionDetails, reply.exceptionDetails?.exception?.description);
  return reply.result.value;
};
const resize = (width,height) => request("Emulation.setDeviceMetricsOverride",
  {width,height,deviceScaleFactor:1,mobile:width<600});
async function screenshot(name) {
  await pause(120);
  assert.equal(await evaluate("document.documentElement.scrollWidth<=innerWidth"),true);
  const {data} = await request("Page.captureScreenshot");
  writeFileSync(path("_renders/"+name+".png"), Buffer.from(data,"base64"));
}
const limit = setTimeout(() => {chrome.kill(); throw Error("Offline packet test timed out");}, 90000);
try {
  const {targetId} = await request("Target.createTarget", {url:"about:blank"});
  page = (await request("Target.attachToTarget", {targetId,flatten:true})).sessionId;
  for (const key of ["Page","Runtime","Network","Log"]) await request(key+".enable");
  await request("Network.emulateNetworkConditions", {offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
  await resize(1360,1000);
  await request("Page.navigate", {url:new URL("review_packet.html", import.meta.url).href});
  for (let n=0; n<150 && !await evaluate("document.querySelectorAll('nav button').length===4"); n++) await pause(100);
  assert.deepEqual(problems,[]);
  assert.deepEqual(JSON.parse(await evaluate("document.getElementById('trace').textContent")),trace);
  await screenshot("desktop");
  const pairs = await evaluate('('+ (async function () {
    const $ = id => document.getElementById(id);
    const results = [];
    const shots = JSON.parse($("ocs-review-payload").textContent).ue5_shot;
    for (const item of $("tabs").children) {
      item.click();
      for (const step of $("steps").children) {
        step.click();
        await Promise.all([$("a").decode(),$("b").decode()]);
        const key = (id, caption) => {
          const tick = $(caption).textContent.split(" ").at(-1);
          const frame = $("control").textContent+"_"+tick;
          if (shots[frame] !== $(id).src) throw Error("Image and step disagree for "+frame);
          return frame;
        };
        results.push([key("a","prev"), key("b","next")]);
      }
    }
    $("mode").click();
    $("mix").value = 28;
    $("mix").dispatchEvent(new Event("input"));
    if ($("blend").hidden || getComputedStyle($("b")).opacity!=="0.28") throw Error("Opacity control failed");
    return results;
  }).toString()+')()');
  assert.deepEqual(pairs, trace.events.slice(1).map(e=>[0,1].map(i=>e.control+"_"+(e.ray.tick_before+i))));
  await screenshot("overlay");
  await resize(390,844);
  await evaluate("document.getElementById('mode').click()");
  await screenshot("mobile");
  assert.deepEqual(problems, []);
  console.log("PASS: embedded GLB and 15 frames, 11 offline pairs, overlay, desktop and mobile, no CSP or network errors");
} finally {
  clearTimeout(limit);
  chrome.kill();
}
