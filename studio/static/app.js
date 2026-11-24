// Pixel Studio page: plugin renders, part/bone/note overlays, multi-area notes, quest log with states.
const $ = s => document.querySelector(s);
const COLORS = ["#ff5470","#3ee08f","#ffcf3f","#4fb4ff","#ff9c2b","#b46cff","#46f0f0","#ff6ad5","#bcf60c","#ffb3b3","#16c5b0","#e6beff","#c08a4a","#ff8a5c","#aaffc3","#9aa83a"];
const STATE_COL = {open:"--open", reopened:"--reopened", fixed:"--fixed", accepted:"--accepted"};
const STAGES = [["brief","Brief"],["design","Design"],["views","Views"],["skeleton","Skeleton"],["segment","Segment"],
                ["cels","Cels"],["motion","Motion"],["assembly","Assembly"],["polish","Polish"],["export","Export"]];
const S = {summary:null, dir:null, frame:0, zoom:8, img:null, layerImgs:{}, hidden:new Set(), bones:[], threads:[],
           pending:[], version:-1, bust:0, flash:null, online:null,
           stageView:"polish", skel:null, segPart:null, dragJoint:null, paint:null, labelsImg:null,
           cels:null, motion:null, checks:null, play:null, playImgs:null, busy:null, progress:null, brief:null, anim:null};
const VIEW_STAGES = ["brief", "skeleton", "segment", "cels"];   // stages that show the design views; the rest show plugin renders
const OPEN_STAGES = ["brief", "skeleton", "segment", "cels", "motion", "assembly", "polish"];
const DIRS8 = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"];
const REVIEW_STAGES = ["skeleton", "segment", "cels", "assembly"];
const MOTION_DEFAULTS = {walk:{frames:8, stride:28, knee:40, arm:22, elbow:12, bob:2},
                         run:{frames:6, stride:40, knee:70, arm:35, elbow:60, bob:3}, idle:{frames:8, breath:1, sway:2}};
const isMotion = () => S.stageView === "motion" || S.stageView === "assembly";
const esc = s => String(s).replace(/[<>&"]/g, ch => ({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;"}[ch]));

async function api(path, body){
  const r = await fetch(path, body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {});
  if(r.status === 503) setStudio(false);
  if(!r.ok) throw new Error(await r.text());
  return (r.headers.get("Content-Type") || "").includes("json") ? r.json() : r;
}
function setStudio(ok){
  $("#studio").className = "link " + (ok ? "ok" : "bad");
  $("#studio span").textContent = ok ? "STUDIO ONLINE" : "STUDIO RECONNECTING";
  const was = S.online; S.online = ok;
  return was === false && ok;                       // true when the studio has just come back
}
const loadImg = src => new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = src; });
const doc = () => S.summary.directions[S.dir];
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

function stageMap(){
  const now = STAGES.findIndex(s => s[0] === S.summary.stage);
  $("#map").innerHTML = STAGES.map(([id, label], i) =>
    (i ? '<span class="road" aria-hidden="true"></span>' : "") +
    `<span class="node ${i < now ? "done" : i === now ? "now" : ""}" ${i === now ? 'aria-current="step"' : ""}><b>${i}</b>${label}` +
    (S.progress && S.progress.stages && S.progress.stages[id] ? `<small>${S.progress.stages[id].approved}/${S.progress.stages[id].items}</small>` : "") +
    "</span>").join("");
  for(const n of $("#map").querySelectorAll(".node")){
    const id = STAGES[+n.querySelector("b").textContent][0];
    if(!OPEN_STAGES.includes(id)) continue;
    n.classList.add("open-able"); n.tabIndex = 0; n.setAttribute("role", "button");
    n.classList.toggle("viewing", id === S.stageView);
    n.onclick = n.onkeydown = e => { if(e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
      stopPlay(); S.stageView = id; S.frame = isMotion() && doc().frames > 1 ? 1 : 0; S.checks = null; stageMap(); refresh(); };
  }
  document.fonts.ready.then(() => { const cur = $("#map .now"), m = $("#map");   // after the pixel font has set the node widths
    if(cur) m.scrollLeft = cur.getBoundingClientRect().left - m.getBoundingClientRect().left + m.scrollLeft - (m.clientWidth - cur.offsetWidth) / 2; });
}

async function init(){
  try { S.summary = await api("/api/summary"); setStudio(true); }
  catch(e){ setStudio(false); $("#name").textContent = "WAITING FOR STUDIO…"; return setTimeout(init, 3000); }
  $("#name").textContent = S.summary.name;
  S.progress = await api("/api/progress").catch(() => null);
  document.title = `${S.summary.name} · Pixel Studio`;
  S.stageView = VIEW_STAGES.includes(S.summary.stage) ? S.summary.stage : "polish";
  stageMap();
  const dirs = Object.keys(S.summary.directions);
  S.dir = dirs[0];
  $("#dirs").innerHTML = "";
  for(const d of dirs){ const b = document.createElement("button"); b.textContent = d; b.onclick = () => { stopPlay(); S.dir = d; S.frame = isMotion() && S.summary.directions[d].frames > 1 ? 1 : 0; S.paint = null; S.checks = null; refresh(); }; $("#dirs").append(b); }
  await refresh(); poll();
}

async function refresh(){
  [...$("#dirs").children].forEach(b => b.classList.toggle("on", b.textContent.replace(" ✔", "") === S.dir));
  const d = doc();
  $("#frame").max = d.frames - 1; $("#frame").value = S.frame; $("#fnum").textContent = `${S.frame + 1}/${d.frames}`;
  const q = `dir=${encodeURIComponent(S.dir)}&frame=${S.frame}&b=${S.bust}`;
  $(".timeline").hidden = VIEW_STAGES.includes(S.stageView);
  if(VIEW_STAGES.includes(S.stageView)){
    S.img = await loadImg(`/api/view?dir=${encodeURIComponent(S.dir)}&b=${S.bust}`);
    S.skel = await api("/api/skeleton");
    S.labelsImg = S.stageView === "segment" ? await loadImg(`/api/segment/labels?dir=${encodeURIComponent(S.dir)}&b=${S.bust}`).catch(() => null) : null;
    S.cels = S.stageView === "cels" ? await api(`/api/cels?dir=${encodeURIComponent(S.dir)}`) : null;
    S.brief = await api("/api/brief").catch(() => null);
    S.progress = await api("/api/progress").catch(() => S.progress);
    S.threads = await api("/api/threads");
    [...$("#dirs").children].forEach(b => b.textContent = b.textContent.replace(" ✔", "") + (S.stageView === "skeleton" && S.skel.approved.includes(b.textContent.replace(" ✔", "")) ? " ✔" : ""));
    $("#layers").innerHTML = ""; stageBar(); draw(); threadList(); counts();
    return;
  }
  $("#stagebar").innerHTML = ""; $("#threed").hidden = true; $("#celgrid").hidden = true;
  if(isMotion()){
    S.brief = await api("/api/brief"); S.progress = await api("/api/progress");
    if(!S.anim || !S.brief.animations.some(a => a.name === S.anim)) S.anim = S.brief.animations[0].name;
    S.motion = S.brief.animations.find(a => a.name === S.anim); stageBar(); }
  S.img = await loadImg(`/api/render?${q}&kind=composite`);
  S.layerImgs = {};
  if($("#t-parts").checked)
    for(const l of d.layers.filter(l => !l.group)) S.layerImgs[l.index] = await loadImg(`/api/render?${q}&kind=layer&layer=${l.index}`);
  S.bones = $("#t-bones").checked ? await api(`/api/bones?dir=${encodeURIComponent(S.dir)}&frame=${S.frame}`) : [];
  S.threads = await api("/api/threads");
  layerList(); draw(); threadList(); counts();
}

function fitZoom(){
  const v = $("#view"), d = doc();
  return Math.max(2, Math.min(16, Math.floor(Math.min((v.clientWidth - 8) / d.width, (window.innerHeight * .62) / d.height))));
}

function draw(){
  const d = doc(), z = S.zoom = fitZoom(), c = $("#canvas"), g = c.getContext("2d");
  c.width = d.width * z; c.height = d.height * z; g.imageSmoothingEnabled = false;
  g.drawImage(S.img, 0, 0, c.width, c.height);
  if(S.stageView === "skeleton") return drawSkeleton(g, z), drawNotes(g, z);
  if(S.stageView === "segment"){
    if(S.labelsImg){ g.globalAlpha = .55; g.drawImage(S.labelsImg, 0, 0, c.width, c.height); g.globalAlpha = 1; }
    if(S.paint){ g.fillStyle = css("--gold"); for(const k of S.paint.cells){ const [x, y] = k.split(",").map(Number); g.fillRect(x*z, y*z, z, z); } }
    return drawNotes(g, z);
  }
  if(S.stageView === "cels" || S.stageView === "brief") return drawNotes(g, z);
  if($("#t-parts").checked){
    for(const l of d.layers.filter(l => !l.group && !S.hidden.has(l.index) && S.layerImgs[l.index])){
      const off = document.createElement("canvas"); off.width = d.width; off.height = d.height;
      const o = off.getContext("2d"); o.drawImage(S.layerImgs[l.index], 0, 0);
      o.globalCompositeOperation = "source-in"; o.fillStyle = COLORS[l.index % COLORS.length]; o.fillRect(0, 0, d.width, d.height);
      g.globalAlpha = .5; g.drawImage(off, 0, 0, c.width, c.height); g.globalAlpha = 1;
    }
  }
  if($("#t-bones").checked){
    const byLayer = Object.fromEntries(S.bones.map(b => [b.layer, b]));
    g.font = "10px Silk, monospace";
    for(const b of S.bones){
      const p = byLayer[b.parent], bx = b.x * z, by = b.y * z;   // pivots are pixel-edge coordinates already
      if(p){ g.strokeStyle = "#0b0b18"; g.lineWidth = 5; line(g, p.x*z, p.y*z, bx, by); g.strokeStyle = "#f4f1e6"; g.lineWidth = 2; line(g, p.x*z, p.y*z, bx, by); }
      g.fillStyle = "#0b0b18"; g.fillRect(bx - 5, by - 5, 10, 10); g.fillStyle = "#ff5470"; g.fillRect(bx - 3, by - 3, 6, 6);
      label(g, b.name, bx + 7, by - 7, "#f4f1e6");
    }
  }
  drawNotes(g, z);
}
function drawNotes(g, z){
  if($("#t-comments").checked){
    for(const t of S.threads.filter(t => t.direction === S.dir && t.frame === S.frame)){
      const [x, y, w, h] = t.rect, col = css(STATE_COL[t.state]);
      pixelBox(g, x*z, y*z, w*z, h*z, col, S.flash === t.name ? 4 : 2);
      label(g, t.name, x*z, y*z - 4, col);
    }
  }
  for(const p of S.pending){ const [x, y, w, h] = p.rect; g.setLineDash([6, 4]); pixelBox(g, x*z, y*z, w*z, h*z, css("--gold"), 2); g.setLineDash([]); label(g, p.label, x*z, y*z - 4, css("--gold")); }
}
function stageBar(){
  const bar = $("#stagebar"); bar.innerHTML = ""; $("#threed").hidden = S.stageView !== "skeleton";
  $("#celgrid").hidden = S.stageView !== "cels";
  const btn = (label, cls, fn) => { const b = document.createElement("button"); b.className = `pbtn ${cls}`; b.textContent = label;
    b.onclick = async () => { b.disabled = true; try { await fn(); } finally { b.disabled = false; } }; bar.append(b); return b; };
  if(S.stageView === "skeleton"){
    const approved = S.skel.approved.includes(S.dir);
    btn("SOLVE", "go", async () => { S.skel.solved = await api("/api/skeleton/solve", {}); stageBar(); draw(); });
    btn(approved ? "✔ APPROVED" : "APPROVE VIEW", approved ? "ok" : "", async () => { S.skel = await api("/api/skeleton/approve", {dir: S.dir, approved: !approved}); refresh(); });
    const f = S.skel.solved ? S.skel.solved.flagged.filter(r => r[0] === S.dir) : null, all = S.skel.solved ? S.skel.solved.flagged.length : 0;
    const msg = document.createElement("span"); msg.className = "silk stagemsg";
    msg.textContent = !S.skel.solved ? "DRAG JOINTS ONTO THE ART, THEN SOLVE" : f.length ? `${f.length} JOINT(S) DISAGREE HERE · ${all} IN ALL VIEWS` : `ALL AGREE HERE · ${all} IN ALL VIEWS`;
    bar.append(msg); draw3d();
  }
  if(S.stageView === "segment"){
    btn("SPLIT", "go", async () => { await api("/api/segment", {dir: S.dir}); S.bust++; await refresh(); });
    btn("CHECK FILLS", "", async () => {
      const r = await api("/api/segment/check", {dir: S.dir});
      const out = document.createElement("div"); out.className = "fills";
      const rows = Object.entries(r);
      out.innerHTML = rows.length ? rows.map(([p, v]) => { const n = (v.plus || 0) + (v.minus || 0);
        return `<span class="chip"><i style="background:var(${n ? "--rose" : "--mint"})"></i>${esc(p)} ${n}</span>`; }).join("") : '<span class="silk stagemsg">SPLIT FIRST: NO LIMB LAYERS YET</span>';
      bar.querySelector(".fills")?.remove(); bar.append(out);
    });
    const hint = document.createElement("span"); hint.className = "silk stagemsg";
    hint.textContent = S.segPart ? `PAINTING ${S.segPart.toUpperCase()}: DRAG ON THE SPRITE` : "PICK A PART, THEN DRAG TO PAINT IT";
    bar.append(hint);
    const pal = document.createElement("div"); pal.className = "parts";
    S.summary.parts.forEach((p, i) => { const c = document.createElement("button"); c.className = "pchip" + (S.segPart === p ? " on" : "");
      c.innerHTML = `<i style="background:${COLORS[i % COLORS.length]}"></i>${esc(p)}`; c.onclick = () => { S.segPart = S.segPart === p ? null : p; stageBar(); }; pal.append(c); });
    bar.append(pal);
  }
  if(S.stageView === "cels") celBar(bar, btn);
  if(S.stageView === "brief") briefBar(bar, btn);
  if(S.stageView === "segment") approveBtn(bar, btn, "segment", S.dir, "APPROVE SPLIT");
  if(isMotion()) motionBar(bar, btn);
}

function say(bar, text, cls = ""){
  const m = document.createElement("span"); m.className = `silk stagemsg ${cls}`; m.textContent = text; bar.append(m); return m;
}
async function busy(bar, text, fn){            // a long plugin job: the bar says so until it ends
  S.busy = text; bar.querySelectorAll(".pbtn").forEach(b => b.disabled = true);
  const m = say(bar, text, "working");
  try { return await fn(); }
  catch(e){ let t = String(e.message || e); try { t = JSON.parse(t).error; } catch(_){} m.textContent = "REFUSED: " + t; m.className = "silk stagemsg bad"; throw e; }
  finally { S.busy = null; }
}

function celBar(bar, btn){
  const e = S.cels || {parts:[], angles:[], approved:[]}, own = e.part_angles || {};
  const angsOf = p => own[p] || e.angles;                      // each part is turned only to the angles it needs
  const total = e.parts.reduce((n, p) => n + angsOf(p).length, 0), ok = e.approved.length;
  btn("BUILD CELS", "go", () => busy(bar, "BUILDING… THE PLUGIN TURNS EVERY PART (RotSprite)", async () => {
    await api("/api/cels/build", {dir: S.dir}); S.cels = await api(`/api/cels?dir=${encodeURIComponent(S.dir)}`); S.bust++; stageBar(); }));
  if(total) btn(ok === total ? "✔ ALL APPROVED" : "APPROVE ALL", ok === total ? "ok" : "", async () => {
    S.cels = await api("/api/cels/approve", {dir: S.dir}); stageBar(); });
  say(bar, total ? `${ok} OF ${total} CELS APPROVED · CLICK A CEL TO APPROVE OR REJECT IT` :
    "BUILD CELS: EACH PART PRE-TURNED AT THE ANGLES THE MOTION NEEDS");
  const g = $("#celgrid");
  if(!total){ g.innerHTML = ""; return; }
  const key = (p, a) => `${p}|${a}`;
  g.innerHTML = `<table><thead><tr><th></th>${e.angles.map(a => `<th>${a > 0 ? "+" : ""}${a}°</th>`).join("")}</tr></thead><tbody>` +
    e.parts.map(p => `<tr><th>${esc(p)}</th>${e.angles.map(a => !angsOf(p).includes(a) ? "<td></td>" :
      `<td><button class="cel ${e.approved.includes(key(p, a)) ? "on" : ""}" data-p="${esc(p)}" data-a="${a}" aria-label="${esc(p)} ${a} degrees">` +
      `<img src="/api/cels/img?dir=${encodeURIComponent(S.dir)}&part=${encodeURIComponent(p)}&angle=${a}&b=${S.bust}" alt=""></button></td>`).join("")}</tr>`).join("") +
    "</tbody></table>";
  g.querySelectorAll("img").forEach(i => i.onload = () => { i.width = i.naturalWidth * 2; i.height = i.naturalHeight * 2; });
  g.querySelectorAll(".cel").forEach(b => b.onclick = async () => {
    const r = await api("/api/cels/toggle", {dir: S.dir, part: b.dataset.p, angle: +b.dataset.a});
    const k = key(b.dataset.p, b.dataset.a); S.cels.approved = S.cels.approved.filter(x => x !== k).concat(r.approved ? [k] : []);
    stageBar(); });
}

function approveBtn(bar, btn, stage, item, label){
  const ok = S.progress && S.progress.approved && (S.progress.approved[stage] || []).includes(item);
  btn(ok ? "✔ APPROVED" : label, ok ? "ok" : "", async () => {
    S.progress = await api("/api/approve", {stage, item, author: "person", approved: !ok}); stageMap(); stageBar(); });
}

function briefBar(bar, btn){
  const b = S.brief; if(!b) return say(bar, "NO BRIEF YET");
  const box = document.createElement("div"); box.className = "brief";
  const sel = (id, opts, v) => `<select id="${id}">${opts.map(o => `<option ${o === v ? "selected" : ""}>${o}</option>`).join("")}</select>`;
  box.innerHTML =
    `<label class="silk wide">PROMPT <textarea id="b-prompt" rows="2">${esc(b.prompt || "")}</textarea></label>` +
    `<label class="silk">SIZE <input id="b-size" type="number" min="16" max="64" value="${b.size}"></label>` +
    `<label class="silk">BODY <input id="b-body" value="${esc(b.body)}" readonly></label>` +
    `<span class="silk path">PATH: ${b.size < 32 ? "POSE DRAWING" : "ANGLE CELS"}</span>` +
    `<div class="silk wide">DIRECTIONS ${DIRS8.map(d => `<label class="dtog"><input type="checkbox" data-d="${d}" ${b.directions.includes(d) ? "checked" : ""}>${d}</label>`).join("")}</div>` +
    `<div class="silk wide">REVIEW ${REVIEW_STAGES.map(st => `<label>${st.toUpperCase()} ${sel("r-" + st, st === "assembly" ? ["person", "judge", "auto"] : ["person", "judge"], b.review[st])}</label>`).join("")}</div>` +
    `<div class="silk wide anims">ANIMATIONS ${b.animations.map((a, i) => `<span class="chip">${esc(a.name)} · ${esc(a.template || "keyframes")} · ${a.fps || 10} FPS <button class="rm" data-i="${i}" aria-label="Remove ${esc(a.name)}">×</button></span>`).join("")}` +
    `<input id="b-new" placeholder="new animation name" aria-label="New animation name"> ${sel("b-tpl", ["walk", "run", "idle"], "idle")}<button class="pbtn" id="b-add">+ ADD</button></div>`;
  bar.append(box);
  const anims = b.animations.slice();
  box.querySelectorAll(".rm").forEach(r => r.onclick = () => { anims.splice(+r.dataset.i, 1); S.brief = {...b, animations: anims}; stageBar(); });
  box.querySelector("#b-add").onclick = () => { const n = box.querySelector("#b-new").value.trim().toLowerCase(); if(!n) return;
    S.brief = {...b, animations: anims.concat([{name: n, template: box.querySelector("#b-tpl").value, settings: {}, fps: 10}])}; stageBar(); };
  btn("SAVE BRIEF", "go", async () => {
    const nb = {...S.brief, prompt: box.querySelector("#b-prompt").value, size: +box.querySelector("#b-size").value,
      directions: [...box.querySelectorAll("[data-d]")].filter(c => c.checked).map(c => c.dataset.d),
      review: Object.fromEntries(REVIEW_STAGES.map(st => [st, box.querySelector("#r-" + st).value]))};
    try { S.brief = await api("/api/brief", nb); S.progress = await api("/api/progress"); stageMap(); stageBar(); say(bar, "SAVED"); }
    catch(e){ let t = String(e.message || e); try { t = JSON.parse(t).error; } catch(_){} stageBar(); say(bar, "REFUSED: " + t, "bad"); }
  });
}

function motionBar(bar, btn){
  const pick = document.createElement("label"); pick.className = "silk animpick";
  pick.innerHTML = `ANIMATION <select id="m-anim">${(S.brief ? S.brief.animations : []).map(a => `<option ${a.name === S.anim ? "selected" : ""}>${esc(a.name)}</option>`).join("")}</select>`;
  pick.querySelector("select").onchange = ev => { stopPlay(); S.anim = ev.target.value; S.checks = null; S.motion = S.brief.animations.find(a => a.name === S.anim); stageBar(); };
  bar.append(pick);
  const m = S.motion || {name:"walk", template:"walk", settings:{}, fps:10}, custom = !m.template;
  const box = document.createElement("div"); box.className = "motion";
  const tpl = custom ? "custom" : m.template, vals = custom ? {} : {...MOTION_DEFAULTS[tpl], ...m.settings};
  box.innerHTML = `<label class="silk">MOTION <select id="m-tpl">${["walk", "run", "idle"].map(t => `<option ${t === tpl ? "selected" : ""}>${t}</option>`).join("")}` +
    (custom ? `<option selected value="custom">${esc(m.name)} (agent keyframes)</option>` : "") + "</select></label>" +
    Object.entries(vals).map(([k, v]) => `<label class="silk">${k.toUpperCase()} <input type="number" step="any" data-k="${k}" value="${v}"></label>`).join("") +
    `<label class="silk">FPS <input type="number" id="m-fps" min="1" max="60" value="${m.fps || 10}"></label>`;
  bar.append(box);
  box.querySelector("#m-tpl").onchange = ev => { const t = ev.target.value; if(t === "custom") return;
    S.motion = {name: m.name, template: t, settings: {}, fps: +box.querySelector("#m-fps").value || 10}; stageBar(); };
  const spec = () => custom ? {...m, fps: +box.querySelector("#m-fps").value || 10} :
    {name: m.name, template: tpl, fps: +box.querySelector("#m-fps").value || 10,
     settings: Object.fromEntries([...box.querySelectorAll("input[data-k]")].map(i => [i.dataset.k, +i.value]))};
  btn("SAVE MOTION", "", async () => { S.motion = await api("/api/motion", spec()); stageBar(); say(bar, "SAVED"); });
  btn("ASSEMBLE", "go", () => busy(bar, "SAVING… FRAMES GO INTO THE .PAS", async () => {
    S.motion = await api("/api/motion", spec());
    const r = await api("/api/assemble", {dir: S.dir, name: m.name});
    if(r.error){ S.checks = null; stageBar(); say(bar, r.error === "unapproved" ? `APPROVE THE CELS FIRST: ${r.missing.length} WAITING` : "BUILD THE CELS FIRST", "bad"); return; }
    S.checks = r.checks; S.summary = await api("/api/summary"); S.bust++; S.frame = r.first; stopPlay(); await refresh();
    pop(r.checks.every(c => !c.pinholes && !c.islands) ? "CLEAN!" : "+1 ★"); }));
  const tag = (doc().tags || []).find(t => t.name === m.name), n = tag ? tag.to - tag.from + 1 : 0;
  if(n > 0) btn(S.play ? "■ STOP" : "▶ PLAY", "", () => S.play ? (stopPlay(), stageBar()) : startPlay(tag));
  if(n > 0) approveBtn(bar, btn, "assembly", `${S.dir}/${m.name}`, "APPROVE ANIMATION");
  if(S.checks){
    const out = document.createElement("div"); out.className = "fills";
    out.innerHTML = S.checks.map(c => { const bad = c.pinholes + c.islands;
      return `<span class="chip" title="pinholes ${c.pinholes}, stray islands ${c.islands}"><i style="background:var(${bad ? "--rose" : "--mint"})"></i>F${c.frame} ${bad ? `${c.pinholes}+${c.islands}` : "OK"}</span>`; }).join("");
    bar.append(out);
  } else if(!n) say(bar, "PICK A MOTION, APPROVE THE CELS, THEN ASSEMBLE");
}
function pop(text){ const p = $("#pop"); p.textContent = text; p.classList.remove("go"); void p.offsetWidth; p.classList.add("go"); }
async function startPlay(tag){
  const d = doc(), n = tag.to - tag.from + 1, fps = (S.motion && S.motion.fps) || 10;
  S.playImgs = await Promise.all([...Array(n)].map((_, i) => loadImg(`/api/render?dir=${encodeURIComponent(S.dir)}&frame=${tag.from + i}&b=${S.bust}&kind=composite`)));
  let k = 0;
  S.play = setInterval(() => { const c = $("#canvas"), g = c.getContext("2d"); g.imageSmoothingEnabled = false;
    g.clearRect(0, 0, c.width, c.height); g.drawImage(S.playImgs[k], 0, 0, c.width, c.height);
    $("#fnum").textContent = `${tag.from + k + 1}/${d.frames}`; k = (k + 1) % n; }, 1000 / fps);
  stageBar();
}
function stopPlay(){ if(S.play){ clearInterval(S.play); S.play = null; } }
function drawSkeleton(g, z){
  const J = (S.skel.views[S.dir] || {}), flagged = {};
  if(S.skel.solved) for(const [d, j, px] of S.skel.solved.flagged) if(d === S.dir) flagged[j] = px;
  for(const [j, p] of Object.entries(S.summary.parents)) if(p && J[j] && J[p]){
    g.strokeStyle = "#0b0b18"; g.lineWidth = 5; line(g, J[p][0]*z, J[p][1]*z, J[j][0]*z, J[j][1]*z);
    g.strokeStyle = "#f4f1e6"; g.lineWidth = 2; line(g, J[p][0]*z, J[p][1]*z, J[j][0]*z, J[j][1]*z); }
  for(const [j, [x, y]] of Object.entries(J)){
    const bad = j in flagged, s = 5, side = j.endsWith("_l") ? "#3ee08f" : j.endsWith("_r") ? "#ff9c2b" : "#ffcf3f";
    g.fillStyle = "#0b0b18"; g.fillRect(x*z - s - 2, y*z - s - 2, 2*s + 4, 2*s + 4);
    g.fillStyle = bad ? "#ff5470" : S.dragJoint === j ? "#ffffff" : side; g.fillRect(x*z - s, y*z - s, 2*s, 2*s);
    if(bad || S.dragJoint === j) label(g, bad ? `${j} ${flagged[j]}px` : j, x*z + s + 3, y*z - s, bad ? "#ff5470" : "#f4f1e6");
  }
}
function draw3d(){
  const c = $("#c3d"), g = c.getContext("2d"); g.clearRect(0, 0, c.width, c.height);
  const sol = S.skel && S.skel.solved;
  if(!sol){ g.fillStyle = "#a9a7c9"; g.font = "10px Silk, monospace"; g.fillText("SOLVE TO SEE 3D", 50, 110); return; }
  const t = (+$("#yaw").value) * Math.PI / 180, P = {};
  const pts = Object.entries(sol.joints), ys = pts.map(([, p]) => p[1]);
  const lo = Math.min(...ys), hi = Math.max(...ys), k = (c.height - 30) / Math.max(1, hi - lo);
  for(const [j, [x, y, zz]] of pts) P[j] = [c.width / 2 + (x * Math.cos(t) + zz * Math.sin(t)) * k, 15 + (y - lo) * k];
  g.lineWidth = 3; g.strokeStyle = "#f4f1e6";
  for(const [j, p] of Object.entries(S.summary.parents)) if(p && P[j] && P[p]) line(g, ...P[p], ...P[j]);
  for(const [j, [x, y]] of Object.entries(P)){ g.fillStyle = j.endsWith("_l") ? "#3ee08f" : j.endsWith("_r") ? "#ff9c2b" : "#ffcf3f"; g.fillRect(x - 3, y - 3, 6, 6); }
}
$("#yaw").oninput = draw3d;
function line(g, x0, y0, x1, y1){ g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); }
function pixelBox(g, x, y, w, h, col, lw){ g.lineWidth = lw + 2; g.strokeStyle = "#0b0b18"; g.strokeRect(x, y, w, h); g.lineWidth = lw; g.strokeStyle = col; g.strokeRect(x, y, w, h); }
function label(g, text, x, y, col){
  g.font = "700 10px Silk, monospace"; const w = g.measureText(text).width + 6;
  g.fillStyle = "#0b0b18"; g.fillRect(x, y - 11, w, 13); g.fillStyle = col; g.fillText(text, x + 3, y - 1);
}

function layerList(){
  const ul = $("#layers"); ul.innerHTML = "";
  if(!$("#t-parts").checked) return;
  for(const l of doc().layers.filter(l => !l.group)){
    const li = document.createElement("li"), cb = document.createElement("input");
    cb.type = "checkbox"; cb.checked = !S.hidden.has(l.index); cb.id = `layer-${l.index}`;
    cb.onchange = () => { cb.checked ? S.hidden.delete(l.index) : S.hidden.add(l.index); draw(); };
    const sw = document.createElement("span"); sw.className = "sw"; sw.style.background = COLORS[l.index % COLORS.length];
    const lab = document.createElement("label"); lab.htmlFor = cb.id; lab.textContent = l.name;
    li.append(cb, sw, lab); ul.append(li);
  }
}

// --- markers: every drag adds a box (works with touch); each gets its own note; × drops one, Esc drops all
let drag = null;
const cell = (e, el) => { const r = el.getBoundingClientRect(), d = doc();
  return [Math.max(0, Math.min(d.width - 1, Math.floor((e.clientX - r.left) / S.zoom))), Math.max(0, Math.min(d.height - 1, Math.floor((e.clientY - r.top) / S.zoom)))]; };
$("#canvas").addEventListener("pointerdown", e => {
  e.target.setPointerCapture(e.pointerId);
  if(S.stageView === "skeleton"){                     // grab the nearest joint within 10 screen px
    const r = e.target.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    let best = null, bd = 10;
    for(const [j, [x, y]] of Object.entries(S.skel.views[S.dir] || {})){ const dd = Math.hypot(x * S.zoom - mx, y * S.zoom - my); if(dd < bd){ bd = dd; best = j; } }
    S.dragJoint = best; draw(); return;
  }
  if(S.stageView === "segment"){
    if(!S.segPart) return;
    S.paint = {cells: new Set()}; S.paint.cells.add(cell(e, e.target).join(",")); draw(); return;
  }
  const [x, y] = cell(e, e.target); drag = {x0: x, y0: y};
});
$("#canvas").addEventListener("pointermove", e => {
  if(S.stageView === "skeleton" && S.dragJoint){
    const [x, y] = cell(e, e.target); S.skel.views[S.dir][S.dragJoint] = [x + .5, y + .5]; draw(); return;
  }
  if(S.stageView === "segment" && S.paint){ S.paint.cells.add(cell(e, e.target).join(",")); draw(); return; }
  if(!drag) return;
  const [x1, y1] = cell(e, e.target);
  const rect = [Math.min(drag.x0, x1), Math.min(drag.y0, y1), Math.abs(x1 - drag.x0) + 1, Math.abs(y1 - drag.y0) + 1];
  if(!drag.box){ drag.box = {rect, text: "", label: `#${S.pending.length + 1}`}; S.pending.push(drag.box); } else drag.box.rect = rect;
  draw();
});
window.addEventListener("pointerup", async () => {
  if(S.stageView === "skeleton" && S.dragJoint){
    const j = S.dragJoint, [x, y] = S.skel.views[S.dir][j]; S.dragJoint = null;
    await api("/api/skeleton/joint", {dir: S.dir, joint: j, x, y}); S.skel = await api("/api/skeleton"); stageBar(); draw(); return;
  }
  if(S.stageView === "segment" && S.paint){
    const pixels = [...S.paint.cells].map(k => k.split(",").map(Number)); S.paint = null;
    await api("/api/segment/paint", {dir: S.dir, part: S.segPart, pixels}); S.bust++; refresh(); return;
  }
  if(drag){ drag = null; pendingList(); }
});
window.addEventListener("keydown", e => {
  if(e.target.tagName === "TEXTAREA" || e.target.tagName === "INPUT") return;
  if(e.key === "Escape"){ S.pending = []; pendingList(); draw(); }
  if(e.key === "ArrowRight") step(1);
  if(e.key === "ArrowLeft") step(-1);
});

function pendingList(){
  const ol = $("#pending"); ol.innerHTML = "";
  S.pending.forEach((p, i) => {
    p.label = `#${i + 1}`;
    const li = document.createElement("li"), m = document.createElement("span"), ta = document.createElement("textarea");
    m.className = "marker"; m.textContent = p.label;
    ta.id = `pending-${i}`; ta.rows = 2; ta.value = p.text;
    ta.placeholder = `What should change here? (${p.rect[2]}×${p.rect[3]} px at ${p.rect[0]},${p.rect[1]})`;
    ta.setAttribute("aria-label", `Note for marker ${p.label}`);
    ta.oninput = () => { p.text = ta.value; sendState(); };
    const rm = document.createElement("button"); rm.textContent = "×"; rm.className = "pbtn rm"; rm.setAttribute("aria-label", `Drop marker ${p.label}`);
    rm.onclick = () => { S.pending.splice(i, 1); pendingList(); draw(); };
    li.append(m, ta, rm); ol.append(li);
  });
  sendState(); draw();
}
const sendState = () => { $("#send").disabled = !S.pending.length || !S.pending.every(q => q.text.trim()); };
$("#send").onclick = async () => {
  const b = $("#send"); b.disabled = true; b.textContent = "SAVING…";
  try {
    await api("/api/comment", {dir: S.dir, frame: S.frame, author: "person", areas: S.pending.map(p => ({rect: p.rect, text: p.text.trim()}))});
    S.pending = []; pendingList(); await refresh();   // a note changes no pixels: no new render
  } finally { b.textContent = "SEND NOTES ▶"; sendState(); }
};

// --- instructions for the agent: a thread with no area
const msgState = () => { $("#msgsend").disabled = !$("#msg").value.trim(); };
async function sendMessage(){
  const text = $("#msg").value.trim(); if(!text) return;
  const b = $("#msgsend"); b.disabled = true; b.textContent = "SENDING…";
  try { await api("/api/message", {text, author: "person"}); $("#msg").value = ""; S.threads = await api("/api/threads"); threadList(); counts(); }
  finally { b.textContent = "SEND ▶"; msgState(); }
}
$("#msg").addEventListener("input", msgState);
$("#msg").addEventListener("keydown", e => { if(e.key === "Enter" && !e.shiftKey){ e.preventDefault(); sendMessage(); } });
$("#msgsend").onclick = sendMessage;

function threadList(){
  const ul = $("#threads"); ul.innerHTML = "";
  if(!S.threads.length){ ul.innerHTML = '<li class="empty">No quests yet. Mark an area to start one.</li>'; return; }
  const order = {open: 0, reopened: 0, fixed: 1, accepted: 2};
  for(const t of S.threads.slice().sort((a, b) => order[a.state] - order[b.state] || b.name.localeCompare(a.name))){
    const li = document.createElement("li");
    const where = (t.key ? '<span class="badge">CHECK</span> ' : "") + (t.kind === "message" ? "✉ MESSAGE" : `${esc(t.direction)} · FRAME ${t.frame + 1}`);
    li.innerHTML = `<div class="qhead"><span class="qname">${esc(t.name)}</span><span class="qwhere">${where}</span>` +
      `<span class="state ${t.state}">${t.state === "fixed" ? "CHECK ME" : t.state.toUpperCase()}</span></div>` +
      t.comments.map(c => `<p class="c ${esc(c.author)}"><b>${esc(c.author)}</b>${esc(c.text)}</p>`).join("");
    const act = document.createElement("div"); act.className = "act";
    const btn = (label, cls, fn) => { const b = document.createElement("button"); b.textContent = label; b.className = `pbtn ${cls}`; b.onclick = ev => { ev.stopPropagation(); fn(b); }; act.append(b); };
    if(t.state === "fixed"){ btn("✔ ACCEPT", "ok", () => setState(t.name, "accepted")); btn("↺ REOPEN", "warn", () => setState(t.name, "reopened")); }
    btn("REPLY", "", b => {
      if(act.querySelector("textarea")) return;
      const ta = document.createElement("textarea"); ta.rows = 2; ta.id = `reply-${t.name}`; ta.placeholder = "Enter sends, Shift+Enter for a new line";
      ta.setAttribute("aria-label", `Reply to ${t.name}`); ta.onclick = ev => ev.stopPropagation();
      ta.onkeydown = async ev => { if(ev.key === "Enter" && !ev.shiftKey && ta.value.trim()){ ev.preventDefault(); await api("/api/reply", {name: t.name, text: ta.value.trim(), author: "person"}); ta.blur(); refresh(); } };
      act.append(ta); ta.focus();
    });
    li.append(act);
    if(t.kind !== "message") li.onclick = () => { if(t.key && !isMotion()){ S.stageView = "motion"; stageMap(); }
      S.dir = t.direction; S.frame = t.frame; S.flash = t.name; refresh(); setTimeout(() => { S.flash = null; draw(); }, 1200); };
    ul.append(li);
  }
}
async function setState(name, state){
  await api("/api/state", {name, state, author: "person"});
  if(state === "accepted"){ const p = $("#pop"); p.textContent = "+1 ★"; p.classList.remove("go"); void p.offsetWidth; p.classList.add("go"); }
  refresh();
}
function counts(){
  const n = s => S.threads.filter(t => t.state === s).length, total = S.threads.length, done = n("accepted");
  const chip = (label, col, v) => `<span class="chip"><i style="background:var(${col})"></i>${label} ${v}</span>`;
  $("#counts").innerHTML = chip("OPEN", "--open", n("open") + n("reopened")) + chip("CHECK", "--fixed", n("fixed")) + chip("DONE", "--accepted", done);
  $("#xpfill").style.width = total ? `${100 * done / total}%` : "0";
  $("#xptext").textContent = `${done}/${total}`;
  $("#xpbar").setAttribute("aria-valuemax", total); $("#xpbar").setAttribute("aria-valuenow", done);
}
function step(k){ const d = doc(); S.frame = (S.frame + k + d.frames) % d.frames; refresh(); }
$("#prev").onclick = () => step(-1); $("#next").onclick = () => step(1);
$("#frame").oninput = e => { S.frame = +e.target.value; refresh(); };
["#t-parts", "#t-bones", "#t-comments"].forEach(id => $(id).onchange = refresh);
$("#t-checker").onchange = e => $("#view").classList.toggle("checker", e.target.checked);   // off: the canvas is plainly transparent
window.addEventListener("resize", () => S.img && draw());

async function poll(){
  try {
    const info = await api("/api/info"), v = info.review;
    if(setStudio(info.studio)){ S.bust++; await refresh(); }
    if(info.studio) $("#studio span").textContent = info.writes ? `SAVING TO .PAS (${info.writes})` : "STUDIO ONLINE";
    const typing = document.activeElement && document.activeElement.closest && document.activeElement.closest("#threads");
    if(S.version !== -1 && v !== S.version && !typing){ S.bust++; await refresh(); }
    if(!typing) S.version = v;   // while a reply is being typed, keep the old version so the refresh runs after
  } catch(e){ /* the header shows the studio state */ }
  setTimeout(poll, 2000);
}
init();
