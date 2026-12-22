import { AbsoluteFill, Audio, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'

const clamp = (value) => Math.min(1, Math.max(0, value))

export const BlenderSceneOverlay = ({ scene, index, sceneCount, durationInFrames, sfxUrl }) => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const duration = Math.max(1, durationInFrames)
  const narration = String(scene.narration || scene.visual_description || '').trim()
  const words = narration.split(/\s+/).filter(Boolean)
  const speechFrames = Math.max(1, Math.round((Number(scene.audio_duration_seconds) || duration / fps) * fps))
  const activeWord = Math.min(words.length - 1, Math.floor((frame / speechFrames) * words.length))
  const titleOpacity = interpolate(frame, [0, 16, Math.min(duration - 1, 74), Math.min(duration - 1, 100)], [0, 1, 0.94, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  })
  const captionOpacity = interpolate(frame, [0, 10, duration - 14, duration - 1], [0, 0.96, 0.96, 0.72], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  })
  const audioSource = scene.audio_url?.startsWith('/generated/') ? staticFile(scene.audio_url.slice(1)) : scene.audio_url
  const effectSource = sfxUrl?.startsWith('/generated/') ? staticFile(sfxUrl.slice(1)) : sfxUrl
  const sceneLabel = String(scene.on_screen_text || scene.title || `Scene ${index + 1}`).toUpperCase()

  return (
    <AbsoluteFill className="blender-overlay" style={{ pointerEvents: 'none' }}>
      <div className="blender-overlay-vignette" />
      <header className="blender-overlay-top">
        <span className="blender-brand"><i /> AI REEL STUDIO <b>3D EXPLAINER</b></span>
        <span className="blender-counter">{String(index + 1).padStart(2, '0')} <i /> {String(sceneCount).padStart(2, '0')}</span>
      </header>
      <div className="blender-shot-title" style={{ opacity: titleOpacity }}>
        <span>FIELD NOTE / {String(index + 1).padStart(2, '0')}</span>
        <h2>{sceneLabel}</h2>
      </div>
      <div className="blender-caption-wrap" style={{ opacity: captionOpacity }}>
        <span className="blender-caption-kicker"><i /> NARRATION</span>
        <p>{words.map((word, wordIndex) => <span key={`${word}-${wordIndex}`} className={wordIndex === activeWord ? 'blender-active-word' : ''}>{word}{wordIndex < words.length - 1 ? ' ' : ''}</span>)}</p>
      </div>
      <div className="blender-progress-track"><div style={{ transform: `scaleX(${clamp((index + (frame + 1) / duration) / sceneCount)})` }} /></div>
      {audioSource ? <Audio src={audioSource} volume={0.94} /> : null}
      {effectSource ? <Audio src={effectSource} volume={0.11} /> : null}
    </AbsoluteFill>
  )
}
