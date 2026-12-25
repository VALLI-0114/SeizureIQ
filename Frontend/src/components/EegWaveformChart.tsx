"use client";

import React from "react";
import { STANDARD_18_CHANNELS } from "@/lib/mockData";

interface EegWaveformChartProps {
  channelsData: number[][];
  isSeizure?: boolean;
  heightPerChannel?: number;
}

export function EegWaveformChart({
  channelsData,
  isSeizure = false,
  heightPerChannel = 42,
}: EegWaveformChartProps) {
  const displayChannels = channelsData.slice(0, 6);
  const width = 720;
  const totalHeight = Math.max(displayChannels.length * heightPerChannel, 120);
  const strokeColor = isSeizure ? "#e11d48" : "#1b67f5";

  return (
    <div className="w-full overflow-x-auto rounded-xl border border-slate-200 bg-slate-950 p-3">
      <div className="flex items-center justify-between text-xs text-slate-400 mb-2 px-1">
        <span>EEG Channel Preview ({displayChannels.length} of 18 channels shown)</span>
        <span>256 Hz · 5s Window</span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${totalHeight}`}
        className="w-full h-auto min-w-[480px]"
        role="img"
        aria-label="EEG multi-channel waveform"
      >
        {displayChannels.map((samples, idx) => {
          const slice = samples.slice(0, 160);
          const midY = idx * heightPerChannel + heightPerChannel / 2;
          const maxAbs = Math.max(
            0.5,
            ...slice.map((v) => Math.abs(v))
          );
          const scaleY = (heightPerChannel * 0.36) / maxAbs;
          const points = slice
            .map((val, i) => {
              const x = 68 + (i / Math.max(1, slice.length - 1)) * (width - 80);
              const y = midY - val * scaleY;
              return `${x.toFixed(1)},${y.toFixed(1)}`;
            })
            .join(" ");

          return (
            <g key={idx}>
              <line
                x1={68}
                y1={midY}
                x2={width - 12}
                y2={midY}
                stroke="#1e293b"
                strokeDasharray="3 3"
                strokeWidth="1"
              />
              <text
                x={6}
                y={midY + 4}
                fill="#94a3b8"
                fontSize="11"
                fontFamily="monospace"
              >
                {STANDARD_18_CHANNELS[idx] || `CH-${idx + 1}`}
              </text>
              <polyline
                fill="none"
                stroke={strokeColor}
                strokeWidth="1.6"
                points={points}
              />
            </g>
          );
        })}
      </svg>
    </div>
  );
}
