import { sampleStoryboard } from './sampleStoryboard.js'

export function compositionMetadata({ props }) {
  const scenes = props?.storyboard?.scenes ?? sampleStoryboard.scenes
  const seconds = scenes.reduce((sum, scene) => sum + Math.max(1, Number(scene.duration_seconds) || 1), 0)
  const preview = props?.renderQuality === 'preview'
  return {
    durationInFrames: Math.max(30, Math.ceil(seconds * 30)),
    fps: 30,
    width: preview ? 540 : 1080,
    height: preview ? 960 : 1920,
  }
}
