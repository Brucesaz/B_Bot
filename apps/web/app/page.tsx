'use client'
import { useEffect, useRef, useState } from 'react'

type EventMsg = { type: string; id?: string; step?: number; msg?: string; instruction?: string }

export default function Console() {
  const [instruction, setInstruction] = useState('Create a README and open a PR')
  const [events, setEvents] = useState<EventMsg[]>([])
  const [testsOk, setTestsOk] = useState<boolean | null>(null)
  const [jobsFilterKind, setJobsFilterKind] = useState<string>('')
  const [jobsFilterStatus, setJobsFilterStatus] = useState<string>('All')

  useEffect(() => {
    const ws = new WebSocket('ws://localhost:3112/ws/events')
    ws.onmessage = (e) => setEvents((prev) => [...prev, JSON.parse(e.data)])
    return () => ws.close()
  }, [])

  async function submit() {
    await fetch('http://localhost:3112/api/tasks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ instruction })
    })
  }

  return (
    <main>
      <h1 style={{ fontSize: 24, fontWeight: 600 }}>Dev Bridge — Console</h1>
      <DeployPanel />
      <GitHubPanel testsOk={!!testsOk} />
      <div style={{ display: 'grid', gap: 8, marginTop: 12, maxWidth: 720 }}>
        <textarea
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
          rows={4}
          style={{ width: '100%', padding: 8 }}
        />
        <button onClick={submit} style={{ padding: '8px 12px' }}>Run</button>
      </div>
      <h2 style={{ marginTop: 24 }}>Cursor Controls</h2>
      <CursorControls />
      <h2 style={{ marginTop: 24 }}>Patch Proposer</h2>
      <PatchProposer />
      <h2 style={{ marginTop: 24 }}>Test Runner</h2>
      <TestRunner onResult={(ok)=>setTestsOk(ok)} />
      <h2 style={{ marginTop: 24 }}>One-click PR</h2>
      <OneClickPR testsOk={!!testsOk} />
      <h2 style={{ marginTop: 24 }}>Scheduler</h2>
      <SchedulerPanel />
      <h2 style={{ marginTop: 24 }}>Logs</h2>
      <LogsPanel kind={jobsFilterKind} status={jobsFilterStatus} />
      <h2 style={{ marginTop: 24 }}>Events</h2>
      <ul style={{ paddingLeft: 16 }}>
        {events.map((ev, i) => (
          <li key={i}>
            <code>{JSON.stringify(ev)}</code>
          </li>
        ))}
      </ul>
    </main>
  )
}


function CursorControls() {
  const [path, setPath] = useState('')
  const [repoRoot, setRepoRoot] = useState('')
  const [patch, setPatch] = useState('')
  const [result, setResult] = useState<any>(null)

  async function openInCursor() {
    const res = await fetch('http://localhost:3112/api/cursor/open?path=' + encodeURIComponent(path), { method: 'POST' })
    setResult(await res.json())
  }

  async function applyPatch() {
    const res = await fetch('http://localhost:3112/api/cursor/apply_patch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot, patch })
    })
    setResult(await res.json())
  }

  const demo = [
    'diff --git a/README.md b/README.md',
    'index e69de29..b6fc4c6 100644',
    '--- a/README.md',
    '+++ b/README.md',
    '@@ -0,0 +1,5 @@',
    '+# B_Bot',
    '+',
    '+Dev Bridge managed by GPT-5 + Cursor.',
    '+',
    '+This README was created via unified diff apply.',
    ''
  ].join('\n')

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <div style={{ display: 'grid', gap: 4 }}>
        <label>Open path in Cursor</label>
        <input value={path} onChange={(e)=>setPath(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8 }} />
        <button onClick={openInCursor} style={{ padding: '8px 12px', width: 160 }}>Open in Cursor</button>
      </div>
      <div style={{ display: 'grid', gap: 4, marginTop: 12 }}>
        <label>Apply unified diff to repo</label>
        <input value={repoRoot} onChange={(e)=>setRepoRoot(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8 }} />
        <textarea value={patch} onChange={(e)=>setPatch(e.target.value)} placeholder="Paste unified diff (git diff -u)" rows={6} style={{ padding: 8 }} />
        <div style={{ display: 'flex', gap: 8 }}>
          <button onClick={()=>setPatch(demo)} style={{ padding: '8px 12px' }}>Load demo patch</button>
          <button onClick={applyPatch} style={{ padding: '8px 12px' }}>Apply patch</button>
        </div>
      </div>
      {result && (
        <pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(result, null, 2)}</pre>
      )}
    </div>
  )
}

function OneClickPR({ testsOk }: { testsOk: boolean }) {
  const [repoRoot, setRepoRoot] = useState('~/code/B_Bot')
  const [branch, setBranch] = useState('feat/one-click')
  const [instruction, setInstruction] = useState('Small README improvement')
  const [diff, setDiff] = useState('')
  const [out, setOut] = useState<any>(null)
  const [running, setRunning] = useState(false)
  const [showPreview, setShowPreview] = useState(false)
  const [detected, setDetected] = useState<{pytest:boolean;jest:boolean;xcodebuild:boolean}|null>(null)

  useEffect(() => {
    (async () => {
      try {
        const res = await fetch('http://localhost:3112/api/tests/detect', {
          method: 'POST', headers: {'Content-Type':'application/json'},
          body: JSON.stringify({ repo_root: repoRoot })
        })
        const json = await res.json()
        setDetected(json)
      } catch {}
    })()
  }, [])

  async function openDraft() {
    setRunning(true)
    setOut(null)
    try {
      const res = await fetch('http://localhost:3112/api/pr/one_click', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repo_root: repoRoot, branch, instruction, diff: diff || undefined })
      })
      const json = await res.json()
      setOut(json)
    } catch (e: any) {
      setOut({ ok: false, error: String(e) })
    } finally {
      setRunning(false)
    }
  }

  const demo = [
    'diff --git a/README.md b/README.md',
    'index e69de29..0000000 100644',
    '--- a/README.md',
    '+++ b/README.md',
    '@@ -0,0 +1,2 @@',
    '+# B_Bot',
    '+One-click PR demo.',
    ''
  ].join('\n')

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <input value={repoRoot} onChange={e=>setRepoRoot(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8 }} />
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <input value={branch} onChange={e=>setBranch(e.target.value)} placeholder="branch" style={{ padding: 8, flex: 1, minWidth: 200 }} />
        <input value={instruction} onChange={e=>setInstruction(e.target.value)} placeholder="instruction (optional if diff provided)" style={{ padding: 8, flex: 2, minWidth: 260 }} />
      </div>
      <textarea value={diff} onChange={e=>setDiff(e.target.value)} rows={6} placeholder="Optional unified diff (git apply). Leave empty to auto-generate."
        style={{ padding: 8, fontFamily: 'ui-monospace' }} />
      <div style={{ display: 'flex', gap: 8 }}>
        <button onClick={()=>setDiff(demo)} style={{ padding: '8px 12px' }}>Load demo diff</button>
        <button onClick={()=>setShowPreview(true)} disabled={!diff} style={{ padding: '8px 12px' }}>Preview diff</button>
        <button onClick={()=>setDiff('')} style={{ padding: '8px 12px' }}>Discard</button>
        <button onClick={openDraft} disabled={!testsOk || running} style={{ padding: '8px 12px' }}>
          {running ? 'Opening…' : 'Open Draft PR'}
        </button>
        <RevertBranch repoRoot={repoRoot} branch={branch} />
        <span style={{ fontSize: 12, color: '#666', alignSelf: 'center' }}>
          {testsOk ? 'Tests passed — PR enabled' : 'Run tests and pass to enable PR'}
        </span>
      </div>
      {out && (
        <pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(out, null, 2)}</pre>
      )}
      {showPreview && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.4)' }} onClick={()=>setShowPreview(false)}>
          <div style={{ background: '#fff', padding: 16, borderRadius: 8, maxWidth: 800, margin: '10vh auto', boxShadow: '0 10px 30px rgba(0,0,0,0.2)' }} onClick={e=>e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>Diff preview</h3>
            <pre style={{ background: '#f6f6f6', padding: 12, maxHeight: '60vh', overflow: 'auto', whiteSpace: 'pre-wrap', fontFamily: 'ui-monospace' }}>{diff}</pre>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button onClick={()=>{ navigator.clipboard.writeText(diff) }} style={{ padding: '8px 12px', marginRight: 'auto' }}>Copy</button>
              <button onClick={()=>setShowPreview(false)} style={{ padding: '8px 12px' }}>Close</button>
              <button onClick={openDraft} disabled={!testsOk || running} style={{ padding: '8px 12px' }}>{running ? 'Opening…' : 'Apply & Open Draft PR'}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function RevertBranch({ repoRoot, branch }: { repoRoot: string, branch: string }) {
  const [res, setRes] = useState<any>(null)
  const [busy, setBusy] = useState(false)

  async function revert() {
    setBusy(true)
    setRes(null)
    try {
      const r = await fetch('http://localhost:3112/api/git/revert_branch', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({ repo_root: repoRoot, branch })
      })
      const j = await r.json()
      setRes(j)
      alert(j.ok ? 'Branch reverted' : 'Revert failed')
    } catch (e: any) {
      setRes({ ok: false, error: String(e) })
      alert('Revert error: ' + String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <button onClick={revert} disabled={busy} style={{ padding: '8px 12px' }}>Revert branch</button>
  )
}

function LogsPanel({ kind, status }: { kind: string, status: string }) {
  const [jobs, setJobs] = useState<any[]>([])
  const [selectedJob, setSelectedJob] = useState<any | null>(null)
  const [selectedRun, setSelectedRun] = useState<any | null>(null)
  const [events, setEvents] = useState<any[]>([])

  async function loadJobs() {
    const qs = new URLSearchParams()
    if (kind) qs.set('kind', kind)
    qs.set('limit', '50')
    const res = await fetch('http://localhost:3112/api/jobs?' + qs.toString())
    const j = await res.json()
    setJobs(Array.isArray(j) ? j : [])
  }

  useEffect(() => {
    loadJobs()
    const id = setInterval(loadJobs, 4000)
    return () => clearInterval(id)
  }, [kind])

  useEffect(() => {
    if (!selectedRun) return
    let alive = true
    async function tick() {
      try {
        const res = await fetch(`http://localhost:3112/api/runs/${selectedRun.id}/tail?limit=200`)
        const j = await res.json()
        if (alive) setEvents(j)
      } catch {}
    }
    tick()
    const id = setInterval(tick, 2000)
    return () => { alive = false; clearInterval(id) }
  }, [selectedRun?.id])

  const filteredJobs = jobs.filter(j => status === 'All' || (status.toLowerCase() === j.status))

  function copyTail() {
    const text = events.slice().reverse().map((e: any) => `[${e.ts}] ${e.level} ${e.message}`).join('\n')
    navigator.clipboard.writeText(text)
  }

  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <label>Kind</label>
        <input value={kind} onChange={e=>{/* controlled at parent if needed */}} placeholder="" style={{ padding: 6 }} readOnly />
        <label>Status</label>
        <select value={status} onChange={e=>{/* controlled at parent if needed */}} style={{ padding: 6 }} readOnly>
          <option>All</option>
          <option>pending</option>
          <option>running</option>
          <option>succeeded</option>
          <option>failed</option>
        </select>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
        <div>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>ID</th>
                <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Kind</th>
                <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Status</th>
                <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Updated</th>
              </tr>
            </thead>
            <tbody>
              {filteredJobs.map((j:any)=> (
                <tr key={j.id} style={{ cursor: 'pointer' }} onClick={async ()=>{
                  const r = await fetch(`http://localhost:3112/api/jobs/${j.id}`)
                  const jd = await r.json()
                  setSelectedJob(jd)
                  setSelectedRun(jd.runs[0] || null)
                }}>
                  <td>#{j.id}</td>
                  <td>{j.kind}</td>
                  <td>{j.status}</td>
                  <td>{j.updated_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div>
          {selectedJob && (
            <div style={{ display: 'grid', gap: 8 }}>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {selectedJob.runs.map((r:any)=> (
                  <button key={r.id} onClick={()=>setSelectedRun(r)} style={{ padding: '6px 10px' }}>Run #{r.id}</button>
                ))}
              </div>
              {selectedRun && (
                <div style={{ display: 'grid', gap: 6 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <h3 style={{ margin: 0 }}>Run #{selectedRun.id} — {selectedRun.status}</h3>
                    <button onClick={copyTail} style={{ padding: '6px 10px' }}>Copy last 200</button>
                  </div>
                  <pre style={{ background: '#f6f6f6', padding: 8, maxHeight: 280, overflow: 'auto', whiteSpace: 'pre-wrap' }}>
                    {events.slice().reverse().map((e:any, i:number)=>`[${e.ts}] ${e.level} ${e.message}`).join('\n')}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function SchedulerPanel() {
  const [name, setName] = useState('Smoke 1m')
  const [kind, setKind] = useState('smoke')
  const [payload, setPayload] = useState('{"note":"hello"}')
  const [rule, setRule] = useState('every@1min')
  const [schedules, setSchedules] = useState<any[]>([])

  async function create() {
    let payloadJson: any = {}
    try { payloadJson = JSON.parse(payload) } catch { alert('Invalid JSON payload'); return }
    const r = await fetch('http://localhost:3112/api/schedule', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ name, kind, payload: payloadJson, rule })
    })
    const j = await r.json()
    alert('Created: ' + (j.schedule_id || 'error'))
    load()
  }

  async function load() {
    const r = await fetch('http://localhost:3112/api/schedule')
    const j = await r.json()
    setSchedules(Array.isArray(j) ? j : [])
  }

  async function toggle(id: string, enabled: boolean) {
    await fetch(`http://localhost:3112/api/schedule/${id}/enable`, {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ enabled })
    })
    load()
  }

  useEffect(() => { load() }, [])

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <div style={{ display: 'grid', gap: 6 }}>
        <input value={name} onChange={e=>setName(e.target.value)} placeholder="name" style={{ padding: 8 }} />
        <input value={kind} onChange={e=>setKind(e.target.value)} placeholder="kind" style={{ padding: 8 }} />
        <textarea value={payload} onChange={e=>setPayload(e.target.value)} placeholder="payload JSON" rows={4} style={{ padding: 8, fontFamily: 'ui-monospace' }} />
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <select value={rule} onChange={e=>setRule(e.target.value)} style={{ padding: 8 }}>
            <option value="every@1min">every@1min</option>
            <option value="daily@09:00">daily@09:00</option>
            <option value="weekly@Mon@09:00">weekly@Mon@09:00</option>
          </select>
          <input value={rule} onChange={e=>setRule(e.target.value)} style={{ padding: 8, flex: 1 }} />
        </div>
        <button onClick={create} style={{ padding: '8px 12px', width: 160 }}>Create schedule</button>
      </div>
      <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 8 }}>
        <thead>
          <tr>
            <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Name</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Kind</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Rule</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Enabled</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Next</th>
            <th style={{ textAlign: 'left', borderBottom: '1px solid #ddd' }}>Last</th>
          </tr>
        </thead>
        <tbody>
          {schedules.map((s:any)=> (
            <tr key={s.id}>
              <td>{s.name}</td>
              <td>{s.kind}</td>
              <td>{s.rule}</td>
              <td>
                <input type="checkbox" checked={!!s.enabled} onChange={e=>toggle(s.id, e.target.checked)} />
              </td>
              <td>{s.next_run_at || '-'}</td>
              <td>{s.last_run_at || '-'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}


function PatchProposer() {
  const [repoRoot, setRepoRoot] = useState('')
  const [instruction, setInstruction] = useState('Add a /health route to web console and update README')
  const [patch, setPatch] = useState('')

  async function propose() {
    const res = await fetch('http://localhost:3112/api/patch/propose', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot, instruction })
    })
    const json = await res.json()
    setPatch(json.patch || '')
  }

  async function apply() {
    const res = await fetch('http://localhost:3112/api/cursor/apply_patch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot, patch })
    })
    const json = await res.json()
    alert(json.ok ? 'Patch applied' : ('Failed: ' + (json.error || 'unknown')))
  }

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <input value={repoRoot} onChange={(e)=>setRepoRoot(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8 }} />
      <textarea value={instruction} onChange={(e)=>setInstruction(e.target.value)} rows={3} style={{ padding: 8 }} />
      <div style={{ display: 'flex', gap: 8 }}>
        <button onClick={propose} style={{ padding: '8px 12px' }}>Generate patch</button>
        <button onClick={apply} style={{ padding: '8px 12px' }}>Apply patch</button>
      </div>
      <textarea value={patch} onChange={(e)=>setPatch(e.target.value)} rows={8} style={{ padding: 8, fontFamily: 'ui-monospace' }} placeholder="Unified diff will appear here..." />
    </div>
  )
}

function StatusChip({ ok, running }: { ok: boolean | null, running: boolean }) {
  const bg = running ? '#ffcc00' : ok === null ? '#999' : ok ? '#16a34a' : '#dc2626'
  const label = running ? 'running' : ok === null ? 'idle' : ok ? 'passed' : 'failed'
  return <span style={{ display: 'inline-block', padding: '2px 8px', borderRadius: 999, background: bg, color: '#fff', fontSize: 12 }}>{label}</span>
}

function TestRunner({ onResult }: { onResult?: (ok: boolean)=>void }) {
  const [cwd, setCwd] = useState('')
  const [kind, setKind] = useState('pytest')
  const [stdout, setStdout] = useState('')
  const [stderr, setStderr] = useState('')
  const [running, setRunning] = useState(false)
  const [ok, setOk] = useState<boolean | null>(null)

  async function run() {
    setRunning(true)
    setOk(null)
    setStdout('')
    setStderr('')
    try {
      const res = await fetch('http://localhost:3112/api/tests/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind, cwd })
      })
      const json = await res.json()
      const o = !!json.ok
      setOk(o)
      setStdout(json.stdout || '')
      setStderr(json.stderr || '')
      onResult && onResult(o)
    } catch (e: any) {
      setOk(false)
      setStderr(String(e))
      onResult && onResult(false)
    } finally {
      setRunning(false)
    }
  }

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <input value={cwd} onChange={(e)=>setCwd(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8, flex: 1 }} />
        <select value={kind} onChange={(e)=>setKind(e.target.value)} style={{ padding: 8, width: 180 }}>
          <option value="pytest">pytest</option>
          <option value="jest">jest</option>
          <option value="xcodebuild">xcodebuild</option>
        </select>
        <button onClick={run} disabled={running || !cwd} style={{ padding: '8px 12px', width: 120 }}>{running ? 'Running…' : 'Run tests'}</button>
        <StatusChip ok={ok} running={running} />
      </div>
      <div style={{ display: 'grid', gap: 6 }}>
        <label>Stdout</label>
        <pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap', maxHeight: 260, overflow: 'auto' }}>{stdout}</pre>
        <label>Stderr</label>
        <pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap', maxHeight: 180, overflow: 'auto' }}>{stderr}</pre>
      </div>
    </div>
  )
}


    function GitHubPanel({ testsOk }: { testsOk: boolean }) {
      const [owner, setOwner] = useState('brucesaz')
      const [name, setName] = useState('B_Bot')
      const [localPath, setLocalPath] = useState('~/code/B_Bot')
      const [status, setStatus] = useState<any>(null)

      async function authStatus() {
        const r = await fetch('http://localhost:3112/api/github/auth_status')
        setStatus(await r.json())
      }
      async function createRepo() {
        const r = await fetch('http://localhost:3112/api/github/create_repo', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ owner, name, visibility: 'private', local_path: localPath })
        })
        setStatus(await r.json())
      }
      async function pushInitial() {
        const r = await fetch('http://localhost:3112/api/github/push_initial', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ owner, name, local_path: localPath })
        })
        setStatus(await r.json())
      }
      async function openPR() {
        const r = await fetch('http://localhost:3112/api/github/open_pr', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            owner, name,
            title: 'Bridge: initial scaffolding',
            body: 'This PR was opened by the Dev Bridge.

            Contains initial setup files.',
            base: 'main',
            local_path: localPath,
            create_branch_name: 'bridge/initial-pr',
            commit_message: 'chore: bridge initial PR'
          })
        })
        setStatus(await r.json())
      }

      return (
        <div style={{ marginTop: 16, padding: 12, border: '1px solid #ddd', borderRadius: 8, maxWidth: 720 }}>
          <h2>GitHub</h2>
          <div style={{ display: 'grid', gap: 8 }}>
            <input value={owner} onChange={e=>setOwner(e.target.value)} placeholder="owner/org" style={{ padding: 8 }} />
            <input value={name} onChange={e=>setName(e.target.value)} placeholder="repo name" style={{ padding: 8 }} />
            <input value={localPath} onChange={e=>setLocalPath(e.target.value)} placeholder="local repo path" style={{ padding: 8 }} />
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button onClick={authStatus} style={{ padding: '8px 12px' }}>Auth status</button>
              <button onClick={createRepo} style={{ padding: '8px 12px' }}>Create repo</button>
              <button onClick={pushInitial} style={{ padding: '8px 12px' }}>Push initial</button>
              <button onClick={openPR} disabled={!testsOk} style={{ padding: '8px 12px' }}>Open PR (draft)</button>
            </div>
            {status && <pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(status, null, 2)}</pre>}
          </div>
        </div>
      )
    }


function DeployPanel() {
  const [repoRoot, setRepoRoot] = useState('~/code/B_Bot')
  const [out, setOut] = useState<any>(null)

  async function deploy() {
    const r = await fetch('http://localhost:3112/api/macos/deploy', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot })
    })
    setOut(await r.json())
  }

  return (
    <div style={{ marginTop: 16, padding: 12, border: '1px solid #ddd', borderRadius: 8, maxWidth: 720 }}>
      <h2>Deploy on this Mac</h2>
      <p style={{ margin: 0 }}>Writes LaunchAgents and loads them so the bot runs at login.</p>
      <div style={{ display: 'grid', gap: 8, marginTop: 8 }}>
        <input value={repoRoot} onChange={e=>setRepoRoot(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8 }} />
        <button onClick={deploy} style={{ padding: '8px 12px', width: 200 }}>Deploy on this Mac</button>
        {out && <pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(out, null, 2)}</pre>}
      </div>
    </div>
  )
}
