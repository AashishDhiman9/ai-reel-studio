import { AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion'
import { Microchip } from './Microchip.jsx'

const ink = '#292d28'
const muted = '#767467'
const gold = '#d9a83f'
const glow = '#f7d779'
const green = '#71836a'

const line = (x1, y1, x2, y2, key, opacity = 0.9) => (
  <line key={key} x1={x1} y1={y1} x2={x2} y2={y2} stroke={gold} strokeWidth="4" strokeLinecap="round" opacity={opacity} />
)

function Particles({ count = 24, frame }) {
  return (
    <g>
      {Array.from({ length: count }, (_, index) => {
        const x = 95 + ((index * 137) % 570)
        const y = 92 + ((index * 83) % 470)
        const drift = Math.sin(frame / 18 + index * 2.1) * 10
        const alpha = 0.25 + ((index % 4) * 0.12)
        return <circle key={index} cx={x + drift} cy={y} r={index % 3 === 0 ? 4 : 2.5} fill={glow} opacity={alpha} />
      })}
    </g>
  )
}

function SandVisual({ frame }) {
  const drift = interpolate(frame, [0, 42], [70, 0], { extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) })
  const pulse = 0.88 + Math.sin(frame / 9) * 0.05
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <defs>
        <radialGradient id="sand-gradient" cx="34%" cy="28%">
          <stop stopColor="#fff0bc" />
          <stop offset=".58" stopColor="#d7aa59" />
          <stop offset="1" stopColor="#94692e" />
        </radialGradient>
      </defs>
      <ellipse cx="380" cy="520" rx="194" ry="32" fill="#4a4538" opacity=".12" />
      <g transform={`translate(${drift}, ${-drift * 0.24}) scale(${pulse})`}>
        <path d="M280 352 Q291 250 378 238 Q451 248 480 343 Q455 420 365 425 Q298 407 280 352Z" fill="url(#sand-gradient)" stroke="#9f773a" strokeWidth="5" />
        <path d="M310 340 Q360 295 431 322" fill="none" stroke="#fff1bc" strokeWidth="9" opacity=".52" strokeLinecap="round" />
        <circle cx="339" cy="370" r="8" fill="#a47837" opacity=".48" />
        <circle cx="409" cy="365" r="5" fill="#fff1bd" opacity=".64" />
        <circle cx="371" cy="397" r="4" fill="#9e7336" opacity=".54" />
      </g>
      <Particles frame={frame} count={28} />
      <text x="380" y="566" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">ONE GRAIN · A WORLD OF POTENTIAL</text>
    </svg>
  )
}

function LatticeVisual({ frame }) {
  const tilt = Math.sin(frame / 36) * 8
  const points = []
  const edges = []
  for (let row = 0; row < 5; row += 1) {
    for (let col = 0; col < 5; col += 1) {
      const x = 210 + col * 82 + row * 15
      const y = 175 + row * 74 - col * 8
      points.push({ x, y, key: `${row}-${col}` })
      if (col < 4) edges.push(line(x, y, x + 82, y - 8, `h-${row}-${col}`, 0.46))
      if (row < 4) edges.push(line(x, y, x + 15, y + 74, `v-${row}-${col}`, 0.48))
      if (row < 4 && col < 4) edges.push(line(x, y, x + 97, y + 66, `d-${row}-${col}`, 0.22))
    }
  }
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <ellipse cx="380" cy="520" rx="250" ry="34" fill="#4a4538" opacity=".12" />
      <g transform={`rotate(${tilt} 380 335)`}>
        <path d="M186 320 L376 210 L570 321 L376 438 Z" fill="#e7ddc8" stroke="#c8b99a" strokeWidth="3" />
        {edges}
        {points.map((point, index) => <g key={point.key}>
          <circle cx={point.x} cy={point.y} r="13" fill={index % 4 === 0 ? '#fff4ce' : '#c6d0b8'} stroke={green} strokeWidth="3" />
          <circle cx={point.x} cy={point.y} r="4" fill={gold} />
        </g>)}
      </g>
      <circle cx="380" cy="320" r="188" fill="none" stroke={gold} strokeWidth="1.5" strokeDasharray="4 12" opacity=".45" />
      <text x="380" y="566" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">ORDERED AT THE ATOMIC SCALE</text>
    </svg>
  )
}

function WaferVisual({ frame }) {
  const rotate = Math.sin(frame / 45) * 7
  const rings = Array.from({ length: 7 }, (_, index) => (
    <ellipse key={index} cx="380" cy="340" rx={112 + index * 19} ry={68 + index * 12} fill="none" stroke={index % 2 ? '#b88b3e' : '#f2d88f'} strokeWidth="2" opacity={0.24 + index * 0.045} />
  ))
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <defs>
        <linearGradient id="wafer-gradient" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#f6e7bf" />
          <stop offset=".48" stopColor="#b8b49e" />
          <stop offset="1" stopColor="#8b987d" />
        </linearGradient>
      </defs>
      <ellipse cx="380" cy="479" rx="252" ry="39" fill="#4a4538" opacity=".16" />
      <g transform={`rotate(${rotate} 380 333)`}>
        <ellipse cx="380" cy="358" rx="249" ry="164" fill="#788270" opacity=".8" />
        <ellipse cx="380" cy="337" rx="249" ry="164" fill="url(#wafer-gradient)" stroke="#fff3ce" strokeWidth="7" />
        {rings}
        {Array.from({ length: 12 }, (_, index) => <path key={index} d={`M${172 + index * 34} 235 L${188 + index * 30} 435`} stroke="#f2d88f" strokeWidth="2" opacity=".42" />)}
        <path d="M168 279 Q376 185 593 275" fill="none" stroke="#fff8df" strokeWidth="8" opacity=".42" />
      </g>
      <text x="380" y="566" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">A WAFER, PATTERNED WITH PURPOSE</text>
    </svg>
  )
}

function TransistorVisual({ frame }) {
  const pulse = interpolate((frame % 75), [0, 36, 75], [0.12, 1, 0.12])
  const gate = interpolate((frame % 75), [0, 25, 40, 75], [1, 1, 0.35, 0.35])
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <ellipse cx="380" cy="498" rx="248" ry="35" fill="#4a4538" opacity=".12" />
      <path d="M148 393 L610 393 L568 473 L190 473Z" fill="#d8cbb1" stroke="#8b826f" strokeWidth="4" />
      <path d="M212 343 L310 343 L310 391 L212 391Z" fill="#829078" stroke="#52614f" strokeWidth="4" />
      <path d="M450 343 L548 343 L548 391 L450 391Z" fill="#829078" stroke="#52614f" strokeWidth="4" />
      <path d="M306 314 L454 314 L454 395 L306 395Z" fill="#343b35" stroke="#d7a840" strokeWidth="5" />
      <rect x="332" y="239" width="96" height="77" rx="12" fill="#d9a83f" stroke="#80612d" strokeWidth="5" />
      <rect x="344" y="251" width="72" height="53" rx="7" fill="#f8e4a7" opacity={gate} />
      <path d="M249 366 C296 365 305 365 330 365" stroke={glow} strokeWidth="8" fill="none" strokeLinecap="round" opacity={pulse} />
      <path d="M430 365 C466 365 475 365 510 365" stroke={glow} strokeWidth="8" fill="none" strokeLinecap="round" opacity={pulse} />
      <path d="M380 206 L380 238" stroke={gold} strokeWidth="8" strokeLinecap="round" />
      <circle cx="249" cy="366" r="10" fill={glow} opacity={pulse} />
      <circle cx="510" cy="366" r="10" fill={glow} opacity={pulse} />
      <text x="261" y="331" fill={ink} fontSize="16" fontWeight="800" textAnchor="middle">SOURCE</text>
      <text x="500" y="331" fill={ink} fontSize="16" fontWeight="800" textAnchor="middle">DRAIN</text>
      <text x="380" y="191" fill={ink} fontSize="16" fontWeight="800" textAnchor="middle">GATE</text>
      <text x="380" y="546" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">A SWITCH CONTROLLED BY A SIGNAL</text>
    </svg>
  )
}

function BinaryVisual({ frame }) {
  const bits = ['0 1 1 0 1 0 0 1', '1 0 0 1 0 1 1 0', '0 1 0 1 1 0 1 1', '1 1 0 0 1 0 0 1', '0 0 1 1 0 1 0 0']
  const offset = Math.floor(frame / 9) % 8
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <defs>
        <linearGradient id="binary-panel" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#323a33" />
          <stop offset="1" stopColor="#1f2927" />
        </linearGradient>
      </defs>
      <rect x="107" y="157" width="546" height="350" rx="36" fill="url(#binary-panel)" stroke="#63745f" strokeWidth="4" />
      {bits.map((row, rowIndex) => <g key={rowIndex} transform={`translate(160 ${230 + rowIndex * 56})`}>
        {row.split(' ').map((bit, columnIndex) => {
          const active = (columnIndex + rowIndex * 2 + offset) % 4 === 0
          return <text key={columnIndex} x={columnIndex * 60} y="0" fill={active ? glow : '#a1aa94'} fontFamily="monospace" fontSize="31" fontWeight="800" opacity={active ? 1 : 0.46}>{bit}</text>
        })}
      </g>)}
      <path d="M146 457 H612" stroke={gold} strokeWidth="2" strokeDasharray="5 10" opacity=".55" />
      <text x="380" y="555" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">TWO STATES · MANY OPERATIONS</text>
    </svg>
  )
}

function CircuitVisual({ frame }) {
  const dash = 280 - ((frame * 3) % 280)
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <rect x="130" y="145" width="500" height="365" rx="45" fill="#58674f" stroke="#39483e" strokeWidth="7" />
      <rect x="275" y="230" width="210" height="175" rx="22" fill="#232c29" stroke="#d8ad55" strokeWidth="7" />
      <rect x="310" y="265" width="140" height="105" rx="12" fill="#3a4639" stroke="#b78436" strokeWidth="3" />
      <text x="380" y="327" textAnchor="middle" fill="#f7e4ae" fontSize="20" fontWeight="800" letterSpacing="2">PROCESS</text>
      <g fill="none" stroke="#e8bd5a" strokeWidth="6" strokeLinecap="round" strokeDasharray="280" strokeDashoffset={dash}>
        <path d="M275 277 H212 V195 H163" />
        <path d="M485 277 H550 V198 H603" />
        <path d="M275 356 H200 V438 H148" />
        <path d="M485 356 H558 V438 H615" />
        <path d="M380 230 V174 H380 V151" />
        <path d="M380 405 V468" />
      </g>
      {Array.from({ length: 16 }, (_, index) => <rect key={index} x={161 + index * 29} y={135} width="12" height="25" rx="3" fill="#e1c16c" />)}
      {Array.from({ length: 16 }, (_, index) => <rect key={index} x={161 + index * 29} y={498} width="12" height="25" rx="3" fill="#e1c16c" />)}
      <text x="380" y="568" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">SIGNALS FIND THEIR WAY</text>
    </svg>
  )
}

function NetworkVisual({ frame }) {
  const nodes = [
    [380, 186], [250, 275], [510, 275], [190, 414], [320, 455], [450, 455], [575, 414], [380, 330],
  ]
  const pulse = (frame % 90) / 90
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      {nodes.slice(1).map((point, index) => {
        const [x, y] = point
        const [centerX, centerY] = nodes[7]
        const passed = pulse > index / 7
        return <g key={index}>
          <line x1={centerX} y1={centerY} x2={x} y2={y} stroke={passed ? gold : '#aab09e'} strokeWidth="4" opacity={passed ? 0.9 : 0.45} />
          <circle cx={centerX + (x - centerX) * ((pulse + index / 7) % 1)} cy={centerY + (y - centerY) * ((pulse + index / 7) % 1)} r="7" fill={glow} />
        </g>
      })}
      {nodes.map(([x, y], index) => <g key={index}>
        <circle cx={x} cy={y} r={index === 7 ? 40 : 25} fill={index === 7 ? '#354137' : '#e5ddcb'} stroke={index === 7 ? gold : green} strokeWidth="5" />
        <circle cx={x} cy={y} r="7" fill={index === 7 ? glow : gold} />
      </g>)}
      <text x="380" y="558" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">CONNECTED PARTS · SHARED WORK</text>
    </svg>
  )
}

function EnergyVisual({ frame }) {
  const fill = interpolate((frame % 90), [0, 70], [12, 76], { extrapolateRight: 'clamp' })
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <path d="M315 163 H445 V198 H500 Q525 198 525 224 V449 Q525 478 498 478 H262 Q235 478 235 449 V224 Q235 198 260 198 H315Z" fill="#ebe1ce" stroke="#58674f" strokeWidth="8" />
      <path d="M315 163 H445 V198 H315Z" fill="#c4ae7a" stroke="#58674f" strokeWidth="6" />
      <rect x="270" y={445 - fill * 2.6} width="220" height={fill * 2.6} rx="8" fill="#b7c79e" opacity=".9" />
      <path d="M400 249 L352 336 H394 L365 425 L440 318 H397Z" fill={gold} stroke="#98733b" strokeWidth="4" />
      <path d="M165 344 H228 M532 344 H595" stroke={gold} strokeWidth="5" strokeLinecap="round" />
      <circle cx="154" cy="344" r="9" fill={glow} /><circle cx="607" cy="344" r="9" fill={glow} />
      <text x="380" y="555" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">INPUT BECOMES USEFUL WORK</text>
    </svg>
  )
}

function DeviceVisual({ frame }) {
  const lift = Math.sin(frame / 20) * 7
  return (
    <svg viewBox="0 0 760 650" className="visual-svg">
      <ellipse cx="383" cy="505" rx="207" ry="33" fill="#4a4538" opacity=".14" />
      <g transform={`translate(0 ${lift})`}>
        <path d="M220 312 L382 223 L545 314 L380 411Z" fill="#4f6653" stroke="#35463a" strokeWidth="5" />
        <path d="M220 312 L380 411 V458 L220 359Z" fill="#35483e" />
        <path d="M380 411 L545 314 V360 L380 458Z" fill="#2e3b34" />
        <path d="M273 311 L382 252 L492 313 L380 378Z" fill="#e0c078" stroke="#7b663b" strokeWidth="4" />
        <path d="M300 310 L382 265 L463 311 L380 358Z" fill="#282f2b" stroke="#f6dc92" strokeWidth="4" />
        <path d="M336 310 L382 285 L426 310 L380 335Z" fill={glow} />
        <path d="M205 274 Q380 161 560 270" fill="none" stroke="#e5b44a" strokeWidth="3" strokeDasharray="5 12" opacity=".7" />
        <circle cx="380" cy="217" r="13" fill={glow} opacity={0.5 + Math.sin(frame / 8) * 0.28} />
      </g>
      <rect x="260" y="136" width="122" height="208" rx="23" fill="#26312d" stroke="#d9b25b" strokeWidth="5" transform="rotate(-9 321 240)" />
      <rect x="273" y="154" width="96" height="164" rx="13" fill="#e9e2d1" transform="rotate(-9 321 240)" />
      <path d="M311 263 L326 225 H308 L339 191 L329 226 H347Z" fill="#d4a53c" />
      <text x="380" y="555" fill={muted} fontSize="18" fontWeight="700" textAnchor="middle" letterSpacing="5">A PROCESSOR AT WORK</text>
    </svg>
  )
}

function TransformationVisual({ frame }) {
  const sand = interpolate(frame, [0, 43, 52], [1, 1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  const lattice = interpolate(frame, [38, 53, 86, 98], [0, 1, 1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  const wafer = interpolate(frame, [83, 99, 128, 142], [0, 1, 1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  const chip = interpolate(frame, [128, 145, 180], [0, 1, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  const chipScale = interpolate(frame, [128, 180], [0.9, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
  return (
    <AbsoluteFill className="transformation-stack">
      <div className="transformation-layer" style={{ opacity: sand }}><SandVisual frame={frame} /></div>
      <div className="transformation-layer" style={{ opacity: lattice, transform: `scale(${0.88 + lattice * 0.12})` }}><LatticeVisual frame={frame} /></div>
      <div className="transformation-layer" style={{ opacity: wafer, transform: `scale(${0.84 + wafer * 0.16})` }}><WaferVisual frame={frame} /></div>
      <div className="transformation-layer" style={{ opacity: chip, transform: `scale(${chipScale})` }}><Microchip /></div>
    </AbsoluteFill>
  )
}

const VISUALS = {
  transformation: TransformationVisual,
  crystal: LatticeVisual,
  wafer: WaferVisual,
  transistor: TransistorVisual,
  binary: BinaryVisual,
  circuit: CircuitVisual,
  chip: Microchip,
  device: DeviceVisual,
  network: NetworkVisual,
  energy: EnergyVisual,
  image: CinematicImageFallback,
}

function CinematicImageFallback({ frame, visualStyle = '' }) {
  const horror = visualStyle.toLowerCase().includes('horror')
  const light = horror ? '#a63543' : '#d6aa68'
  const backdrop = horror ? '#111014' : '#202b31'
  const drift = Math.sin(frame / 30) * 16
  return (
    <svg viewBox="0 0 760 650" className="visual-svg" aria-hidden="true">
      <defs>
        <radialGradient id="image-fallback-glow"><stop stopColor={light} stopOpacity=".5" /><stop offset="1" stopColor={light} stopOpacity="0" /></radialGradient>
        <linearGradient id="image-fallback-ground" x1="0" y1="0" x2="0" y2="1"><stop stopColor={backdrop} /><stop offset="1" stopColor="#08090c" /></linearGradient>
      </defs>
      <rect width="760" height="650" fill="url(#image-fallback-ground)" />
      <circle cx="548" cy="222" r="176" fill="url(#image-fallback-glow)" />
      <circle cx="548" cy="222" r="57" fill={light} opacity=".76" />
      <path d="M0 451 Q156 340 288 434 T548 416 T760 387 V650 H0Z" fill="#141519" />
      <path d={`M0 ${510 + drift} Q170 ${446 + drift} 355 504 T760 485`} fill="none" stroke={light} strokeOpacity=".2" strokeWidth="8" />
      <path d="M0 570 Q180 524 380 570 T760 548" fill="none" stroke="#e3d5bf" strokeOpacity=".13" strokeWidth="5" />
      <Particles frame={frame} count={18} />
    </svg>
  )
}

export function SceneVisual({ type = 'circuit', visualStyle = '' }) {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const entrance = spring({ frame, fps, config: { damping: 18, stiffness: 75, mass: 0.85 } })
  const Visual = VISUALS[type] ?? CircuitVisual
  return (
    <div className="scene-visual" style={{ transform: `translateY(${interpolate(entrance, [0, 1], [38, 0])}px) scale(${interpolate(entrance, [0, 1], [0.92, 1])})` }}>
      <Visual frame={frame} visualStyle={visualStyle} />
      <div className="visual-orbit visual-orbit-one" />
      <div className="visual-orbit visual-orbit-two" />
    </div>
  )
}
