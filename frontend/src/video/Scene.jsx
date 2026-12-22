import React from 'react'
import { Audio, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion'
import { SceneVisual } from './Visuals.jsx'

const clamp = (value) => Math.min(1, Math.max(0, value))

export const Scene = ({ scene, index, sceneCount, offsetFrames, totalFrames, sceneDurationFrames, sfxUrl, apiBaseUrl, visualStyle = '', storyTitle = '' }) => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const progress = clamp((offsetFrames + frame) / totalFrames)
  const narration = String(scene.narration || scene.visual_description || scene.title || '').trim()
  const words = narration.split(/\s+/).filter(Boolean)
  const speechFrames = Math.max(1, Math.round((Number(scene.audio_duration_seconds) || sceneDurationFrames / fps) * fps))
  const activeWord = Math.min(words.length - 1, Math.floor((frame / speechFrames) * words.length))
  const captionOpacity = interpolate(frame, [0, Math.max(1, Math.round(fps / 3)), sceneDurationFrames - 12, sceneDurationFrames - 1], [0, 1, 1, 0.8], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  const narrationSource = scene.audio_url?.startsWith('/generated/') ? staticFile(scene.audio_url.slice(1)) : scene.audio_url
  const sceneNumber = String(index + 1).padStart(2, '0')
  const countLabel = String(sceneCount).padStart(2, '0')
  const horror = visualStyle.toLowerCase().includes('horror')
  const assetUrl = scene.visual_asset_url?.startsWith('/')
    ? `${apiBaseUrl.replace(/\/$/, '')}${scene.visual_asset_url}`
    : scene.visual_asset_url
  const artLed = Boolean(assetUrl)
  const cameraPush = interpolate(frame, [0, Math.max(1, sceneDurationFrames - 1)], [1.03, 1.12], { extrapolateRight: 'clamp' })
  const parallaxX = Math.sin(frame / 95) * 14

  return (
    <div className={`reel-scene${artLed ? ' art-led' : ''}${horror ? ' horror-noir' : ''}`}>
      <div className="paper-grain" />
      {assetUrl ? <div className="ai-visual-backdrop" style={{ transform: `translateX(${parallaxX}px) scale(${cameraPush})` }}>
        <Img src={assetUrl} alt={`${scene.title || 'Scene'} generated illustration`} />
      </div> : null}
      <header className="reel-topline">
        <div className="brand-lockup"><span className="brand-mark">AR</span><span>AI REEL STUDIO</span></div>
        <span className="scene-counter">{sceneNumber}<i />{countLabel}</span>
      </header>

      <div className="scene-copy">
        <span className="scene-kicker">कथा {sceneNumber}</span>
        <h1>{scene.title || scene.on_screen_text || `Scene ${index + 1}`}</h1>
        <p className="scene-deck">{scene.visual_description}</p>
      </div>

      <div className="visual-stage">
        <div className="stage-crosshair stage-crosshair-top" />
        {!artLed ? <SceneVisual type={scene.visual_type} visualStyle={visualStyle} /> : null}
        {!artLed ? <span className="stage-index">दृश्य {sceneNumber}</span> : null}
      </div>

      <div className="subtitle-card" style={{ opacity: captionOpacity }}>
        <span className="subtitle-label"><span /> आवाज़</span>
        <p>{words.map((word, wordIndex) => <React.Fragment key={`${word}-${wordIndex}`}>
          <span className={wordIndex === activeWord ? 'subtitle-word active' : 'subtitle-word'}>{word}</span>{' '}
        </React.Fragment>)}</p>
      </div>

      <footer className="reel-footer">
        <span>{storyTitle || 'AI REEL STUDIO'}</span>
        <span>{Math.round(progress * 100)}%</span>
        <div className="reel-progress"><div style={{ transform: `scaleX(${progress})` }} /></div>
      </footer>

      {narrationSource ? <Audio src={narrationSource} volume={0.93} /> : null}
      {sfxUrl ? <Audio src={sfxUrl} volume={0.16} /> : null}
    </div>
  )
}
