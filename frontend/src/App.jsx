import { Suspense, lazy, useEffect, useMemo, useState } from 'react'
import { sampleStoryboard } from './video/sampleStoryboard'
import './App.css'

const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
const PreviewPlayer = lazy(() => import('@remotion/player').then((module) => ({ default: module.Player })))
const PreviewComposition = lazy(() => import('./video/MicrochipVideo.jsx').then((module) => ({ default: module.MicrochipVideo })))

async function api(path, options) {
  const response = await fetch(`${API_BASE}${path}`, options)
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || data.error || `Request failed (${response.status})`)
  return data
}

const projectUrl = (path) => path?.startsWith('http') ? path : `${API_BASE}${path || ''}`

function Icon({ name, size = 18 }) {
  const shared = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true }
  const paths = {
    grid: <><rect x="3.5" y="3.5" width="7" height="7" rx="1" /><rect x="13.5" y="3.5" width="7" height="7" rx="1" /><rect x="3.5" y="13.5" width="7" height="7" rx="1" /><rect x="13.5" y="13.5" width="7" height="7" rx="1" /></>,
    reel: <><rect x="4" y="4" width="16" height="16" rx="3" /><path d="m10 8 6 4-6 4z" /></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z" /><path d="m3 12 9 5 9-5M3 16l9 5 9-5" /></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    download: <><path d="M12 3v12m-5-5 5 5 5-5" /><path d="M5 17v3h14v-3" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    sparkle: <><path d="m12 3 1.5 5.5L19 10l-5.5 1.5L12 17l-1.5-5.5L5 10l5.5-1.5L12 3Z" /><path d="m19 16 .7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16Z" /></>,
    pulse: <><path d="M3 12h4l2.2-6 4.2 12 2.2-6H21" /></>,
    play: <path d="m9 6 9 6-9 6z" />,
    check: <path d="m5 12 4 4L19 6" />,
    close: <path d="m6 6 12 12M18 6 6 18" />,
    file: <><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" /><path d="M14 3v6h6M8 13h8M8 17h8" /></>,
  }
  return <svg {...shared}>{paths[name] || paths.sparkle}</svg>
}

function StepIcon({ status }) {
  if (status === 'complete') return <span className="step-icon done"><Icon name="check" size={14} /></span>
  if (status === 'running') return <span className="step-icon running"><i /></span>
  if (status === 'failed') return <span className="step-icon failed"><Icon name="close" size={14} /></span>
  if (status === 'skipped') return <span className="step-icon skipped"><span>—</span></span>
  return <span className="step-icon pending" />
}

function ProjectStatus({ status }) {
  const label = status === 'complete' ? 'Ready' : status === 'failed' ? 'Needs attention' : status === 'queued' ? 'Queued' : 'In production'
  return <span className={`status-pill status-${status || 'pending'}`}><i />{label}</span>
}

function App() {
  const [form, setForm] = useState({ topic: 'How does a microchip work?', duration: 45, language: 'English', style: 'Cinematic Macro', render_quality: 'final', voice_preference: 'Auto', three_d_enabled: false })
  const [projects, setProjects] = useState([])
  const [activeProject, setActiveProject] = useState(null)
  const [health, setHealth] = useState('checking')
  const [comfyStatus, setComfyStatus] = useState(null)
  const [blenderStatus, setBlenderStatus] = useState(null)
  const [voices, setVoices] = useState(['Auto'])
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [videoFailed, setVideoFailed] = useState(false)

  const loadProjects = async () => {
    try {
      const data = await api('/api/projects')
      setProjects(data.projects || [])
    } catch {
      setHealth('offline')
    }
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([api('/health'), api('/api/projects')])
      .then(([service, data]) => {
        if (cancelled) return
        setHealth(service.status === 'healthy' ? 'online' : 'offline')
        setProjects(data.projects || [])
      })
      .catch(() => { if (!cancelled) setHealth('offline') })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    let cancelled = false
    Promise.all([api('/api/blender/status'), api('/api/voices')]).then(([blender, voiceData]) => {
      if (cancelled) return
      setBlenderStatus(blender)
      setVoices(voiceData.voices?.length ? voiceData.voices : ['Auto'])
    }).catch(() => {
      if (!cancelled) {
        setBlenderStatus({ installed: false })
        setVoices(['Auto'])
      }
    })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    let cancelled = false
    const refreshComfyStatus = async () => {
      try {
        const status = await api('/api/comfyui/status')
        if (!cancelled) setComfyStatus(status)
      } catch {
        if (!cancelled) setComfyStatus({ running: false, checkpoint_available: false })
      }
    }
    refreshComfyStatus()
    const timer = window.setInterval(refreshComfyStatus, 15000)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [])

  useEffect(() => {
    if (!activeProject?.id || !['queued', 'processing'].includes(activeProject.status)) return undefined
    let cancelled = false
    const timer = window.setInterval(async () => {
      try {
        const project = await api(`/api/projects/${activeProject.id}`)
        if (cancelled) return
        setActiveProject(project)
        if (['complete', 'failed'].includes(project.status)) loadProjects()
      } catch (pollError) {
        if (!cancelled) setError(pollError.message)
      }
    }, 1300)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [activeProject?.id, activeProject?.status])

  const completedCount = projects.filter((project) => project.status === 'complete').length
  const activeCount = projects.filter((project) => ['queued', 'processing'].includes(project.status)).length
  const storyboard = activeProject?.storyboard || sampleStoryboard
  const previewFrames = useMemo(() => Math.max(30, Math.ceil((storyboard.scenes || []).reduce((sum, scene) => sum + (Number(scene.duration_seconds) || 1), 0) * 30)), [storyboard])

  const startProject = async (event) => {
    event.preventDefault()
    if (submitting) return
    setSubmitting(true)
    setError('')
    setVideoFailed(false)
    try {
      const response = await api('/api/generate-video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...form, duration: Number(form.duration) }),
      })
      const project = await api(`/api/projects/${response.project_id}`)
      setActiveProject(project)
      await loadProjects()
      document.querySelector('#production')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    } catch (requestError) {
      setError(requestError.message || 'Could not start the production job.')
    } finally {
      setSubmitting(false)
    }
  }

  const openProject = async (projectId) => {
    try {
      setError('')
      setVideoFailed(false)
      setActiveProject(await api(`/api/projects/${projectId}`))
      document.querySelector('#production')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  const retryProject = async () => {
    if (!activeProject?.id) return
    try {
      setError('')
      await api(`/api/projects/${activeProject.id}/retry`, { method: 'POST' })
      setActiveProject(await api(`/api/projects/${activeProject.id}`))
      await loadProjects()
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  const sourceVideo = activeProject?.status === 'complete' && activeProject.video_url && !videoFailed
  const stages = activeProject?.steps || [
    { id: 'research', label: 'Research Agent', status: 'pending' },
    { id: 'script', label: 'Script Agent', status: 'pending' },
    { id: 'storyboard', label: 'Storyboard Agent', status: 'pending' },
    { id: 'visual', label: 'ComfyUI Supporting Assets', status: 'pending' },
    { id: 'scene3d', label: '3D Scene Generation', status: 'pending' },
    { id: 'voice', label: 'Voiceover', status: 'pending' },
    { id: 'animation', label: '3D Animation', status: 'pending' },
    { id: 'render', label: 'Final Rendering', status: 'pending' },
    { id: 'quality', label: 'Quality Check', status: 'pending' },
  ]

  return (
    <div className="studio-shell">
      <aside className="sidebar">
        <a className="studio-logo" href="#home" aria-label="AI Reel Studio home">
          <span className="logo-symbol"><i /><i /><i /></span>
          <span>REEL<span className="logo-light">STUDIO</span><small>CREATIVE SYSTEMS</small></span>
        </a>

        <span className="nav-label">WORKSPACE</span>
        <nav className="main-nav">
          <a className="nav-item selected" href="#home"><Icon name="grid" /> Overview</a>
          <a className="nav-item" href="#create"><Icon name="plus" /> New production</a>
          <a className="nav-item" href="#recent"><Icon name="reel" /> Projects <span className="nav-count">{projects.length}</span></a>
        </nav>

        <span className="nav-label pipeline-label">PRODUCTION</span>
        <div className="sidebar-pipeline">
          <div className="sidebar-pulse"><Icon name="pulse" size={17} /></div>
          <div><strong>{activeCount ? 'Pipeline active' : 'Studio ready'}</strong><span>{activeCount ? `${activeCount} job${activeCount === 1 ? '' : 's'} in progress` : 'Local render engine online'}</span></div>
          <span className={`tiny-status ${health}`} />
        </div>

        <div className="sidebar-bottom">
          <div className="plan-card"><span className="plan-icon"><Icon name="sparkle" /></span><strong>Local-first by design</strong><p>Rendered on your machine. One AI request per new video.</p></div>
          <div className="profile"><span className="profile-avatar">AR</span><span><strong>Studio workspace</strong><small>Personal creator</small></span><span className="profile-menu">···</span></div>
        </div>
      </aside>

      <main className="studio-main" id="home">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><b>/</b><strong>Overview</strong></div>
          <div className="topbar-right"><span className={`service-indicator ${health}`}><i />{health === 'online' ? 'API connected' : health === 'checking' ? 'Connecting' : 'API offline'}</span><span className="avatar-mini">A</span></div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div><span className="eyebrow"><span /> YOUR CREATIVE WORKSPACE</span><h1>Ideas into motion<span>.</span></h1><p>Turn any topic into a scripted, narrated short video.</p></div>
            <div className="welcome-mark"><span>STUDIO<br />NO. 001</span><div><i /><i /><i /><i /></div></div>
          </section>

          {error ? <div className="error-banner"><Icon name="close" size={16} /><span>{error}</span><button type="button" onClick={() => setError('')} aria-label="Dismiss error"><Icon name="close" size={15} /></button></div> : null}

          <section className="stats-row" aria-label="Studio overview">
            <div className="stat-card"><span className="stat-icon olive"><Icon name="reel" /></span><div><small>TOTAL PROJECTS</small><strong>{projects.length.toString().padStart(2, '0')}</strong></div><span className="stat-note">All time</span></div>
            <div className="stat-card"><span className="stat-icon lime"><Icon name="check" /></span><div><small>VIDEOS READY</small><strong>{completedCount.toString().padStart(2, '0')}</strong></div><span className="stat-note">Quality checked</span></div>
            <div className="stat-card"><span className="stat-icon gold"><Icon name="pulse" /></span><div><small>IN PRODUCTION</small><strong>{activeCount.toString().padStart(2, '0')}</strong></div><span className="stat-note">Live job status</span></div>
          </section>

          <section className="workspace-grid" id="create">
            <div className="creation-card panel">
              <div className="section-heading"><div><span className="section-index">01 / CREATE</span><h2>Build a new reel</h2><p>Set the direction. Your agents handle the production.</p></div><span className="heading-stamp"><Icon name="sparkle" size={18} /></span></div>
              <form onSubmit={startProject}>
                <label className="field-label" htmlFor="topic">VIDEO TOPIC <span>Required</span></label>
                <div className="topic-wrap"><Icon name="sparkle" size={18} /><input id="topic" type="text" minLength={3} maxLength={300} required value={form.topic} onChange={(event) => setForm({ ...form, topic: event.target.value })} placeholder="What should your reel explain?" /><kbd>⌘ ↵</kbd></div>
                <div className="form-grid">
                  <div><label className="field-label" htmlFor="duration">DURATION</label><div className="select-wrap"><Icon name="clock" size={16} /><select id="duration" value={form.duration} onChange={(event) => setForm({ ...form, duration: Number(event.target.value) })}><option value="30">30 seconds · Quick</option><option value="45">45 seconds · Standard</option><option value="60">60 seconds · Deep dive</option><option value="90">90 seconds · Extended</option></select><span>⌄</span></div></div>
                  <div><label className="field-label" htmlFor="language">LANGUAGE</label><div className="select-wrap"><span className="language-glyph">文</span><select id="language" value={form.language} onChange={(event) => setForm({ ...form, language: event.target.value })}><option>English</option><option>Hindi</option><option>Hinglish</option></select><span>⌄</span></div></div>
                </div>
                <div className="production-config">
                  <div className="production-config-heading"><span>PRODUCTION ENGINE</span><small>{blenderStatus?.installed ? `${blenderStatus.version || 'Blender'} Â· Eevee` : 'Blender not detected'}</small></div>
                  <label className="engine-toggle"><input type="checkbox" checked={form.three_d_enabled} onChange={(event) => setForm({ ...form, three_d_enabled: event.target.checked })} /><span className="engine-toggle-track"><i /></span><span><strong>Blender 3D animation</strong><small>One continuous scene and camera path</small></span></label>
                  <div className="form-grid production-settings-grid">
                    <div><label className="field-label" htmlFor="render-quality">RENDER QUALITY</label><div className="select-wrap"><Icon name="layers" size={15} /><select id="render-quality" value={form.render_quality} onChange={(event) => setForm({ ...form, render_quality: event.target.value })}><option value="preview">Preview Â· 540 Ã— 960</option><option value="final">Final Â· 1080 Ã— 1920</option></select><span>âŒ„</span></div></div>
                    <div><label className="field-label" htmlFor="voice">LOCAL VOICE</label><div className="select-wrap"><span className="language-glyph">â—‰</span><select id="voice" value={form.voice_preference} onChange={(event) => setForm({ ...form, voice_preference: event.target.value })}>{voices.map((voice) => <option key={voice} value={voice}>{voice}</option>)}</select><span>âŒ„</span></div></div>
                  </div>
                </div>
                <label className="field-label style-label" htmlFor="visual-direction">VISUAL DIRECTION</label>
                <input className="style-input" id="visual-direction" type="text" maxLength={60} value={form.style} onChange={(event) => setForm({ ...form, style: event.target.value })} placeholder="Describe a look or genre, e.g. Horror Noir" />
                <p className="style-help">Choose any genre or look: horror noir, documentary, anime, travel film, and more.</p>
                <div className="form-bottom"><span><i /> Gemini + local production</span><button className="generate-button" type="submit" disabled={submitting || health === 'offline'}>{submitting ? 'Starting…' : 'Generate video'}<Icon name="arrow" size={17} /></button></div>
              </form>
            </div>

            <section className="preview-card panel" id="production">
              <div className="preview-heading"><div><span className="section-index">02 / PREVIEW</span><h2>{activeProject?.title || 'Your canvas'}</h2></div>{activeProject ? <ProjectStatus status={activeProject.status} /> : <span className="draft-tag">STUDIO SAMPLE</span>}</div>
              <div className="preview-stage">
                {sourceVideo ? <video key={activeProject.id} className="final-video" src={projectUrl(activeProject.video_url)} poster={activeProject.thumbnail_url ? projectUrl(activeProject.thumbnail_url) : undefined} controls playsInline onError={() => setVideoFailed(true)} /> : activeProject?.storyboard ? (
                  <Suspense fallback={<div className="player-loading">Preparing the frame preview…</div>}><PreviewPlayer key={activeProject.id} component={PreviewComposition} inputProps={{ storyboard: activeProject.storyboard, musicUrl: activeProject.audio?.music_url, sfxUrl: activeProject.audio?.sfx_url, apiBaseUrl: API_BASE, blenderVideoUrl: activeProject.blender_video_url, renderQuality: activeProject.render_quality || 'final' }} durationInFrames={previewFrames} fps={30} compositionWidth={activeProject.render_quality === 'preview' ? 540 : 1080} compositionHeight={activeProject.render_quality === 'preview' ? 960 : 1920} style={{ width: '100%', height: '100%' }} controls loop autoPlay={activeProject.status !== 'complete'} /></Suspense>
                ) : <Suspense fallback={<div className="player-loading">Preparing the frame preview…</div>}><PreviewPlayer component={PreviewComposition} inputProps={{ storyboard: sampleStoryboard }} durationInFrames={45 * 30} fps={30} compositionWidth={1080} compositionHeight={1920} style={{ width: '100%', height: '100%' }} controls loop /></Suspense>}
                {activeProject && ['queued', 'processing'].includes(activeProject.status) ? <div className="preview-progress"><span>{activeProject.current_step?.replaceAll('_', ' ') || 'Preparing production'}</span><strong>{activeProject.progress || 0}%</strong><div><i style={{ width: `${activeProject.progress || 0}%` }} /></div></div> : null}
                {activeProject?.status === 'failed' ? <div className="preview-failure"><span>Production stopped</span><p>{activeProject.error}</p>{activeProject.storyboard ? <button type="button" onClick={retryProject}>Retry saved storyboard <Icon name="arrow" size={13} /></button> : null}</div> : null}
              </div>
              <div className="preview-meta"><div><span className="preview-topic">{activeProject?.topic || 'HOW DOES A MICROCHIP WORK?'}</span><span className="preview-spec">{activeProject?.final_duration || storyboard.total_duration}s <i /> 9:16 <i /> {activeProject?.render_quality === 'preview' ? '540 × 960' : '1080 × 1920'}</span></div><span className="fps-badge">30 FPS</span></div>
              {activeProject?.status === 'complete' ? <div className="export-actions"><a className="export-main" href={projectUrl(activeProject.video_url)} download><Icon name="download" size={16} /> Download MP4</a><a href={projectUrl(activeProject.thumbnail_url)} download>Thumbnail</a><a href={projectUrl(activeProject.subtitle_url)} download>Subtitles</a><a href={projectUrl(activeProject.storyboard_url)} download>Storyboard</a>{activeProject.blender_video_url ? <a href={projectUrl(activeProject.blender_video_url)} download>3D scene</a> : null}{activeProject.quality?.contact_sheet ? <a href={projectUrl(activeProject.quality.contact_sheet)} download>Contact sheet</a> : null}</div> : null}
              {activeProject?.model_error && activeProject.generation_mode === 'local-fallback' ? <p className="fallback-note">Gemini was unavailable, so this project used a local draft. Review it before publishing.</p> : null}
            </section>
          </section>

          <section className="production-grid">
            <div className="pipeline-card panel">
              <div className="pipeline-heading"><div><span className="section-index">03 / WORKFLOW</span><h2>Production pipeline</h2></div><span className="live-label"><i /> {activeProject ? 'LIVE JOB DATA' : 'READY TO RUN'}</span></div>
              <div className="pipeline-list">
                {stages.map((stage, index) => <div className={`pipeline-step ${stage.status}`} key={stage.id}>
                  <StepIcon status={stage.status} />
                  <span className="pipeline-number">0{index + 1}</span>
                  <div className="pipeline-step-copy"><strong>{stage.label}</strong><small>{stage.message || (stage.status === 'pending' ? 'Waiting for a production job' : '')}</small></div>
                  {stage.status === 'running' ? <span className="step-running-label">ACTIVE</span> : stage.status === 'complete' ? <span className="step-complete-label">DONE</span> : null}
                </div>)}
              </div>
              {activeProject?.quality ? <div className="quality-summary"><span className="quality-check"><Icon name="check" size={14} /></span><div><strong>{activeProject.quality.passed ? 'Output checks passed' : 'Output needs review'}</strong><small>{activeProject.quality.metadata?.video_codec?.toUpperCase() || 'MP4'} · {activeProject.quality.metadata?.width || '—'} × {activeProject.quality.metadata?.height || '—'} · {activeProject.quality.metadata?.duration_seconds || activeProject.final_duration || '—'} sec</small></div></div> : null}
              {activeProject?.quality?.warnings?.length ? <div className="quality-notes">{activeProject.quality.warnings.map((warning) => <p key={warning}>{warning}</p>)}</div> : null}
            </div>

            <div className="storyboard-card panel">
              <div className="pipeline-heading"><div><span className="section-index">04 / STORYBOARD</span><h2>{activeProject?.storyboard ? 'Scene breakdown' : 'Ready for your idea'}</h2></div><span className="storyboard-icon"><Icon name="layers" size={18} /></span></div>
              <div className={`model-status ${comfyStatus?.running && comfyStatus?.checkpoint_available ? 'ready' : comfyStatus?.running ? 'missing-model' : 'offline'}`}>
                <span className="model-status-dot" />
                <div><strong>ComfyUI · {comfyStatus?.running ? 'local service online' : 'waiting for local service'}</strong>
                  <small>{comfyStatus?.model || 'Stable Diffusion 1.5 FP16'} · {comfyStatus?.resolution?.width || 512} × {comfyStatus?.resolution?.height || 512}
                    {comfyStatus?.gpu?.name ? ` · ${comfyStatus.gpu.name}` : ''}</small></div>
                <span className="model-status-label">{comfyStatus?.checkpoint_available ? 'READY' : comfyStatus?.running ? 'MODEL MISSING' : 'OFFLINE'}</span>
              </div>
              <div className={`model-status ${blenderStatus?.installed ? 'ready' : 'offline'}`}>
                <span className="model-status-dot" />
                <div><strong>Blender · {blenderStatus?.version?.replace(/^Blender\s+/i, '') || 'Eevee renderer'}</strong>
                  <small>{blenderStatus?.installed ? 'Background 3D scene and animation rendering' : 'Renderer not detected'}</small></div>
                <span className="model-status-label">{blenderStatus?.installed ? 'READY' : 'OFFLINE'}</span>
              </div>
              {activeProject?.storyboard?.scenes?.length ? <div className="scene-list">
                {activeProject.storyboard.scenes.map((scene, index) => <details className="scene-item" key={`${scene.scene_number}-${scene.title}`} open={index === 0}>
                  <summary><span className="scene-list-number">{String(index + 1).padStart(2, '0')}</span><span className="scene-list-title">{scene.title}</span><span className="scene-list-time">{scene.duration_seconds}s</span><span className="scene-chevron">⌄</span></summary>
                  <div className="scene-detail"><p>{scene.narration}</p><span>{scene.visual_type || 'visual'} · {scene.on_screen_text}</span></div>
                </details>)}
              </div> : <div className="empty-storyboard"><div><Icon name="file" size={20} /></div><p>Your research, narration and storyboard appear here as your first video is produced.</p><span>One topic in. A complete production out.</span></div>}
              {activeProject?.visual_assets?.length ? <div className="visual-assets-panel">
                <div className="visual-assets-heading"><div><strong>Generated illustrations</strong><small>{activeProject.visual_generation?.assets_generated || 0} of {activeProject.visual_generation?.assets_total || activeProject.visual_assets.length} ready · {activeProject.visual_generation?.model_display_name || 'Stable Diffusion 1.5 FP16'}</small></div><span>{activeProject.visual_generation?.assets_failed || 0} failed</span></div>
                <div className="visual-assets-grid">{activeProject.visual_assets.map((asset) => <div className={`visual-asset-card ${asset.status}`} key={`${activeProject.id}-${asset.scene_number}`}>
                  <div className="visual-asset-image">{asset.url ? <img src={projectUrl(asset.url)} alt={`${asset.title} generated illustration`} loading="lazy" /> : <span>{asset.status === 'running' ? `${asset.progress || 0}%` : 'Queued'}</span>}
                    <span className="visual-asset-state">{asset.status === 'complete' ? asset.cache_hit ? 'CACHED' : 'READY' : asset.status === 'failed' ? 'SVG FALLBACK' : asset.status === 'running' ? `${asset.progress || 0}%` : 'QUEUED'}</span>
                  </div><strong>{String(asset.scene_number).padStart(2, '0')} · {asset.title}</strong>{asset.error ? <small title={asset.error}>{asset.error}</small> : null}
                </div>)}</div>
              </div> : null}
              {activeProject?.storyboard?.fact_check_notes?.length ? <div className="fact-check-box"><strong>Research notes</strong>{activeProject.storyboard.fact_check_notes.slice(0, 2).map((note) => <p key={note}>{note}</p>)}</div> : null}
              {activeProject?.storyboard?.sources?.length ? <div className="source-list"><strong>Sources</strong>{activeProject.storyboard.sources.map((source, index) => <a key={`${source.url}-${index}`} href={source.url} target="_blank" rel="noreferrer">{source.label || source.url}<Icon name="arrow" size={12} /></a>)}</div> : null}
            </div>
          </section>

          <section className="recent-section" id="recent">
            <div className="recent-heading"><div><span className="section-index">05 / LIBRARY</span><h2>Recent projects</h2></div><button type="button" className="refresh-button" onClick={loadProjects}>Refresh <Icon name="arrow" size={15} /></button></div>
            {projects.length ? <div className="project-grid">{projects.slice(0, 6).map((project) => <button className="project-card" type="button" key={project.id} onClick={() => openProject(project.id)}>
              <span className="project-cover">{project.thumbnail_url ? <img src={projectUrl(project.thumbnail_url)} alt="" /> : <><span className="cover-rings" /><span className="cover-chip"><i /><i /><i /></span></>}<span className="cover-duration">{project.duration}s</span></span>
              <span className="project-card-body"><strong>{project.title || project.topic}</strong><small>{new Date(project.created_at).toLocaleDateString()} <i /> {project.status === 'complete' ? 'Rendered' : project.status === 'failed' ? 'Failed' : `${project.progress || 0}% complete`}</small></span><ProjectStatus status={project.status} />
            </button>)}</div> : <div className="empty-projects"><span className="empty-project-icon"><Icon name="reel" size={20} /></span><span><strong>No reels yet</strong><small>Your completed productions will live here.</small></span><a href="#create">Start your first <Icon name="arrow" size={14} /></a></div>}
          </section>
          <footer className="page-footer"><span>AI REEL STUDIO · LOCAL VIDEO WORKFLOW</span><span>Built for ideas that deserve motion.</span></footer>
        </div>
      </main>
    </div>
  )
}

export default App
