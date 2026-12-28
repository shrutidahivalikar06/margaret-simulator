// Records the student, sends each turn to the server, plays Margaret's reply.
const $ = (id) => document.getElementById(id);
let sessionId = null, helpMessage = "", halted = false, recorder = null, chunks = [], busy = false, player = null, stopTimer = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;  // textContent: never inject HTML
  if (cls) node.className = cls;
  return node;
}
function addMessage(who, text) {
  const names = { margaret: "Margaret", student: "You", system: "Simulator (out of character)" };
  const box = el("div", undefined, "msg " + who);
  box.append(el("b", names[who]), el("span", text));
  $("chat").append(box);
  $("chat").scrollTop = $("chat").scrollHeight;
}
const setStatus = (text) => { $("status").textContent = text; };
function setBusy(value) {
  busy = value;
  for (const id of ["talk", "finish"]) $(id).disabled = value;
  $("typed").querySelector("button").disabled = value;
}

async function api(path, body) {
  const response = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}

// ---- speaking -----------------------------------------------------------
function stopSpeaking() {
  if (player) { player.pause(); player = null; }
  if (window.speechSynthesis) speechSynthesis.cancel();
}
function browserVoice(text, outOfCharacter) {
  if (!window.speechSynthesis) return;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-AU";
  u.rate = outOfCharacter ? 1 : 0.85;    // Margaret is slower and a little lower
  u.pitch = outOfCharacter ? 1 : 0.9;
  speechSynthesis.speak(u);
}
async function say(text, style) {
  stopSpeaking();
  if (halted) return;
  if ($("fastVoice").checked) return browserVoice(text);
  try {
    const data = await api(`/api/session/${sessionId}/speak`, { text, style });
    if (halted) return;
    player = new Audio("data:audio/wav;base64," + data.audio);
    $("timing").dataset.voice = data.ms;
    showTiming();
    await player.play();
  } catch (error) {
    console.warn("Falling back to browser voice:", error.message);
    browserVoice(text);
  }
}

// ---- recording: convert whatever the browser records to 16 kHz mono WAV --
async function toWavBase64(blob) {
  const ctx = new AudioContext();
  const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  await ctx.close();
  const offline = new OfflineAudioContext(1, Math.ceil(decoded.duration * 16000), 16000);
  const source = offline.createBufferSource();
  source.buffer = decoded; source.connect(offline.destination); source.start();
  const samples = (await offline.startRendering()).getChannelData(0);
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const write = (at, s) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  write(0, "RIFF"); view.setUint32(4, 36 + samples.length * 2, true); write(8, "WAVEfmt ");
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true); view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  write(36, "data"); view.setUint32(40, samples.length * 2, true);
  samples.forEach((s, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 0x7fff, true));
  const bytes = new Uint8Array(view.buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

function stopRecording() {
  clearTimeout(stopTimer);
  if (recorder && recorder.state === "recording") recorder.stop();
}
async function toggleRecording() {
  if (recorder && recorder.state === "recording") return stopRecording();
  stopSpeaking();
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch { return setStatus("Microphone not available. Allow access, or type instead."); }
  chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    if (halted) return;
    $("talk").classList.remove("recording");
    $("talk").textContent = "🎤 Tap to speak";
    try { await sendTurn({ audio: await toWavBase64(new Blob(chunks, { type: recorder.mimeType })) }); }
    catch (error) { setStatus("Could not read the recording: " + error.message); }
  };
  recorder.start();
  stopTimer = setTimeout(stopRecording, 30000);
  $("talk").classList.add("recording");
  $("talk").textContent = "⏹ Tap when you've finished";
  setStatus("Listening…");
}

// ---- conversation -------------------------------------------------------
function showTrainer(t, data) {
  $("trust").value = t.trust;
  $("trustNum").textContent = t.trust + "/100";
  $("stage").textContent = `Margaret is ${t.stage}. Real concern shared: ${t.fear_shared ? "yes" : "not yet"}.`;
  if (data) {
    const list = (data.behaviours || []).map((b) => b.replaceAll("_", " ")).join(", ") || "nothing notable";
    $("observed").textContent = `Last turn: ${list} (trust ${data.change >= 0 ? "+" : ""}${data.change})`;
    $("timing").dataset.think = data.ms;
  }
  $("timing").dataset.usd = t.usd;
  showTiming();
}
function showTiming() {
  const d = $("timing").dataset;
  $("timing").textContent = `Understand + reply: ${d.think || "–"} ms · Voice: ${d.voice || "–"} ms · ` +
    `Model cost so far (paid-tier estimate): US$${d.usd || 0}`;
}

async function sendTurn(payload) {
  if (busy) return;
  setBusy(true);
  setStatus("Margaret is thinking…");
  try {
    const data = await api(`/api/session/${sessionId}/turn`, payload);
    if (halted) return;
    if (data.stepped_out) return stepOut(data);
    if (!data.reply) { setStatus("I didn't catch that. Try again."); return; }
    addMessage("student", data.heard);
    addMessage("margaret", data.reply);
    showTrainer(data.trainer, data);
    setStatus("");
    say(data.reply, data.style);
    if (data.limit_reached) await finish();
  } catch (error) {
    setStatus("Something went wrong: " + error.message);
  } finally {
    setBusy(false);
  }
}

function lockControls() { $("controls").hidden = true; setStatus(""); }
function stepOut(data) {
  halted = true;
  stopSpeaking();
  if (data.heard) addMessage("student", data.heard);
  addMessage("system", data.reply);
  lockControls();
  browserVoice(data.reply, true);  // deliberately a different, plain voice
}

async function finish() {
  stopSpeaking();
  setStatus("Preparing your feedback…");
  $("finish").disabled = true;
  try {
    const data = await api(`/api/session/${sessionId}/end`);
    lockControls();
    if (data.stepped_out) return;
    renderReport(data);
  } catch (error) {
    setStatus("Could not get feedback: " + error.message);
    $("finish").disabled = false;
  }
}

function renderReport(data) {
  const report = $("report");
  report.replaceChildren(el("h2", "Your feedback"));
  if (!data.turns) report.append(el("p", "No turns yet, so there is nothing to rate."));
  else {
    if (data.coach) report.append(el("p", data.coach.summary));
    for (const [area, info] of Object.entries(data.areas)) {
      report.append(el("h3", area), el("div", info.rating, "rating"));
      for (const [key, label] of [["did_well", "Worked"], ["watch", "Watch"]]) {
        for (const item of info[key]) report.append(el("blockquote", `${label} (${item.what}): “${item.said}”`));
      }
      const tip = data.coach && data.coach[area.toLowerCase() + "_tip"];
      if (tip) report.append(el("p", "Try: " + tip.replace(/^\s*try:\s*/i, "")));
    }
    report.append(el("p", data.fear_found
      ? "You found out why she was reluctant: a recent slip and embarrassment."
      : "There was a deeper reason for her reluctance that didn't come out. Next time, gently ask what worries her."));
  }
  report.append(el("p", "Automated practice feedback can be wrong. Talk it through with your trainer."));
  const again = el("button", "Practise again", "primary");
  again.onclick = () => location.reload();
  report.append(again);
  report.hidden = false;
  report.scrollIntoView({ behavior: "smooth" });
}

$("start").onclick = async () => {
  try {
    const data = await api("/api/session");
    sessionId = data.id;
    helpMessage = data.help_message;
    $("intro").hidden = true;
    $("practice").hidden = false;
    addMessage("margaret", data.opening);
    showTrainer(data.trainer);
    say(data.opening, data.style);
  } catch (error) { alert(error.message); }
};
$("talk").onclick = toggleRecording;
$("typed").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (!text || busy) return;
  $("text").value = "";
  stopSpeaking();
  sendTurn({ text });
};
$("finish").onclick = finish;
// Works at once, even while a reply is loading or if the server is unreachable.
$("help").onclick = () => {
  stepOut({ reply: helpMessage });
  stopRecording();
  api(`/api/session/${sessionId}/help`).catch(() => {});
};
$("showTrainer").onchange = (e) => { $("trainer").hidden = !e.target.checked; };
