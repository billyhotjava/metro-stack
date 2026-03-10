const APP_BASE = detectAppBase();
const API_BASE = `${APP_BASE}/api`;

const api = {
  health: () => fetchJson(`${API_BASE}/health`),
  benchmark: () => fetchJson(`${API_BASE}/benchmark`),
  stages: () => fetchJson(`${API_BASE}/stages`),
  dependencies: () => fetchJson(`${API_BASE}/pipeline/dependencies`),
  modelVersions: () => fetchJson(`${API_BASE}/models/versions`),
  alertsTrend: () => fetchJson(`${API_BASE}/alerts/trend`),
  tasks: () => fetchJson(`${API_BASE}/tasks`),
  taskEvidence: (taskId) => fetchJson(`${API_BASE}/tasks/${encodeURIComponent(taskId)}/evidence`),
  runs: () => fetchJson(`${API_BASE}/runs?limit=50`),
  startRun: (taskId, dryRun = false) =>
    fetchJson(`${API_BASE}/tasks/${encodeURIComponent(taskId)}/runs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ args: [], env: {}, dry_run: dryRun }),
    }),
  startStageRun: (stage, dryRun = false) =>
    fetchJson(`${API_BASE}/stages/${encodeURIComponent(stage)}/runs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ args: [], env: {}, dry_run: dryRun }),
    }),
  cancelRun: (runId) =>
    fetchJson(`${API_BASE}/runs/${encodeURIComponent(runId)}/cancel`, {
      method: 'POST',
    }),
  runLog: (runId) => fetchJson(`${API_BASE}/runs/${encodeURIComponent(runId)}/log?lines=160`),
  runArtifacts: (runId) => fetchJson(`${API_BASE}/runs/${encodeURIComponent(runId)}/artifacts?limit=120`),
};

function detectAppBase() {
  const path = window.location.pathname || '';
  if (path === '/mlops' || path.startsWith('/mlops/')) {
    return '/mlops';
  }
  return '';
}

async function fetchJson(url, init) {
  const res = await fetch(url, init);
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${txt}`);
  }
  return res.json();
}

function byId(id) {
  return document.getElementById(id);
}

function setMono(id, value) {
  byId(id).textContent = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
}

function statusClass(status) {
  return `status-${String(status || '').toLowerCase()}`;
}

function stageTaskStatusText(stats = {}) {
  return [
    `ok:${stats.succeeded || 0}`,
    `fail:${stats.failed || 0}`,
    `run:${stats.running || 0}`,
    `queue:${stats.queued || 0}`,
    `empty:${stats.empty || 0}`,
  ].join(' | ');
}

function stageRunStatusText(stats = {}) {
  return [
    `total:${stats.total || 0}`,
    `ok:${stats.succeeded || 0}`,
    `fail:${stats.failed || 0}`,
    `run:${stats.running || 0}`,
    `queue:${stats.queued || 0}`,
  ].join(' | ');
}

function withBusyButton(button, fn) {
  return async () => {
    button.disabled = true;
    try {
      await fn();
    } finally {
      button.disabled = false;
    }
  };
}

async function refreshHealth() {
  try {
    const data = await api.health();
    setMono('health', data);
  } catch (err) {
    setMono('health', String(err));
  }
}

async function refreshBenchmark() {
  try {
    const data = await api.benchmark();
    setMono('benchmark', data);
  } catch (err) {
    setMono('benchmark', String(err));
  }
}

async function refreshDependencies() {
  try {
    const graph = await api.dependencies();
    const nextByFrom = new Map();
    for (const edge of graph.edges || []) {
      const arr = nextByFrom.get(edge.from) || [];
      arr.push(edge.to);
      nextByFrom.set(edge.from, arr);
    }
    const lines = [];
    for (const node of graph.nodes || []) {
      const next = nextByFrom.get(node.id) || [];
      lines.push(`${node.id} [${node.stage}] -> ${next.length ? next.join(', ') : '(end)'}`);
    }
    setMono('dependencies', lines.join('\n'));
  } catch (err) {
    setMono('dependencies', String(err));
  }
}

async function refreshModels() {
  try {
    const payload = await api.modelVersions();
    setMono('models', payload);
  } catch (err) {
    setMono('models', String(err));
  }
}

async function refreshAlertsTrend() {
  try {
    const payload = await api.alertsTrend();
    setMono('alertsTrend', payload);
  } catch (err) {
    setMono('alertsTrend', String(err));
  }
}

async function refreshStages() {
  const tbody = byId('stagesTable').querySelector('tbody');
  tbody.innerHTML = '';
  try {
    const payload = await api.stages();
    for (const stage of payload.stages || []) {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${stage.stage}</td>
        <td>${stage.task_count}</td>
        <td>${stageTaskStatusText(stage.latest_task_status)}</td>
        <td>${stageRunStatusText(stage.run_history_status)}</td>
        <td>
          <button data-stage-run="${stage.stage}">执行阶段</button>
          <button class="secondary" data-stage-dry="${stage.stage}">DryRun</button>
        </td>
      `;

      const runBtn = tr.querySelector('button[data-stage-run]');
      const dryBtn = tr.querySelector('button[data-stage-dry]');

      runBtn.addEventListener(
        'click',
        withBusyButton(runBtn, async () => {
          const run = await api.startStageRun(stage.stage, false);
          setMono('runLog', `[stage-started] ${run.run_id} (${stage.stage})`);
          await refreshRuns();
        }),
      );

      dryBtn.addEventListener(
        'click',
        withBusyButton(dryBtn, async () => {
          const run = await api.startStageRun(stage.stage, true);
          setMono('runLog', `[stage-dry-run] ${run.run_id} (${stage.stage})`);
          await refreshRuns();
        }),
      );

      tbody.appendChild(tr);
    }
  } catch (err) {
    setMono('runLog', String(err));
  }
}

async function refreshTasks() {
  const tbody = byId('tasksTable').querySelector('tbody');
  tbody.innerHTML = '';
  try {
    const tasks = await api.tasks();
    for (const task of tasks) {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${task.task_id}</td>
        <td>${task.stage}</td>
        <td>${task.name}</td>
        <td class="${statusClass(task.latest_status)}">${task.latest_status || '-'}</td>
        <td>
          <button data-task-run="${task.task_id}">执行</button>
          <button class="secondary" data-task-dry="${task.task_id}">DryRun</button>
          <button class="secondary" data-task-evidence="${task.task_id}">证据</button>
        </td>
      `;

      const runBtn = tr.querySelector('button[data-task-run]');
      const dryBtn = tr.querySelector('button[data-task-dry]');
      const evidenceBtn = tr.querySelector('button[data-task-evidence]');

      runBtn.addEventListener(
        'click',
        withBusyButton(runBtn, async () => {
          const run = await api.startRun(task.task_id, false);
          setMono('runLog', `[started] run_id=${run.run_id} task=${task.task_id}`);
          await refreshRuns();
        }),
      );

      dryBtn.addEventListener(
        'click',
        withBusyButton(dryBtn, async () => {
          const run = await api.startRun(task.task_id, true);
          setMono('runLog', `[dry-run] run_id=${run.run_id} task=${task.task_id}`);
          await refreshRuns();
        }),
      );

      evidenceBtn.addEventListener(
        'click',
        withBusyButton(evidenceBtn, async () => {
          const evidence = await api.taskEvidence(task.task_id);
          setMono('evidence', evidence);
        }),
      );

      tbody.appendChild(tr);
    }
  } catch (err) {
    setMono('runLog', String(err));
  }
}

async function refreshRuns() {
  const tbody = byId('runsTable').querySelector('tbody');
  tbody.innerHTML = '';
  try {
    const runs = await api.runs();
    for (const run of runs) {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${run.run_id}</td>
        <td>${run.task_id}</td>
        <td class="${statusClass(run.status)}">${run.status}</td>
        <td>${run.created_at || '-'}</td>
        <td>
          <button class="secondary" data-log="${run.run_id}">日志</button>
          <button class="secondary" data-artifacts="${run.run_id}">产物</button>
          <button class="secondary" data-cancel="${run.run_id}">取消</button>
        </td>
      `;
      tr.querySelector('button[data-log]').addEventListener('click', async () => {
        try {
          const log = await api.runLog(run.run_id);
          setMono('runLog', log.lines.join('\n'));
        } catch (err) {
          setMono('runLog', String(err));
        }
      });

      tr.querySelector('button[data-artifacts]').addEventListener('click', async () => {
        try {
          const payload = await api.runArtifacts(run.run_id);
          setMono('artifacts', payload);
        } catch (err) {
          setMono('artifacts', String(err));
        }
      });

      tr.querySelector('button[data-cancel]').addEventListener(
        'click',
        withBusyButton(tr.querySelector('button[data-cancel]'), async () => {
          try {
            const payload = await api.cancelRun(run.run_id);
            setMono('runLog', payload);
            await refreshRuns();
          } catch (err) {
            setMono('runLog', String(err));
          }
        }),
      );
      tbody.appendChild(tr);
    }
  } catch (err) {
    setMono('runLog', String(err));
  }
}

byId('refreshTasks').addEventListener('click', refreshTasks);
byId('refreshRuns').addEventListener('click', refreshRuns);
byId('refreshStages').addEventListener('click', refreshStages);

Promise.resolve()
  .then(refreshHealth)
  .then(refreshBenchmark)
  .then(refreshDependencies)
  .then(refreshModels)
  .then(refreshAlertsTrend)
  .then(refreshStages)
  .then(refreshTasks)
  .then(refreshRuns);

setInterval(() => {
  refreshBenchmark();
  refreshDependencies();
  refreshModels();
  refreshAlertsTrend();
  refreshStages();
  refreshRuns();
}, 30000);
