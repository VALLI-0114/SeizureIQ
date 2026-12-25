"use client";

import React from "react";

export function SeizureRiskGauge({
  probability,
  threshold = 0.5,
}: {
  probability: number;
  threshold?: number;
}) {
  const pct = Math.round(probability * 1000) / 10;
  const isHigh = probability >= threshold;
  const barColor = isHigh
    ? "bg-rose-600"
    : probability >= 0.35
    ? "bg-amber-500"
    : "bg-emerald-500";

  return (
    <div className="space-y-2">
      <div className="flex items-end justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wider">
            Seizure Probability
          </p>
          <p
            className={`text-3xl font-bold ${
              isHigh ? "text-rose-600" : "text-emerald-600"
            }`}
          >
            {pct}%
          </p>
        </div>
        <span className="text-xs text-slate-500">
          Model Threshold: {(threshold * 100).toFixed(0)}%
        </span>
      </div>
      <div className="relative h-3 w-full rounded-full bg-slate-100 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor}`}
          style={{ width: `${Math.min(100, Math.max(2, pct))}%` }}
        />
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-slate-900/60"
          style={{ left: `${threshold * 100}%` }}
          title={`Threshold ${threshold}`}
        />
      </div>
    </div>
  );
}
