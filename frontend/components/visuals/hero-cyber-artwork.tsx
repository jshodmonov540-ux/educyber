import React from "react";

export function HeroCyberArtwork() {
  return (
    <div className="relative w-full max-w-[460px] mx-auto lg:mx-0 select-none">
      <svg
        viewBox="0 0 520 420"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="w-full h-auto drop-shadow-2xl"
        role="img"
        aria-label="Personal Cyber Academy Cybersecurity Network Illustration"
      >
        <defs>
          <linearGradient id="heroCardBg" x1="40" y1="30" x2="480" y2="390" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#111C33" />
            <stop offset="100%" stopColor="#151530" />
          </linearGradient>
          <linearGradient id="shieldGrad" x1="260" y1="92" x2="260" y2="310" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#00E5FF" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#8B5CF6" stopOpacity="0.18" />
          </linearGradient>
          <linearGradient id="edgeCyan" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#00E5FF" />
            <stop offset="100%" stopColor="#8B5CF6" />
          </linearGradient>
          <radialGradient id="ambientCyan" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(260 205) rotate(90) scale(165 185)">
            <stop offset="0%" stopColor="#00E5FF" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#00E5FF" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Base Isometric Frame */}
        <rect x="24" y="24" width="472" height="372" rx="28" fill="url(#heroCardBg)" stroke="rgba(255,255,255,0.09)" strokeWidth="1.5" />
        <rect x="24" y="24" width="472" height="372" rx="28" fill="url(#ambientCyan)" />

        {/* Network Topology Grid Lines */}
        <g stroke="#94A3B8" strokeOpacity="0.12" strokeWidth="1.2">
          <path d="M60 110 H460 M60 210 H460 M60 310 H460" />
          <path d="M120 50 V370 M260 50 V370 M400 50 V370" />
        </g>

        {/* Encrypted Network Links */}
        <g stroke="url(#edgeCyan)" strokeWidth="2" strokeOpacity="0.55" strokeDasharray="6 5">
          <path d="M112 128 L205 182" />
          <path d="M408 128 L315 182" />
          <path d="M112 292 L205 244" />
          <path d="M408 292 L315 244" />
        </g>

        {/* Server Node Top-Left */}
        <g transform="translate(64, 88)">
          <rect width="74" height="58" rx="12" fill="#0B1220" stroke="#00E5FF" strokeOpacity="0.5" strokeWidth="1.5" />
          <rect x="12" y="14" width="50" height="8" rx="4" fill="#00E5FF" fillOpacity="0.25" />
          <rect x="12" y="30" width="36" height="8" rx="4" fill="#8B5CF6" fillOpacity="0.35" />
          <circle cx="56" cy="34" r="3.5" fill="#22C55E" />
        </g>

        {/* Terminal Node Top-Right */}
        <g transform="translate(382, 88)">
          <rect width="74" height="58" rx="12" fill="#0B1220" stroke="#8B5CF6" strokeOpacity="0.5" strokeWidth="1.5" />
          <path d="M16 24 L26 31 L16 38" stroke="#00E5FF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M32 38 H54" stroke="#8B5CF6" strokeWidth="2.5" strokeLinecap="round" />
        </g>

        {/* Cloud / Firewall Node Bottom-Left */}
        <g transform="translate(64, 274)">
          <rect width="74" height="58" rx="12" fill="#0B1220" stroke="#22C55E" strokeOpacity="0.45" strokeWidth="1.5" />
          <path d="M24 38 H50 C55 38 58 34 58 29 C58 25 55 21 50 20 C48 14 42 10 35 10 C27 10 21 16 20 23 C16 24 14 27 14 31 C14 35 18 38 24 38 Z" fill="#22C55E" fillOpacity="0.18" stroke="#22C55E" strokeWidth="1.8" />
        </g>

        {/* Telemetry Node Bottom-Right */}
        <g transform="translate(382, 274)">
          <rect width="74" height="58" rx="12" fill="#0B1220" stroke="#00E5FF" strokeOpacity="0.45" strokeWidth="1.5" />
          <path d="M14 40 L26 28 L36 34 L50 18 L60 24" stroke="#00E5FF" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        </g>

        {/* Central 3D Cyber Shield */}
        <g>
          <path
            d="M260 88 L352 126 V202 C352 262 312 302 260 322 C208 302 168 262 168 202 V126 L260 88 Z"
            fill="url(#shieldGrad)"
            stroke="url(#edgeCyan)"
            strokeWidth="3"
          />
          <path
            d="M260 110 L332 140 V200 C332 248 300 280 260 298 C220 280 188 248 188 200 V140 L260 110 Z"
            fill="#0B1220"
            fillOpacity="0.78"
            stroke="rgba(255,255,255,0.12)"
            strokeWidth="1.2"
          />
          {/* Lock Icon inside Shield */}
          <rect x="234" y="192" width="52" height="42" rx="10" fill="#111C33" stroke="#00E5FF" strokeWidth="2.5" />
          <path d="M244 192 V178 C244 169 251 162 260 162 C269 162 276 169 276 178 V192" stroke="#8B5CF6" strokeWidth="3" strokeLinecap="round" />
          <circle cx="260" cy="213" r="5" fill="#00E5FF" />
        </g>
      </svg>
    </div>
  );
}
