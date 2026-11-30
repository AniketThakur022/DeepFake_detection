// VaaniKavach demo UI: plain JavaScript, no external dependencies.
const $ = (id) => document.getElementById(id);
const api = (path, opts) => fetch(path, opts).then(async (r) => {
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
});
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let samples = [], recorded = null, thresholds = { medium: 40, high: 70 }, timeline = [];

// ---------------------------------------------------------------- start-up
async function init() {
  try {
    const h = await api("/v1/health");
    $("health").textContent = h.model_ready ? `model ready · v${h.version}` : "model not trained yet";
    $("health").className = "pill " + (h.model_ready ? "ok" : "bad");
    $("channel").innerHTML = h.channels.map((c) => `<option value="${c}">${c === "as_is" ? "as recorded (no codec)" : c}</option>`).join("");
  } catch (e) { $("health").textContent = "server unreachable"; $("health").className = "pill bad"; }
  samples = await api("/v1/samples").catch(() => []);
  $("sample").innerHTML = samples.map((s, i) => `<option value="${i}">${esc(s.title)}</option>`).join("") || "<option>no samples bundled</option>";
  $("csample").innerHTML = samples.filter((s) => s.enrol).map((s) => `<option value="${esc(s.file)}">${esc(s.title)}</option>`).join("");
  pickSample();
  refreshContacts(); refreshEvents(); loadMetrics(); drawTimeline();
}
function pickSample() {
  const s = samples[$("sample").value];
  if (!s) return;
  $("sampleInfo").textContent = `${s.description} · truth: ${s.truth} · source: ${s.source}`;
  $("player").src = "/static/samples/" + s.file;
  $("file").value = ""; recorded = null;
}
$("sample").onchange = pickSample;

// ---------------------------------------------------------------- rendering
function setGauge(risk, tier) {
  const v = risk == null ? 0 : Math.max(0, Math.min(100, risk));
  $("arc").setAttribute("stroke-dasharray", `${(283 * v) / 100} 283`);
  $("arc").style.visibility = v < 0.5 ? "hidden" : "visible";
  $("arc").style.stroke = tier === "high" ? "var(--red)" : tier === "medium" ? "var(--amber)" : "var(--teal)";
  $("score").textContent = risk == null ? "–" : Math.round(v);
}
function showDecision(d) {
  setGauge(d.risk, d.tier);
  $("tier").className = "tier " + d.tier; $("tier").textContent = d.tier + " risk";
  $("action").textContent = d.action;
  $("warn").hidden = !d.pre_transaction_warning;
  $("reasons").innerHTML = d.reasons.map((r) => `<li>${esc(r)}</li>`).join("");
}
function showKeywords(kw) {
  const cats = (kw && kw.categories) || kw || {};
  $("keywords").innerHTML = Object.entries(cats).map(([c, w]) => `<span class="chip" title="${esc(w.join(", "))}">${esc(c)}: ${esc(w.slice(0, 3).join(", "))}</span>`).join("")
    || (kw && kw.available === false ? '<span class="hint">keyword spotting off or unavailable</span>' : '<span class="hint">no risky keywords</span>');
  $("transcriptOut").textContent = kw && kw.transcript ? "Transcript (not stored): " + kw.transcript : "";
}
function drawTimeline() {
  const W = 600, H = 150, n = Math.max(timeline.length, 8), bw = W / n;
  const y = (v) => H - 8 - (v / 100) * (H - 20);
  let g = `<line x1="0" x2="${W}" y1="${y(thresholds.high)}" y2="${y(thresholds.high)}" stroke="#c93c47" stroke-dasharray="4 4"/>` +
          `<line x1="0" x2="${W}" y1="${y(thresholds.medium)}" y2="${y(thresholds.medium)}" stroke="#d9a21b" stroke-dasharray="4 4"/>`;
  timeline.forEach((w, i) => {
    if (!w.scored) { g += `<rect x="${i * bw + 2}" y="${H - 12}" width="${bw - 4}" height="4" fill="#c9c6da"><title>no speech</title></rect>`; return; }
    const col = w.risk >= thresholds.high ? "#c93c47" : w.risk >= thresholds.medium ? "#d9a21b" : "#177e72";
    g += `<rect x="${i * bw + 2}" y="${y(w.risk)}" width="${bw - 4}" height="${H - 8 - y(w.risk)}" rx="3" fill="${col}" opacity=".85"><title>${w.start_s}s: risk ${w.risk}</title></rect>`;
  });
  const pts = timeline.map((w, i) => (w.scored && w.smoothed_risk != null ? `${i * bw + bw / 2},${y(w.smoothed_risk)}` : null)).filter(Boolean);
  if (pts.length > 1) g += `<polyline points="${pts.join(" ")}" fill="none" stroke="#1e1b4b" stroke-width="2.5"/>`;
  $("timeline").innerHTML = g;
}
function showEvidence(summary, last, matches) {
  const rows = [];
  if (summary) rows.push(["Audio", `${summary.duration_s} s, ${summary.scored_windows}/${summary.windows} windows scored`]);
  if (last) rows.push(["Latest window", `spectral ${last.spectral} · prosody ${last.prosody} (0–1, higher = more synthetic)`]);
  if (summary && summary.per_window_ms) rows.push(["Compute / window", Object.entries(summary.per_window_ms).map(([k, v]) => `${k} ${v} ms`).join(", ")]);
  if (matches && matches.length) rows.push(["Voice vs contacts", matches.map((m) => `${m.contact} ${m.similarity}${m.match ? " ✓" : ""}`).join(", ")]);
  $("evidence").innerHTML = rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
}
function showHandshake(h) {
  $("hsBox").hidden = !h;
  if (!h) return;
  $("hsVerdict").className = "tier " + h.verdict; $("hsVerdict").textContent = h.verdict.replace(/_/g, " ");
  $("hsReason").textContent = `${h.contact}: ${h.reason}` + (h.triggered_by ? ` (triggered by ${h.triggered_by})` : "") + ` · ${h.elapsed_ms} ms`;
  $("hsLog").textContent = JSON.stringify(h.transcript, (k, v) => (k === "signature" && typeof v === "string" ? v.slice(0, 24) + "…" : v), 2);
}

// ---------------------------------------------------------------- analyse a recording (REST)
function formFor() {
  const fd = new FormData();
  if (recorded) fd.append("file", recorded, "recording.webm");
  else if ($("file").files[0]) fd.append("file", $("file").files[0]);
  else if (samples[$("sample").value]) fd.append("sample", samples[$("sample").value].file);
  fd.append("channel", $("channel").value); fd.append("number", $("number").value); fd.append("mode", $("mode").value);
  fd.append("use_asr", $("asr").checked); fd.append("transcript", $("transcript").checked);
  return fd;
}
$("analyze").onclick = async () => {
  $("analyze").disabled = true; $("status").textContent = "Analysing…";
  try {
    const r = await api("/v1/analyze", { method: "POST", body: formFor() });
    thresholds = r.thresholds; timeline = r.windows; drawTimeline();
    showDecision(r.decision); showKeywords(r.keywords); showHandshake(r.handshake);
    showEvidence(r.summary, [...r.windows].reverse().find((w) => w.scored), r.speaker_matches);
    $("status").textContent = `Done in ${r.summary.total_ms} ms of detector time.`;
  } catch (e) { $("status").textContent = "Error: " + e.message; }
  $("analyze").disabled = false; refreshEvents();
};

// ---------------------------------------------------------------- microphone
let recorder = null;
$("rec").onclick = async () => {
  if (recorder && recorder.state === "recording") { recorder.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = () => { recorded = new Blob(chunks, { type: recorder.mimeType }); stream.getTracks().forEach((t) => t.stop());
      $("rec").textContent = "● Record from microphone"; $("recState").textContent = " recording ready: press Analyse"; };
    recorder.start(); $("rec").textContent = "■ Stop recording"; $("recState").textContent = " recording…";
  } catch (e) { $("recState").textContent = " microphone not available: " + e.message; }
};

// ---------------------------------------------------------------- live call simulation (WebSocket)
$("live").onclick = async () => {
  const s = samples[$("sample").value];
  if (!s) return;
  $("live").disabled = true; $("status").textContent = "Streaming sample as a live call…";
  timeline = []; drawTimeline(); showHandshake(null);
  try {
    const buf = await (await fetch("/static/samples/" + s.file)).arrayBuffer();
    const ctx = new OfflineAudioContext(1, 1, 16000);
    const audio = await ctx.decodeAudioData(buf);
    const off = new OfflineAudioContext(1, Math.ceil(audio.duration * 16000), 16000);
    const src = off.createBufferSource(); src.buffer = audio; src.connect(off.destination); src.start();
    const pcm = (await off.startRendering()).getChannelData(0);
    const ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/v1/stream");
    ws.binaryType = "arraybuffer";
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    ws.onmessage = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.type === "window") { timeline.push(m); drawTimeline(); if (m.decision) showDecision(m.decision); if (m.scored) showEvidence(null, m, null); }
      else if (m.type === "keywords") showKeywords(m);
      else if (m.type === "final") { showDecision(m.decision); showKeywords({ categories: m.keywords }); showHandshake(m.handshake);
        showEvidence(null, [...timeline].reverse().find((w) => w.scored), m.speaker_matches); $("status").textContent = "Call ended."; refreshEvents(); }
    };
    ws.send(JSON.stringify({ type: "start", number: $("number").value, mode: $("mode").value, use_asr: $("asr").checked }));
    $("player").currentTime = 0; $("player").play().catch(() => {});
    const step = 4000;                                   // 250 ms of audio per message, sent in real time
    for (let i = 0; i < pcm.length; i += step) {
      const chunk = pcm.subarray(i, i + step), out = new Int16Array(chunk.length);
      for (let j = 0; j < chunk.length; j++) out[j] = Math.max(-1, Math.min(1, chunk[j])) * 32767;
      ws.send(out.buffer);
      await new Promise((r) => setTimeout(r, 250));
    }
    ws.send(JSON.stringify({ type: "stop" }));
  } catch (e) { $("status").textContent = "Error: " + (e.message || e); }
  $("live").disabled = false;
};

// ---------------------------------------------------------------- contacts and handshake
async function refreshContacts() {
  const list = await api("/v1/contacts").catch(() => []);
  const keep = $("number").value;
  $("number").innerHTML = '<option value="unknown">Unknown / new number</option><option value="known">Known number (not a protected contact)</option>' +
    list.map((c) => `<option value="contact:${esc(c.name)}">Caller ID shows ${esc(c.name)}'s number</option>`).join("");
  if ([...$("number").options].some((o) => o.value === keep)) $("number").value = keep;
  const opt = (vals, cur) => vals.map(([v, t]) => `<option value="${v}" ${v === cur ? "selected" : ""}>${t}</option>`).join("");
  $("contacts").innerHTML = list.map((c) => `
    <div class="contact"><b>${esc(c.name)}</b> <span class="hint">paired phone · key ${esc(c.device.public_key.slice(0, 10))}…</span>
      <div class="row">
        <div><label>${esc(c.name)}'s phone is…</label><select data-c="${esc(c.name)}" data-k="state">${opt([["idle", "idle (not in a call)"], ["in_call_with_you", "on a call with you"], ["in_call_other", "on another call"], ["offline", "offline"]], c.device.state)}</select></div>
        <div><label>${esc(c.name)} answers the prompt…</label><select data-c="${esc(c.name)}" data-k="human">${opt([["none", "no answer yet"], ["not_me", "“Not me”"], ["its_me", "“It's me”"]], c.device.human)}</select></div>
      </div>
      <div class="row">
        <div><label>Verify manually as</label><select id="origin-${esc(c.name)}">${opt([["unknown_number", "unknown number"], ["contact_number", "their own number shown"], ["voice_note", "voice note"]], "unknown_number")}</select></div>
        <div><label>Attack on the relay</label><select id="tamper-${esc(c.name)}">${opt([["", "none"], ["forge", "forged reply"], ["flip", "edited reply"], ["replay", "replayed reply"]], "")}</select></div>
      </div>
      <button class="mini" data-verify="${esc(c.name)}" type="button">Verify caller now</button>
      <button class="mini ghost" data-del="${esc(c.name)}" type="button">Remove</button>
    </div>`).join("");
  document.querySelectorAll("#contacts select[data-c]").forEach((el) => (el.onchange = () =>
    api(`/v1/handshake/devices/${encodeURIComponent(el.dataset.c)}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ [el.dataset.k]: el.value }) })));
  document.querySelectorAll("[data-verify]").forEach((b) => (b.onclick = async () => {
    const n = b.dataset.verify;
    const h = await api("/v1/handshake/query", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contact: n, origin: $("origin-" + n).value, tamper: $("tamper-" + n).value || null }) });
    showHandshake(h); refreshEvents();
  }));
  document.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => { await api(`/v1/contacts/${encodeURIComponent(b.dataset.del)}`, { method: "DELETE" }); refreshContacts(); }));
}
$("enrol").onclick = async () => {
  const fd = new FormData(); fd.append("name", $("cname").value || "Contact");
  if ($("cfile").files[0]) fd.append("file", $("cfile").files[0]); else fd.append("sample", $("csample").value);
  $("enrol").disabled = true;
  try { await api("/v1/contacts", { method: "POST", body: fd }); } catch (e) { alert(e.message); }
  $("enrol").disabled = false; refreshContacts(); refreshEvents();
};

// ---------------------------------------------------------------- log and metrics
async function refreshEvents() {
  const ev = await api("/v1/events").catch(() => []);
  $("events").querySelector("tbody").innerHTML = ev.map((e) => `<tr><td>${e.time}</td><td>${esc(e.kind)}${e.contact ? " · " + esc(e.contact) : ""}</td>
    <td>${e.risk ?? ""}</td><td>${e.tier ? `<span class="tier ${e.tier}">${e.tier}</span>` : ""}</td><td>${esc((e.keywords || []).join(", "))}</td>
    <td>${esc(e.voice_match || "")}</td><td>${esc(e.handshake || e.verdict || "")}</td></tr>`).join("");
}
async function loadMetrics() {
  try {
    const m = await api("/v1/metrics");
    let html = `<p>${esc(m.meta.note)} Windows: train ${m.counts.train.windows}, dev ${m.counts.dev.windows}, test ${m.counts.test.windows}.</p>
      <table><caption>Fused detector on held-out test sets (equal error rate, %)</caption><tr><th>Test set</th><th>Clean</th><th>Phone channel</th></tr>`;
    for (const [name, r] of Object.entries(m.test)) html += `<tr><td>${esc(name)}</td><td>${r.clean.fusion.eer_pct ?? "–"}</td><td>${r.phone.fusion.eer_pct ?? "–"}</td></tr>`;
    $("metrics").innerHTML = html + "</table><p>Full tables: models/eval_report.md in the repository.</p>";
  } catch (e) { $("metrics").textContent = "No evaluation available yet."; }
}
init();
