import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  Easing,
} from "remotion";

export const Microchip = () => {
  const frame = useCurrentFrame();

  const entrance = interpolate(frame, [0, 25], [0, 1], {
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.back(1.4)),
  });

  const float = Math.sin(frame / 12) * 10;
  const glow = 0.5 + Math.sin(frame / 8) * 0.25;

  return (
    <AbsoluteFill
      style={{
        justifyContent: "center",
        alignItems: "center",
        transform: `translateY(${float}px) scale(${entrance})`,
      }}
    >
      <svg
        width="650"
        height="650"
        viewBox="0 0 650 650"
        style={{ overflow: "visible" }}
      >
        <defs>
          <linearGradient id="chipTop" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#D9AD55" />
            <stop offset="100%" stopColor="#A76B28" />
          </linearGradient>

          <linearGradient id="chipSide" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#77502D" />
            <stop offset="100%" stopColor="#392B25" />
          </linearGradient>

          <radialGradient id="chipGlow">
            <stop offset="0%" stopColor="#FFF2A8" />
            <stop offset="100%" stopColor="#E6A832" />
          </radialGradient>
        </defs>

        {/* Shadow */}
        <ellipse
          cx="325"
          cy="500"
          rx="190"
          ry="45"
          fill="#57452F"
          opacity="0.2"
        />

        {/* Chip bottom side */}
        <path
          d="M140 245 L325 150 L510 245 L325 340 Z"
          fill="#49382C"
        />

        {/* Chip front side */}
        <path
          d="M140 245 L325 340 L325 400 L140 305 Z"
          fill="url(#chipSide)"
        />

        {/* Chip right side */}
        <path
          d="M325 340 L510 245 L510 305 L325 400 Z"
          fill="#5B3D27"
        />

        {/* Chip top */}
        <path
          d="M140 245 L325 150 L510 245 L325 340 Z"
          fill="url(#chipTop)"
          stroke="#684522"
          strokeWidth="5"
        />

        {/* Inner chip */}
        <path
          d="M205 245 L325 184 L445 245 L325 306 Z"
          fill="#272D2A"
          stroke="#F3C66C"
          strokeWidth="5"
        />

        {/* Glowing centre */}
        <path
          d="M260 245 L325 212 L390 245 L325 278 Z"
          fill="url(#chipGlow)"
          opacity={glow + 0.2}
        />

        {/* Circuit traces */}
        {[0, 1, 2, 3].map((i) => (
          <g key={i} stroke="#FFE09A" strokeWidth="4" fill="none">
            <path d={`M${240 + i * 12} 225 L${220 + i * 12} ${210 - i * 5}`} />
            <path d={`M${410 - i * 12} 260 L${430 - i * 12} ${275 + i * 5}`} />
          </g>
        ))}

        {/* Golden pins */}
        {Array.from({ length: 7 }).map((_, i) => (
          <g key={i} fill="#C58A32">
            <path
              d={`M${150 + i * 25} ${305 - i * 13} l-8 5 l0 35 l8 -5 Z`}
            />
            <path
              d={`M${500 - i * 25} ${305 - i * 13} l8 5 l0 35 l-8 -5 Z`}
            />
          </g>
        ))}

        {/* Label */}
        <text
          x="325"
          y="455"
          textAnchor="middle"
          fontSize="25"
          fontWeight="bold"
          fill="#453728"
        >
          SILICON PROCESSOR
        </text>
      </svg>
    </AbsoluteFill>
  );
};
