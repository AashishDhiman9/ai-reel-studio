import { Composition } from 'remotion'
import { MicrochipVideo } from './MicrochipVideo.jsx'
import { sampleStoryboard } from './sampleStoryboard.js'
import { compositionMetadata } from './compositionMetadata.js'

export const RemotionRoot = () => (
  <>
    <Composition
      id="AIReelVideo"
      component={MicrochipVideo}
      durationInFrames={45 * 30}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{ storyboard: sampleStoryboard, musicUrl: null, sfxUrl: null, blenderVideoUrl: null, renderQuality: 'final' }}
      calculateMetadata={compositionMetadata}
    />
  </>
)
