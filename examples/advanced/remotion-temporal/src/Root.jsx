import {AbsoluteFill, Composition, Freeze, useCurrentFrame, useVideoConfig} from 'remotion';
import {CameraMotionBlur, HtmlInCanvasMotionBlur} from '@remotion/motion-blur';

const FPS = 24;
const SUBFRAMES = 16;
const SHUTTER_ANGLE = 180;
const SAMPLES = 10;
const PX_PER_SECOND = 1152; // 48 px per frame at 24 fps

// Position depends on time in seconds, so the composition can be rendered at any frame rate.
const Bar = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const x = 40 + (PX_PER_SECOND * frame) / fps;
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 0, top: 80, width: 16, height: 200,
        background: '#ffd640', transform: `translateX(${x}px)`}} />
    </AbsoluteFill>
  );
};

const Stage = ({children}) => (
  <AbsoluteFill style={{backgroundColor: '#000'}}>{children}</AbsoluteFill>
);

const Sharp = () => <Stage><Bar /></Stage>;

const CameraBlur = () => (
  <Stage>
    <CameraMotionBlur shutterAngle={SHUTTER_ANGLE} samples={SAMPLES}>
      <Bar />
    </CameraMotionBlur>
  </Stage>
);

// CameraMotionBlur 4.0.551 samples frame + 1 - s * i / samples for i = 1..samples, where
// s = shutterAngle / 360. Shifting the timeline centres the window on the current frame.
const Shifted = ({children}) => {
  const frame = useCurrentFrame();
  const s = SHUTTER_ANGLE / 360;
  const centreOffset = 1 - (s * (SAMPLES + 1)) / (2 * SAMPLES);
  return <Freeze frame={frame - centreOffset}>{children}</Freeze>;
};

const CameraBlurShifted = () => (
  <Stage>
    <Shifted>
      <CameraMotionBlur shutterAngle={SHUTTER_ANGLE} samples={SAMPLES}>
        <Bar />
      </CameraMotionBlur>
    </Shifted>
  </Stage>
);

// Centred on the current frame by itself. Needs a Chrome with HTML-in-canvas when previewing.
// 24 samples: one per pixel of the 24 px streak (the component accepts up to 64).
const CanvasBlur = () => {
  const {width, height} = useVideoConfig();
  return (
    <Stage>
      <HtmlInCanvasMotionBlur width={width} height={height} shutterAngle={SHUTTER_ANGLE} samples={24}>
        <Bar />
      </HtmlInCanvasMotionBlur>
    </Stage>
  );
};

const size = {width: 640, height: 360};

export const Root = () => (
  <>
    <Composition id="Sharp" component={Sharp} fps={FPS} durationInFrames={24} {...size} />
    <Composition id="CameraBlur" component={CameraBlur} fps={FPS} durationInFrames={24} {...size} />
    <Composition id="CameraBlurShifted" component={CameraBlurShifted} fps={FPS} durationInFrames={24} {...size} />
    <Composition id="CanvasBlur" component={CanvasBlur} fps={FPS} durationInFrames={24} {...size} />
    <Composition id="Oversampled" component={Sharp} fps={FPS * SUBFRAMES} durationInFrames={24 * SUBFRAMES} {...size} />
  </>
);
