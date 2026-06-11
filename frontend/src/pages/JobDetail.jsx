import { useEffect, useState, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import Layout from '../components/Layout'
import StatusBadge from '../components/StatusBadge'
import client from '../api/client'

export default function JobDetail() {
  const { id } = useParams()
  const [job, setJob] = useState(null)
  const [loading, setLoading] = useState(true)
  const pollRef = useRef(null)

  const load = async () => {
    try {
      const res = await client.get(`/v1/jobs/${id}`)
      setJob(res.data)
      if (res.data.status === 'pending' || res.data.status === 'processing') {
        pollRef.current = setTimeout(load, 5000) // auto-poll every 5s
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    return () => clearTimeout(pollRef.current)
  }, [id])

  const fmt = (d) => d ? new Date(d).toLocaleString() : '—'
  const copy = (text) => navigator.clipboard.writeText(text)

  if (loading) return <Layout title="Job Detail"><div className="empty-state"><span className="spinner" /></div></Layout>
  if (!job) return <Layout title="Job Detail"><div className="alert alert-error">Job not found</div></Layout>

  return (
    <Layout title={`Job: ${job.alert_id}`}>
      <div className="page-header">
        <div>
          <Link to="/jobs" className="text-muted" style={{ fontSize: 12 }}>← Back to Jobs</Link>
          <div className="page-title" style={{ marginTop: 4 }}>{job.alert_name}</div>
          <div style={{ display: 'flex', gap: 12, alignItems: 'center', marginTop: 6 }}>
            <StatusBadge status={job.status} />
            {(job.status === 'pending' || job.status === 'processing') && (
              <span className="text-muted" style={{ fontSize: 12 }}>● Auto-refreshing every 5s…</span>
            )}
          </div>
        </div>
      </div>

      {/* Meta */}
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-title" style={{ marginBottom: 14 }}>Job Info</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px,1fr))', gap: 12 }}>
          {[
            ['Job ID',    job.job_id],
            ['Alert ID',  job.alert_id],
            ['Model',     job.model_used || '—'],
            ['Duration',  job.processing_time_ms ? `${(job.processing_time_ms/1000).toFixed(2)}s` : '—'],
            ['Tokens (Prompt)', job.tokens_prompt || '—'],
            ['Tokens (Response)', job.tokens_eval || '—'],
            ['Created',   fmt(job.created_at)],
            ['Completed', fmt(job.completed_at)],
          ].map(([k, v]) => (
            <div key={k}>
              <div className="text-muted" style={{ fontSize: 11, marginBottom: 3 }}>{k}</div>
              <div className="td-mono" style={{ fontSize: 12 }}>{v}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Error */}
      {job.error_message && (
        <div className="alert alert-error" style={{ marginBottom: 16 }}>
          <strong>Error:</strong> {job.error_message}
        </div>
      )}

      {/* AI Response */}
      {job.ai_response && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div className="card-header">
            <span className="card-title">🤖 AI Analysis Response</span>
            <button className="btn btn-ghost btn-sm" onClick={() => copy(job.ai_response)}>⎘ Copy</button>
          </div>
          <div className="code-block">{job.ai_response}</div>
        </div>
      )}

      {/* Raw Log */}
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-header">
          <span className="card-title">📄 Raw Log</span>
          <button className="btn btn-ghost btn-sm" onClick={() => copy(job.raw_log)}>⎘ Copy</button>
        </div>
        <div className="code-block">{job.raw_log}</div>
      </div>

      {/* Prompt */}
      <div className="card">
        <div className="card-header">
          <span className="card-title">💬 SOAR Prompt (Instruction)</span>
          <button className="btn btn-ghost btn-sm" onClick={() => copy(job.prompt)}>⎘ Copy</button>
        </div>
        <div className="code-block">{job.prompt}</div>
      </div>
    </Layout>
  )
}
