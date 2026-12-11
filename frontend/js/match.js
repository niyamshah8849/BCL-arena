let currentMatchId = null;
let ws = null;

function getMatchId() {
  const id = new URLSearchParams(location.search).get('id');
  return id ? parseInt(id, 10) : null;
}

function ballChipClass(val) {
  if (val === 'W') return 'w';
  if (val === '4') return 'b4';
  if (val === '6') return 'b6';
  return '';
}

function inningsCard(inn, isCurrent) {
  const batRows = inn.batting.length ? inn.batting.map(b => `
    <tr>
      <td>
        <div class="fw-semibold">${escapeHtml(b.player_name)}</div>
        <div class="small text-muted">${b.is_out ? escapeHtml(b.dismissal_text || 'out') : 'not out'}</div>
      </td>
      <td class="num fw-semibold">${b.runs}</td>
      <td class="num">${b.balls}</td>
      <td class="num">${b.fours}</td>
      <td class="num">${b.sixes}</td>
      <td class="num">${b.strike_rate.toFixed(1)}</td>
    </tr>`).join('') : `<tr><td colspan="6" class="text-muted">No batting data yet.</td></tr>`;

  const bowlRows = inn.bowling.length ? inn.bowling.map(b => `
    <tr>
      <td class="fw-semibold">${escapeHtml(b.player_name)}</td>
      <td class="num">${escapeHtml(b.overs)}</td>
      <td class="num">${b.runs_conceded}</td>
      <td class="num fw-semibold">${b.wickets}</td>
      <td class="num">${b.economy.toFixed(2)}</td>
    </tr>`).join('') : `<tr><td colspan="5" class="text-muted">No bowling data yet.</td></tr>`;

  return `
  <div class="panel mb-4">
    <div class="panel-header">
      <div>
        <div class="section-title fs-5">${escapeHtml(inn.batting_team_name)} <span class="text-muted fw-semibold">vs ${escapeHtml(inn.bowling_team_name)}</span></div>
        <div class="section-sub">${inn.is_super_over ? `Super Over ${inn.super_over_round || ''}` : `Innings ${inn.innings_no}`}${isCurrent ? ' • Current' : ''}</div>
      </div>
      <div class="text-end">
        <div class="live-score-big" style="font-size:2rem;">${inn.runs}/${inn.wickets}</div>
        <div class="small-muted">Overs ${escapeHtml(inn.overs)}${inn.target ? ` • Target ${inn.target}` : ''}</div>
      </div>
    </div>
    <div class="panel-body">
      <div class="row g-4">
        <div class="col-lg-7">
          <h3 class="h6 fw-bold mb-2">Batting</h3>
          <div class="table-responsive">
            <table class="table table-bcl align-middle mb-0">
              <thead><tr><th>Batter</th><th class="num">R</th><th class="num">B</th><th class="num">4s</th><th class="num">6s</th><th class="num">SR</th></tr></thead>
              <tbody>${batRows}</tbody>
            </table>
          </div>
        </div>
        <div class="col-lg-5">
          <h3 class="h6 fw-bold mb-2">Bowling</h3>
          <div class="table-responsive">
            <table class="table table-bcl align-middle mb-0">
              <thead><tr><th>Bowler</th><th class="num">O</th><th class="num">R</th><th class="num">W</th><th class="num">ECO</th></tr></thead>
              <tbody>${bowlRows}</tbody>
            </table>
          </div>
          <div class="mt-3 small-muted">
            Extras: <strong>${inn.extras_total}</strong> (wd ${inn.extras_wides}, nb ${inn.extras_noballs}, b ${inn.extras_byes}, lb ${inn.extras_legbyes})
          </div>
        </div>
      </div>
    </div>
  </div>`;
}

function renderMatch(data) {
  const m = data.match;
  const currentInn = data.innings.find(i => i.innings_no === m.current_innings_no) || data.innings[data.innings.length - 1];
  const scoreLine = currentInn ? `${currentInn.runs}/${currentInn.wickets}` : 'Yet to begin';
  const overLine = currentInn ? `Overs ${currentInn.overs} / ${m.overs_limit}` : `${m.overs_limit} overs match`;
  const recent = (data.recent_balls || []).map(b => `<span class="ball-chip ${ballChipClass(b)}">${escapeHtml(b)}</span>`).join('');

  qs('#matchRoot').innerHTML = `
    <div class="panel mb-4">
      <div class="panel-body p-4">
        <div class="d-flex justify-content-between align-items-start gap-3 flex-wrap mb-3">
          <div>
            <div class="small-muted mb-1">${escapeHtml(m.venue || 'Venue TBD')} ${m.start_time ? '• ' + escapeHtml(fmtDateTime(m.start_time)) : ''}</div>
            <h1 class="h3 fw-bold mb-1 d-flex align-items-center gap-2" style="color:var(--bcl-navy);">${teamBadge(m.team_a.name, m.team_a.short_name, m.team_a.logo_url)} ${escapeHtml(m.team_a.name)} <span class="text-muted fw-semibold">vs</span> ${teamBadge(m.team_b.name, m.team_b.short_name, m.team_b.logo_url)} ${escapeHtml(m.team_b.name)}</h1>
            <div class="text-muted">${m.tournament_id ? 'Tournament match' : 'Match'} • ${m.overs_limit} overs</div>
          </div>
          <div class="text-end">
            ${statusBadge(m.status)}
            <div class="small-muted mt-2" id="liveHint">${m.status === 'live' ? 'Live updates connected' : ''}</div>
          </div>
        </div>

        <div class="row g-4 align-items-end">
          <div class="col-md-5">
            <div class="small-muted text-uppercase fw-bold">Score</div>
            <div class="live-score-big">${escapeHtml(scoreLine)}</div>
            ${data.active_over_rule?.provisional ? `<div class="alert alert-warning py-2 mt-2">${escapeHtml(data.active_over_rule.mode)} · Result pending · Actual over runs: ${Number(data.active_over_rule.actual_runs||0)}${data.active_over_rule.target_runs ? ` / target ${Number(data.active_over_rule.target_runs)}` : ""}</div>` : ""}
            <div class="live-score-sub">${escapeHtml(overLine)}</div>
            ${m.result_text ? `<div class="mt-3 fw-semibold" style="color:var(--bcl-green);">${escapeHtml(m.result_text)}</div>` : ''}
          </div>
          <div class="col-md-7">
            <div class="row g-3">
              <div class="col-4">
                <div class="metric">
                  <div class="metric-label">CRR</div>
                  <div class="metric-value">${data.current_run_rate != null ? data.current_run_rate.toFixed(2) : '—'}</div>
                </div>
              </div>
              <div class="col-4">
                <div class="metric">
                  <div class="metric-label">Target</div>
                  <div class="metric-value">${data.target != null ? data.target : '—'}</div>
                </div>
              </div>
              <div class="col-4">
                <div class="metric">
                  <div class="metric-label">RRR</div>
                  <div class="metric-value green">${data.required_run_rate != null ? data.required_run_rate.toFixed(2) : '—'}</div>
                </div>
              </div>
            </div>
            <div>
              <div class="metric-label mb-2">Recent balls</div>
              <div class="d-flex flex-wrap gap-2">${recent || '<span class="small-muted">No balls yet.</span>'}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    ${data.innings.length ? data.innings.map(inn => inningsCard(inn, inn.innings_no === m.current_innings_no)).join('') : `<div class="panel p-4 text-muted">Match has not started yet. Scorecard will appear once scoring begins.</div>`}
  `;
}

async function loadMatch() {
  currentMatchId = getMatchId();
  if (!currentMatchId) {
    qs('#matchRoot').innerHTML = '<div class="panel p-4 text-danger">Missing match id.</div>';
    return;
  }
  try {
    const data = await apiFetch(`/api/public/matches/${currentMatchId}`);
    renderMatch(data);
    connectWs();
  } catch (err) {
    qs('#matchRoot').innerHTML = `<div class="panel p-4 text-danger">Could not load match: ${escapeHtml(err.message)}</div>`;
  }
}

let pollTimer = null;

function startPollingFallback() {
  if (pollTimer) return;
  pollTimer = setInterval(async () => {
    if (!currentMatchId) return;
    // If websocket is healthy, skip polling to avoid duplicate work.
    if (ws && ws.readyState === 1) return;
    try {
      const data = await apiFetch(`/api/public/matches/${currentMatchId}`);
      renderMatch(data);
      const hint = qs('#liveHint');
      if (hint && (!ws || ws.readyState !== 1)) hint.textContent = 'Live updates (auto-refresh)';
    } catch (_) {}
  }, 5000);
}

function connectWs() {
  if (!currentMatchId) return;
  startPollingFallback();
  if (ws) { try { ws.close(); } catch (_) {} }
  const apiBase = (window.BCL_CONFIG && window.BCL_CONFIG.API_BASE ? window.BCL_CONFIG.API_BASE.replace(/\/$/, '') : '');
  const wsBase = apiBase
    ? apiBase.replace(/^http/i, 'ws')
    : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}`;
  try {
    ws = new WebSocket(`${wsBase}/api/public/ws/matches/${currentMatchId}`);
  } catch (_) {
    ws = null;
    const hint = qs('#liveHint');
    if (hint) hint.textContent = 'Live updates (auto-refresh)';
    return;
  }
  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.type === 'match_update') {
        renderMatch(msg.data);
        const hint = qs('#liveHint');
        if (hint) hint.textContent = 'Live updates connected';
      }
    } catch (_) {}
  };
  ws.onclose = () => {
    ws = null;
    const hint = qs('#liveHint');
    if (hint) hint.textContent = 'Live updates reconnecting... (auto-refresh active)';
    setTimeout(() => { if (currentMatchId) connectWs(); }, 3000);
  };
}

document.addEventListener('DOMContentLoaded', loadMatch);
