import { AbsoluteFill, Audio, OffthreadVideo, Sequence, staticFile, useVideoConfig } from 'remotion'
import { Scene } from './Scene.jsx'
import { BlenderSceneOverlay } from './BlenderSceneOverlay.jsx'
import { sampleStoryboard } from './sampleStoryboard.js'
import './video.css'

export const MicrochipVideo = ({ storyboard = sampleStoryboard, musicUrl = null, sfxUrl = null, apiBaseUrl = 'http://127.0.0.1:8000', blenderVideoUrl = null }) => {
  const { fps } = useVideoConfig()
  const scenes = Array.isArray(storyboard?.scenes) && storyboard.scenes.length ? storyboard.scenes : sampleStoryboard.scenes
  const totalFrames = scenes.reduce((sum, scene) => sum + Math.max(1, Number(scene.duration_seconds) || 1) * fps, 0)
  const musicSource = musicUrl?.startsWith('/generated/') ? staticFile(musicUrl.slice(1)) : musicUrl
  const effectSource = sfxUrl?.startsWith('/generated/') ? staticFile(sfxUrl.slice(1)) : sfxUrl
  const blenderSource = blenderVideoUrl?.startsWith('/')
    ? `${apiBaseUrl.replace(/\/$/, '')}${blenderVideoUrl}`
    : blenderVideoUrl
  return (
    <AbsoluteFill style={{ backgroundColor: '#e8e2d4' }}>
      {musicSource ? <Audio src={musicSource} volume={0.18} /> : null}
      {blenderSource ? <OffthreadVideo src={blenderSource} muted volume={0} style={{ width: '100%', height: '100%', objectFit: 'cover' }} /> : null}
      {scenes.map((scene, index) => {
        const durationInFrames = Math.max(1, Math.round((Number(scene.duration_seconds) || 1) * fps))
        const from = scenes.slice(0, index).reduce((sum, previous) => sum + Math.max(1, Math.round((Number(previous.duration_seconds) || 1) * fps)), 0)
        return (
          <Sequence key={`${scene.scene_number ?? index}-${index}`} from={from} durationInFrames={durationInFrames}>
            {blenderSource ? (
              <BlenderSceneOverlay scene={scene} index={index} sceneCount={scenes.length} durationInFrames={durationInFrames} sfxUrl={effectSource} />
            ) : (
              <Scene
                scene={scene}
                apiBaseUrl={apiBaseUrl}
                index={index}
                sceneCount={scenes.length}
                offsetFrames={from}
                totalFrames={totalFrames}
                sceneDurationFrames={durationInFrames}
                sfxUrl={effectSource}
                visualStyle={storyboard?.visual_style || ''}
                storyTitle={storyboard?.title || ''}
              />
            )}
          </Sequence>
        )
      })}
    </AbsoluteFill>
  )
}
