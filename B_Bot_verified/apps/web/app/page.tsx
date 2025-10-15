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
    </main>
  )
}
