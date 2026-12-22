import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { bundle } from '@remotion/bundler'
import { renderMedia, selectComposition } from '@remotion/renderer'

const projectRoot = path.dirname(fileURLToPath(import.meta.url))
const [propsPath, outputPath] = process.argv.slice(2)

if (!propsPath || !outputPath) {
  throw new Error('Usage: node render-video.mjs <props.json> <output.mp4>')
}

let inputProps
if (propsPath === '--sample') {
  const { sampleStoryboard } = await import('./src/video/sampleStoryboard.js')
  inputProps = { storyboard: sampleStoryboard, musicUrl: null, sfxUrl: null }
} else {
  inputProps = JSON.parse(await readFile(propsPath, 'utf8'))
}
const entryPoint = path.join(projectRoot, 'src', 'video', 'index.jsx')
const serveUrl = await bundle({ entryPoint, publicDir: path.join(projectRoot, 'public'), logLevel: 'error' })
const composition = await selectComposition({
  serveUrl,
  id: 'AIReelVideo',
  inputProps,
  logLevel: 'error',
})

let reportedProgress = -1
await renderMedia({
  composition,
  serveUrl,
  inputProps,
  codec: 'h264',
  crf: 18,
  x264Preset: 'medium',
  outputLocation: path.resolve(outputPath),
  enforceAudioTrack: true,
  overwrite: true,
  concurrency: 4,
  logLevel: 'error',
  onProgress: ({ progress }) => {
    const percentage = Math.floor(progress * 100)
    if (percentage !== reportedProgress) {
      reportedProgress = percentage
      process.stdout.write(`PROGRESS:${progress}\n`)
    }
  },
})

process.stdout.write('Render complete.\n')
