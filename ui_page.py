"""The single web page served by app.py (kept as a Python string so the .exe needs no extra files)."""

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TM OBS Switcher</title>
<link rel="icon" type="image/png" href="data:image/png;base64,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">
<style>
  :root { --navy:#1f3864; --line:#d9d9d9; --ok:#1b7f3b; --bad:#b3261e; --warn:#9a6700; --bg:#f6f7f9; }
  * { box-sizing: border-box; }
  body { font-family: "Segoe UI", Arial, sans-serif; margin: 0; background: var(--bg); color: #222; font-size: 14px; }
  header { background: var(--navy); color: #fff; padding: 10px 24px; display: flex; align-items: center; gap: 14px; position: sticky; top: 0; z-index: 5; }
  header h1 { font-size: 18px; margin: 0; font-weight: 600; }
  header .ver { opacity: .7; font-size: 12px; }
  header button { background: transparent; color: #fff; border-color: rgba(255,255,255,.5); }
  .spacer { flex: 1; }
  main { max-width: 1400px; margin: 14px auto; padding: 0 16px; }
  .card { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 16px; margin-bottom: 14px; }
  h2 { font-size: 16px; margin: 0 0 10px; color: var(--navy); }
  p { margin: 6px 0; }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; }
  .box { border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; background: #fcfcfd; }
  button { font: inherit; padding: 6px 12px; border: 1px solid #b5bcc9; background: #fff; border-radius: 6px; cursor: pointer; }
  button:hover:not(:disabled) { background: #eef1f6; }
  button:disabled { opacity: .5; cursor: not-allowed; }
  button.primary { background: var(--navy); color: #fff; border-color: var(--navy); }
  button.primary:hover:not(:disabled) { background: #2b4a85; }
  button.small { padding: 2px 8px; font-size: 12px; }
  #btn-power { font-weight: 700; min-width: 190px; border: 0; }
  #btn-power.on { background: #2e9e57; color: #fff; }
  #btn-power.off { background: #b3261e; color: #fff; }
  input[type=text], input[type=password], input[type=number], select { font: inherit; border: 1px solid #b5bcc9; border-radius: 5px; padding: 4px 6px; background: #fff; }
  input[type=number] { width: 80px; }
  .muted { color: #666; font-size: 13px; }
  .hint { color: #666; font-size: 12px; margin: 0 0 8px; }
  table { border-collapse: collapse; width: 100%; }
  th { text-align: left; background: #eef1f6; font-weight: 600; white-space: nowrap; font-size: 13px; }
  td, th { padding: 5px 6px; border-bottom: 1px solid var(--line); vertical-align: middle; }
  table.edit td { padding: 3px 4px; }
  table.edit input.num { width: 60px; } table.edit input.name { width: 170px; } table.edit input.scene { width: 220px; }
  td.n { color: #888; text-align: right; width: 22px; }
  button.del { border: 0; background: none; color: #999; padding: 2px 6px; font-size: 14px; }
  button.del:hover:not(:disabled) { background: #fdecea; color: var(--bad); }
  tr.empty input { background: #fafbfc; } tr.empty .del, tr.empty .test, tr.empty .on { visibility: hidden; }
  tr.dim td { color: #999; }
  tr.live-active td { background: #f1f8f3; }
  .pill { display: inline-block; padding: 1px 8px; border-radius: 10px; font-size: 12px; background: #eef1f6; }
  .pill.ok { background: #e3f4e8; color: var(--ok); } .pill.bad { background: #fdecea; color: var(--bad); } .pill.warn { background: #fff4d6; color: var(--warn); }
  .ok { color: var(--ok); } .bad { color: var(--bad); } .warn { color: var(--warn); } .gray { color: #888; }
  .big { font-size: 20px; font-weight: 600; }
  #log { max-height: 220px; overflow: auto; font-family: Consolas, monospace; font-size: 12px; background: #f6f7f9; border: 1px solid var(--line); border-radius: 6px; padding: 6px 8px; }
  #log div { white-space: pre-wrap; } #log .t { color: #888; margin-right: 6px; }
  #log .ok { color: var(--ok); } #log .bad { color: var(--bad); } #log .warn { color: var(--warn); } #log .muted { color: #888; }
  .opt { display: grid; grid-template-columns: 290px max-content; justify-items: start; gap: 8px 14px; align-items: center; }
  .seg button { border-radius: 0; margin-left: -1px; } .seg button:first-child { border-radius: 6px 0 0 6px; } .seg button:last-child { border-radius: 0 6px 6px 0; }
  .seg button.on { background: var(--navy); color: #fff; border-color: var(--navy); }
  .pwwrap { position: relative; display: inline-block; }
  .pwwrap input { padding-right: 32px; }
  input[type=password]::-ms-reveal, input[type=password]::-ms-clear { display: none; }
  button.eye { position: absolute; right: 2px; top: 50%; transform: translateY(-50%); border: 0; background: none; padding: 2px 5px; color: #555; line-height: 0; }
  #saved { font-size: 12px; opacity: .85; }
  footer { text-align: center; color: #777; font-size: 12px; margin: 20px 0; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<header>
  <h1>TM OBS Switcher</h1><span class="ver">v__VERSION__</span>
  <span class="spacer"></span>
  <span id="saved"></span>
  <button id="btn-power" class="off" title="Turn automatic scene switching on or off">Switching is OFF</button>
  <button id="btn-quit" title="Stop the app">Quit</button>
</header>
<div id="lost" hidden style="background:#fdecea;color:#b3261e;padding:10px 24px;font-weight:600">The app has stopped, so nothing here will work. Close this window and start TM OBS Switcher again.</div>
<main>

  <div class="card">
    <h2>Live</h2>
    <div class="grid2" style="margin-bottom:12px">
      <div class="box"><div class="muted">OBS</div><div id="obs-line" class="big">-</div><div id="obs-sub" class="muted"></div></div>
      <div class="box"><div class="muted">Tournament Manager</div><div id="tm-line" class="big">-</div><div id="pending" class="muted"></div></div>
    </div>
    <table id="live"><thead><tr><th title="Untick to ignore a field set (e.g. it has its own stream)">Follow</th><th>Field Set ID</th><th>Field set</th><th>Match</th><th>Field (ID)</th><th>Timer</th><th>Audience display</th><th>OBS scene for this field</th><th></th></tr></thead><tbody></tbody></table>
    <p class="hint" style="margin-top:8px">Read straight from Tournament Manager's field set controls (read-only; nothing in TM is changed). The Field Set Control windows can be closed.</p>
    <div id="log"></div>
  </div>

  <div class="card">
    <h2>1. OBS connection</h2>
    <div class="row">
      <label>Host <input type="text" id="obs-host" size="14"></label>
      <label>Port <input type="text" id="obs-port" size="5"></label>
      <label>Password <span class="pwwrap"><input type="password" id="obs-pw" size="18" autocomplete="off"><button type="button" class="eye" id="eye" title="Show or hide the password"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg></button></span></label>
      <label>Switch <select id="obs-target"><option value="program">Program (live output)</option><option value="preview">Preview, when Studio Mode is on</option></select></label>
      <button id="btn-connect" class="primary">Connect</button>
      <span id="obs-msg" class="muted"></span>
    </div>
    <p class="hint" style="margin-top:8px">In OBS: Tools &gt; WebSocket Server Settings &gt; tick Enable WebSocket server. Show Connect Info gives the port and password. The password is saved in the settings file on this computer.</p>
  </div>

  <div class="card">
    <div class="row" style="margin-bottom:6px">
      <h2 style="margin:0">2. Fields &rarr; OBS scenes</h2>
      <span class="spacer"></span>
      <span class="muted">Match fields by</span>
      <span class="seg"><button data-by="name">Field name</button><button data-by="id">Field ID</button></span>
    </div>
    <p class="hint">Three ways to fill this in: <b>Fill from Tournament Manager</b> reads every field set and field (with IDs) from TM; <b>Import CSV</b> takes this app's CSV or the <i>Lookup</i> tab of the TM Display Configurator sheet saved as CSV; or just type field names in the empty row. Field Set columns are optional: leave them blank to match a field in any field set.</p>
    <div class="row" style="margin-bottom:8px">
      <button id="btn-fill" class="primary">Fill from Tournament Manager</button>
      <label><button id="btn-import" type="button">Import CSV</button><input type="file" id="file" accept=".csv,text/csv" hidden></label>
      <button id="btn-export">Export CSV</button>
      <span id="fields-msg" class="muted"></span>
    </div>
    <table class="edit" id="fields"><thead><tr><th></th><th></th><th title="Untick to keep a row but not use it">On</th><th>Field Set ID</th><th>Field Set</th><th>Field ID</th><th>Field</th><th>OBS Scene</th><th></th><th>Check</th></tr></thead><tbody></tbody></table>
    <datalist id="scene-list"></datalist>
  </div>

  <div class="card">
    <h2>3. Audience Display &rarr; OBS scenes (optional)</h2>
    <p class="hint">When a followed field set's Audience Display button changes, switch to this scene. <i>The field's scene</i> goes back to the camera of the field that field set is on.</p>
    <table class="edit" id="modes" style="max-width:640px"><thead><tr><th>Audience display</th><th>Switch OBS to</th></tr></thead><tbody></tbody></table>
  </div>

  <div class="card">
    <h2>4. When to switch</h2>
    <div class="opt">
      <label for="on-queue">Switch when a match is queued on a field</label><input type="checkbox" id="on-queue">
      <label for="on-start">Switch when a match starts</label><input type="checkbox" id="on-start">
      <label for="delay">Wait before switching (seconds)</label><input type="number" id="delay" min="0" max="60" step="0.5">
      <label for="hold">Stay on a scene at least (seconds)</label><input type="number" id="hold" min="0" max="600" step="1">
      <label for="start-on">Switching is ON when the app opens</label><input type="checkbox" id="start-on">
      <label for="poll">Check Tournament Manager every (ms)</label><input type="number" id="poll" min="100" max="2000" step="50">
    </div>
  </div>
  <footer>Changes save automatically to <span id="path"></span><br>Unofficial community tool. Not affiliated with or endorsed by VEX Robotics, the REC Foundation or the Global Robotics and Science Foundation.</footer>
</main>

<script>
let S = null, MODES = [], FIELD = '@field', scenes = [], problems = [], lastLog = 0, saveTimer = null, alive = true;
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

async function api(path, body) {
  try {
    const r = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json','X-TM':'1'}, body:JSON.stringify(body || {})});
    return await r.json();
  } catch (e) { lost(); return {error: 'The app is not running.'}; }
}
function lost() { if (alive) { alive = false; $('lost').hidden = false; } }

// ---------- saving
function scheduleSave() { $('saved').textContent = 'Saving...'; clearTimeout(saveTimer); saveTimer = setTimeout(saveNow, 400); }
async function saveNow() {
  const r = await api('/api/save', {settings: S});
  if (r.error) { $('saved').textContent = r.error; return; }
  $('saved').textContent = 'Saved';
}

// ---------- 1. OBS
function renderObs() {
  $('obs-host').value = S.obs.host; $('obs-port').value = S.obs.port; $('obs-pw').value = S.obs.password; $('obs-target').value = S.obs.target;
}
function readObs() {
  S.obs = {host: $('obs-host').value.trim(), port: parseInt($('obs-port').value) || 4455, password: $('obs-pw').value, target: $('obs-target').value};
}
['obs-host','obs-port','obs-pw','obs-target'].forEach(id => $(id).addEventListener('change', () => { readObs(); scheduleSave(); }));
$('eye').onclick = () => { const i = $('obs-pw'); i.type = i.type === 'password' ? 'text' : 'password'; };
$('btn-connect').onclick = async () => {
  readObs(); clearTimeout(saveTimer); await saveNow();
  $('obs-msg').textContent = 'Connecting...';
  const r = await api('/api/obs/connect');
  $('obs-msg').innerHTML = r.obs && r.obs.connected ? `<span class="ok">Connected - ${r.obs.scenes.length} scenes</span>` : `<span class="bad">${esc(r.obs ? r.obs.error : r.error)}</span>`;
};

// ---------- 2. fields
const COLS = [['field_set_id','num'],['field_set','name'],['field_id','num'],['field','name'],['scene','scene']];
function blank() { return {field_set_id:'', field_set:'', field_id:'', field:'', scene:'', enabled:true}; }
function rowHtml(r, i, empty) {
  const cells = COLS.map(([k, cls]) => `<td><input type="text" class="${cls}" data-k="${k}" data-i="${i}" value="${esc(r[k])}"${k === 'scene' ? ' list="scene-list"' : ''}></td>`).join('');
  return `<tr class="${empty ? 'empty' : ''}${!empty && !r.enabled ? ' dim' : ''}"><td><button class="del" data-del="${i}" title="Remove this row">&#x2715;</button></td>` +
    `<td class="n">${empty ? '' : i + 1}</td><td><input type="checkbox" class="on" data-on="${i}"${r.enabled ? ' checked' : ''}></td>${cells}` +
    `<td><button class="small test" data-test="${i}" title="Switch OBS to this scene now">Test</button></td><td class="chk" data-chk="${i}"></td></tr>`;
}
function renderFields(focus) {
  const rows = S.fields.map((r, i) => rowHtml(r, i, false));
  rows.push(rowHtml(blank(), S.fields.length, true));
  $('fields').tBodies[0].innerHTML = rows.join('');
  document.querySelectorAll('.seg button').forEach(b => b.classList.toggle('on', b.dataset.by === S.match_by));
  showProblems();
  if (focus) { const el = document.querySelector(`#fields input[data-i="${focus.i}"][data-k="${focus.k}"]`); if (el) { el.focus(); const n = el.value.length; el.setSelectionRange(n, n); } }
}
function showProblems() {
  document.querySelectorAll('#fields td.chk').forEach(td => {
    const i = +td.dataset.chk;
    if (i >= S.fields.length) { td.innerHTML = ''; return; }
    const p = problems[i];
    td.innerHTML = !S.fields[i].enabled ? '<span class="gray">Off</span>' : p ? `<span class="bad">${esc(p)}</span>` : '<span class="ok">OK</span>';
  });
}
$('fields').addEventListener('input', e => {
  const el = e.target; if (!el.dataset.k) return;
  const i = +el.dataset.i;
  if (i >= S.fields.length) { S.fields.push(blank()); S.fields[i][el.dataset.k] = el.value; renderFields({i, k: el.dataset.k}); }
  else S.fields[i][el.dataset.k] = el.value;
  scheduleSave();
});
$('fields').addEventListener('click', async e => {
  const t = e.target.closest('button,input[type=checkbox]'); if (!t) return;
  if (t.dataset.del !== undefined) { S.fields.splice(+t.dataset.del, 1); renderFields(); scheduleSave(); }
  else if (t.dataset.on !== undefined) { S.fields[+t.dataset.on].enabled = t.checked; renderFields(); scheduleSave(); }
  else if (t.dataset.test !== undefined) {
    const r = S.fields[+t.dataset.test];
    if (!r.scene) return;
    await api('/api/switch', {scene: r.scene, reason: 'Test ' + (r.field || 'Field ID ' + r.field_id)});
    poll();
  }
});
document.querySelectorAll('.seg button').forEach(b => b.onclick = () => { S.match_by = b.dataset.by; renderFields(); scheduleSave(); });
$('btn-fill').onclick = async () => {
  $('fields-msg').textContent = 'Reading Tournament Manager...';
  const r = await api('/api/tm/fields');
  if (r.error) { $('fields-msg').innerHTML = `<span class="bad">${esc(r.error)}</span>`; return; }
  if (S.fields.length && !confirm(`Replace the ${S.fields.length} row(s) in the table with the ${r.rows.length} field(s) found in Tournament Manager? Scenes already chosen for the same field names are kept.`)) { $('fields-msg').textContent = ''; return; }
  S.fields = r.rows; renderFields(); scheduleSave();
  $('fields-msg').innerHTML = `<span class="ok">Found ${r.rows.length} field(s) in ${r.field_sets.length} field set(s). Now pick a scene for each.</span>`;
};
$('btn-import').onclick = () => $('file').click();
$('file').onchange = async () => {
  const f = $('file').files[0]; if (!f) return;
  const r = await api('/api/csv/parse', {text: await f.text()});
  $('file').value = '';
  if (r.error) { $('fields-msg').innerHTML = `<span class="bad">${esc(r.error)}</span>`; return; }
  if (S.fields.length && !confirm(`Replace the ${S.fields.length} row(s) in the table with the ${r.rows.length} row(s) from ${f.name}?`)) return;
  S.fields = r.rows; renderFields(); scheduleSave();
  $('fields-msg').innerHTML = `<span class="ok">Imported ${r.rows.length} row(s) from ${esc(f.name)}.</span>`;
};
$('btn-export').onclick = async () => {
  const r = await api('/api/csv/export', {rows: S.fields});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([r.text], {type: 'text/csv'})); a.download = 'tm_obs_fields.csv'; a.click();
};

// ---------- 3. audience display modes
function renderModes() {
  const opts = v => {
    const list = [['', "(don't switch)"], [FIELD, "(the field's scene)"]].concat(scenes.map(s => [s, s]));
    if (v && !list.some(o => o[0] === v)) list.push([v, v + ' (not in OBS)']);
    return list.map(([val, label]) => `<option value="${esc(val)}"${val === v ? ' selected' : ''}>${esc(label)}</option>`).join('');
  };
  $('modes').tBodies[0].innerHTML = MODES.map(m => `<tr><td>${esc(m)}</td><td><select data-mode="${esc(m)}" style="min-width:260px">${opts(S.display_modes[m] || '')}</select></td></tr>`).join('');
}
$('modes').addEventListener('change', e => { const m = e.target.dataset.mode; if (m) { S.display_modes[m] = e.target.value; scheduleSave(); } });

// ---------- 4. options
function renderOptions() {
  const w = S.switching;
  $('on-queue').checked = w.on_queue; $('on-start').checked = w.on_start; $('delay').value = w.delay_s;
  $('hold').value = w.hold_s; $('start-on').checked = w.start_enabled; $('poll').value = w.poll_ms;
}
['on-queue','on-start','delay','hold','start-on','poll'].forEach(id => $(id).addEventListener('change', () => {
  const w = S.switching;
  w.on_queue = $('on-queue').checked; w.on_start = $('on-start').checked; w.delay_s = parseFloat($('delay').value) || 0;
  w.hold_s = parseFloat($('hold').value) || 0; w.start_enabled = $('start-on').checked; w.poll_ms = parseInt($('poll').value) || 250;
  scheduleSave();
}));

// ---------- live status
let enabled = false, lastScenes = '', lastLive = '';
function setPower(on) { enabled = on; const b = $('btn-power'); b.className = on ? 'on' : 'off'; b.textContent = on ? 'Switching is ON' : 'Switching is OFF'; }
$('btn-power').onclick = async () => { const r = await api('/api/enable', {enabled: !enabled}); setPower(r.enabled); poll(); };
$('btn-quit').onclick = async () => { if (confirm('Quit TM OBS Switcher? Scene switching stops.')) { await api('/api/quit'); lost(); } };

function renderLive(st) {
  const o = st.obs;
  $('obs-line').innerHTML = o.connected ? `<span class="ok">Connected</span> &middot; ${esc(o.current || '-')}` : `<span class="bad">Not connected</span>`;
  $('obs-sub').textContent = o.connected ? (o.studio ? `Studio Mode on - preview: ${o.preview || '-'}` : 'Program scene shown above') : (o.error || '');
  $('tm-line').innerHTML = st.tm_error ? `<span class="bad">${esc(st.tm_error)}</span>` : `<span class="ok">Reading ${st.field_sets.length} field set(s)</span>`;
  $('pending').textContent = st.pending ? `Next: '${st.pending.scene}' in ${st.pending.in.toFixed(1)}s (${st.pending.reason})` : '';
  const html = st.field_sets.map(f => {
    const fieldTxt = f.field ? `${esc(f.field)} <span class="gray">(${f.field_id})</span>` : '<span class="gray">none selected</span>';
    const choosing = f.choosing ? ' <span class="pill warn" title="The Field list is open on this computer; waiting for a choice">choosing...</span>' : '';
    const scene = f.scene ? esc(f.scene) : (f.field ? '<span class="warn">no scene set</span>' : '');
    const running = f.running ? ' <span class="pill ok">running</span>' : '';
    return `<tr class="${f.running ? 'live-active' : ''}${f.watched ? '' : ' dim'}"><td><input type="checkbox" data-watch="${esc(f.name)}"${f.watched ? ' checked' : ''}></td>` +
      `<td>${f.field_set_id}</td><td>${esc(f.name)}${f.visible ? ' <span class="pill">window open</span>' : ''}${f.copies > 1 ? ` <span class="gray" title="Open in ${f.copies} TM programs on this computer; following the copy that changed most recently">(${f.copies} copies)</span>` : ''}</td><td>${esc(f.match) || '<span class="gray">-</span>'}</td>` +
      `<td>${fieldTxt}${choosing}</td><td>${esc(f.timer)}${running}</td><td>${esc(f.display_mode || '')}</td><td>${scene}</td>` +
      `<td>${f.scene ? `<button class="small" data-go="${esc(f.scene)}" data-why="${esc(f.name)}">Switch now</button>` : ''}</td></tr>`;
  }).join('') || '<tr><td colspan="9" class="gray">No field sets yet.</td></tr>';
  if (html !== lastLive) { lastLive = html; $('live').tBodies[0].innerHTML = html; }   // only redraw on change, so clicks aren't lost
}
$('live').addEventListener('click', async e => {
  const t = e.target;
  if (t.dataset.go) { await api('/api/switch', {scene: t.dataset.go, reason: 'Manual: ' + t.dataset.why}); poll(); }
  if (t.dataset.watch !== undefined) {
    const all = [...document.querySelectorAll('#live input[data-watch]')];
    const on = all.filter(c => c.checked).map(c => c.dataset.watch);
    S.watch_field_sets = on.length === all.length ? [] : on;
    scheduleSave(); poll();
  }
});

function addLog(entries) {
  const box = $('log'), stick = box.scrollTop + box.clientHeight >= box.scrollHeight - 5;
  for (const e of entries) {
    const d = document.createElement('div'); d.className = e.kind;
    d.innerHTML = `<span class="t">${esc(e.t)}</span>${esc(e.text)}`; box.appendChild(d); lastLog = e.id;
  }
  while (box.children.length > 300) box.removeChild(box.firstChild);
  if (stick) box.scrollTop = box.scrollHeight;
}

async function poll() {
  const st = await api('/api/state', {since: lastLog});
  if (st.error) return;
  setPower(st.enabled); renderLive(st); addLog(st.log);
  problems = st.problems; showProblems();
  const sc = st.obs.connected ? st.obs.scenes : [];
  const key = JSON.stringify(sc);
  if (key !== lastScenes) {
    lastScenes = key; scenes = sc;
    $('scene-list').innerHTML = scenes.map(s => `<option value="${esc(s)}">`).join('');
    renderModes();
  }
}

(async function init() {
  const r = await api('/api/settings');
  if (r.error) return;
  S = r.settings; MODES = r.display_modes; FIELD = r.field_scene; $('path').textContent = r.path;
  renderObs(); renderFields(); renderModes(); renderOptions();
  const sid = Math.random().toString(36).slice(2);
  const es = new EventSource('/api/events?sid=' + sid);
  es.onerror = () => { if (es.readyState === 2) lost(); };
  poll(); setInterval(() => { if (alive) poll(); }, 500);
})();
</script>
</body>
</html>
"""
