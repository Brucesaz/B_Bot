'use client'

import { useEffect, useState } from 'react'

type EventMsg = { type: string; id?: string; step?: number; msg?: string; instruction?: string }

export default function Console() {
  const [instruction, setInstruction] = useState('Create a README and open a PR')
  const [events, setEvents] = useState<EventMsg[]>([])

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
    <main style={{ paddingBottom: 48 }}>
      <h1 style={{ fontSize: 24, fontWeight: 600 }}>Dev Bridge — Console</h1>

      <div style={{ display: 'grid', gap: 8, marginTop: 12, maxWidth: 720 }}>
        <h2>Quick Task</h2>
        <textarea value={instruction} onChange={(e) => setInstruction(e.target.value)} rows={4} style={{ width: '100%', padding: 8 }} />
        <button onClick={submit} style={{ padding: '8px 12px', width: 140 }}>Run</button>
      </div>

      <h2 style={{ marginTop: 24 }}>Cursor Controls</h2>
      <CursorControls />

      <h2 style={{ marginTop: 24 }}>Patch Proposer</h2>
      <PatchProposer />

      <h2 style={{ marginTop: 24 }}>GitHub</h2>
      <GitHubPanel />

      <h2 style={{ marginTop: 24 }}>Deploy on this Mac</h2>
      <DeployPanel />

      <h2 style={{ marginTop: 24 }}>Events</h2>
      <ul style={{ paddingLeft: 16 }}>
        {events.map((ev, i) => (<li key={i}><code>{JSON.stringify(ev)}</code></li>))}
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
      method: 'POST', headers: { 'Content-Type': 'application/json' },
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
      {result && (<pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(result, null, 2)}</pre>)}
    </div>
  )
}

function PatchProposer() {
  const [repoRoot, setRepoRoot] = useState('')
  const [instruction, setInstruction] = useState('Add a /health route to web console and update README')
  const [patch, setPatch] = useState('')

  async function propose() {
    const res = await fetch('http://localhost:3112/api/patch/propose', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot, instruction })
    })
    const json = await res.json()
    setPatch(json.patch || '')
  }

  async function apply() {
    const res = await fetch('http://localhost:3112/api/cursor/apply_patch', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot, patch })
    })
    const json = await res.json()
    alert(json.ok ? 'Patch applied' : 'Failed: ' + (json.error || 'unknown'))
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

function GitHubPanel() {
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
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ owner, name, visibility: 'private', local_path: localPath })
    })
    setStatus(await r.json())
  }
  async function pushInitial() {
    const r = await fetch('http://localhost:3112/api/github/push_initial', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ owner, name, local_path: localPath })
    })
    setStatus(await r.json())
  }
  async function openPR() {
    const r = await fetch('http://localhost:3112/api/github/open_pr', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        owner, name,
        title: 'Bridge: initial scaffolding',
        body: `This PR was opened by the Dev Bridge.

Contains initial setup files.`,
        base: 'main',
        local_path: localPath,
        create_branch_name: 'bridge/initial-pr',
        commit_message: 'chore: bridge initial PR'
      })
    })
    setStatus(await r.json())
  }

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <input value={owner} onChange={e=>setOwner(e.target.value)} placeholder="owner/org" style={{ padding: 8 }} />
        <input value={name} onChange={e=>setName(e.target.value)} placeholder="repo name" style={{ padding: 8 }} />
        <input value={localPath} onChange={e=>setLocalPath(e.target.value)} placeholder="local repo path" style={{ padding: 8, minWidth: 240 }} />
      </div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button onClick={authStatus} style={{ padding: '8px 12px' }}>Auth status</button>
        <button onClick={createRepo} style={{ padding: '8px 12px' }}>Create repo</button>
        <button onClick={pushInitial} style={{ padding: '8px 12px' }}>Push initial</button>
        <button onClick={openPR} style={{ padding: '8px 12px' }}>Open PR (draft)</button>
      </div>
      {status && (<pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(status, null, 2)}</pre>)}
    </div>
  )
}

function DeployPanel() {
  const [repoRoot, setRepoRoot] = useState('~/code/B_Bot')
  const [out, setOut] = useState<any>(null)

  async function deploy() {
    const r = await fetch('http://localhost:3112/api/macos/deploy', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_root: repoRoot })
    })
    setOut(await r.json())
  }

  return (
    <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <input value={repoRoot} onChange={e=>setRepoRoot(e.target.value)} placeholder="~/code/B_Bot" style={{ padding: 8, minWidth: 240 }} />
        <button onClick={deploy} style={{ padding: '8px 12px', width: 200 }}>Deploy on this Mac</button>
      </div>
      {out && (<pre style={{ background: '#f6f6f6', padding: 8, whiteSpace: 'pre-wrap' }}>{JSON.stringify(out, null, 2)}</pre>)}
    </div>
  )
}
