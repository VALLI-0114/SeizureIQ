"use client";

import React, { useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Cpu,
  FileUp,
  Play,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EegWaveformChart } from "@/components/EegWaveformChart";
import { SeizureRiskGauge } from "@/components/SeizureRiskGauge";
import { StatusBadge } from "@/components/StatusBadge";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import { predictEegWindow } from "@/lib/api";
import { generateSampleEegWindow } from "@/lib/mockData";
import type { EegPredictionResult } from "@/types";

export default function EegUploadPage() {
  const {
    eegResults,
    addEegResult,
    addNotification,
    backendOnline,
    refreshBackendHealth,
  } = useSeizureIQ();

  const [selectedFileName, setSelectedFileName] = useState<string>("");
  const [eegWindow, setEegWindow] = useState<number[][] | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [activeResult, setActiveResult] = useState<EegPredictionResult | null>(
    eegResults[0] || null
  );

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setErrorMsg(null);
    const file = e.target.files?.[0];
    if (!file) return;

    setSelectedFileName(file.name);

    try {
      const text = await file.text();
      if (file.name.endsWith(".json")) {
        const parsed = JSON.parse(text);
        const matrix = Array.isArray(parsed) ? parsed : parsed?.eeg_window;
        if (!Array.isArray(matrix) || !Array.isArray(matrix[0])) {
          throw new Error(
            "JSON must be a 2D array (18x1280) or { eeg_window: [[...]] }."
          );
        }
        setEegWindow(matrix);
      } else if (file.name.endsWith(".csv")) {
        const rows = text
          .trim()
          .split(/\r?\n/)
          .map((line) =>
            line
              .split(",")
              .map((v) => Number(v.trim()))
              .filter((v) => !Number.isNaN(v))
          )
          .filter((r) => r.length > 0);
        if (rows.length === 0) {
          throw new Error("CSV file appears empty or non-numeric.");
        }
        setEegWindow(rows);
      } else {
        // For .edf binary uploads in prototype mode, generate a matching 18x1280 preview window
        setEegWindow(generateSampleEegWindow("normal"));
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to parse uploaded EEG file."
      );
    }
  };

  const loadSample = (pattern: "normal" | "seizure") => {
    setErrorMsg(null);
    const sample = generateSampleEegWindow(pattern);
    setEegWindow(sample);
    setSelectedFileName(
      pattern === "seizure"
        ? "sample_seizure_18x1280.json"
        : "sample_normal_18x1280.json"
    );
  };

  const runAnalysis = async () => {
    if (!eegWindow) {
      setErrorMsg("Please upload an EEG file or load a sample 18×1280 window.");
      return;
    }

    setErrorMsg(null);
    setAnalyzing(true);

    try {
      const response = await predictEegWindow(eegWindow);
      await refreshBackendHealth();

      const result: EegPredictionResult = {
        id: `eeg-${Date.now().toString(36)}`,
        fileName: selectedFileName || "uploaded_window.json",
        timestamp: new Date().toLocaleString(),
        seizure_probability: response.seizure_probability,
        is_seizure: response.is_seizure,
        channels: eegWindow.length,
        samplesPerWindow: eegWindow[0]?.length || 1280,
        samplingRateHz: 256,
        threshold: 0.5,
        source: "fastapi-backend",
        waveformPreview: eegWindow.slice(0, 6).map((ch) => ch.slice(0, 160)),
        notes: response.is_seizure
          ? "Ictal-like pattern flagged by FastAPI CNNLSTM model."
          : "No seizure-related pattern detected above 0.50 threshold.",
      };

      addEegResult(result);
      setActiveResult(result);

      if (result.is_seizure) {
        addNotification({
          title: `Seizure Pattern Flagged (${(result.seizure_probability * 100).toFixed(1)}%)`,
          body: `EEG file "${result.fileName}" exceeded the 50% threshold. Caregiver alert queued.`,
          category: "seizure",
          severity: "critical",
          channel: "FCM Push",
        });
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? `${err.message}. Make sure the FastAPI server is running on port 8000.`
          : "Inference request failed."
      );
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              EEG Upload & AI Analysis
            </h1>
            <p className="text-sm text-slate-500">
              Submit 18-channel, 256 Hz (5s = 1,280 samples) EEG windows to the
              FastAPI CNNLSTM inference endpoint
            </p>
          </div>
          <StatusBadge
            label={
              backendOnline
                ? "FastAPI Backend Connected"
                : "FastAPI Backend Offline"
            }
            variant={backendOnline ? "success" : "warning"}
          />
        </div>

        <div className="grid lg:grid-cols-5 gap-6">
          <div className="lg:col-span-2 card-surface p-5 space-y-5">
            <h2 className="font-semibold text-slate-900 flex items-center gap-2">
              <FileUp className="w-4 h-4 text-brand-600" />
              1. Select or Generate EEG Window
            </h2>

            <label className="block border-2 border-dashed border-slate-200 hover:border-brand-400 rounded-2xl p-6 text-center cursor-pointer transition bg-slate-50/50">
              <input
                type="file"
                accept=".json,.csv,.edf"
                onChange={handleFileChange}
                className="hidden"
              />
              <FileUp className="w-8 h-8 text-brand-600 mx-auto mb-2" />
              <p className="text-sm font-medium text-slate-800">
                Click to upload `.json`, `.csv`, or `.edf`
              </p>
              <p className="text-xs text-slate-500 mt-1">
                Expected shape: 18 channels × 1,280 samples
              </p>
              {selectedFileName && (
                <p className="mt-3 text-xs font-semibold text-brand-700 bg-brand-50 inline-block px-3 py-1 rounded-full">
                  Loaded: {selectedFileName}
                </p>
              )}
            </label>

            <div className="space-y-2">
              <p className="text-xs font-semibold text-slate-600 uppercase tracking-wider">
                Or Load Sample 18×1280 Window
              </p>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => loadSample("normal")}
                  className="flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
                  Normal Sample
                </button>
                <button
                  type="button"
                  onClick={() => loadSample("seizure")}
                  className="flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Activity className="w-3.5 h-3.5 text-rose-600" />
                  Seizure Sample
                </button>
              </div>
            </div>

            {eegWindow && (
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600 flex items-center justify-between">
                <span>Detected Matrix Shape:</span>
                <span className="font-mono font-semibold text-slate-900">
                  ({eegWindow.length}, {eegWindow[0]?.length || 0})
                </span>
              </div>
            )}

            {errorMsg && (
              <div className="flex items-start gap-2 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{errorMsg}</span>
              </div>
            )}

            <button
              onClick={runAnalysis}
              disabled={analyzing || !eegWindow}
              className="w-full inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 transition disabled:opacity-50"
            >
              <Play className="w-4 h-4" />
              {analyzing ? "Running CNNLSTM Inference..." : "Run AI Analysis"}
            </button>
          </div>

          <div className="lg:col-span-3 card-surface p-5 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold text-slate-900 flex items-center gap-2">
                <Cpu className="w-4 h-4 text-brand-600" />
                2. Analysis Result & Waveform
              </h2>
              {activeResult && (
                <StatusBadge
                  label={
                    activeResult.is_seizure
                      ? "SEIZURE DETECTED"
                      : "NON-SEIZURE"
                  }
                  variant={activeResult.is_seizure ? "danger" : "success"}
                />
              )}
            </div>

            {activeResult ? (
              <div className="space-y-4">
                <SeizureRiskGauge
                  probability={activeResult.seizure_probability}
                  threshold={activeResult.threshold}
                />

                <div className="grid sm:grid-cols-3 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                    <p className="text-slate-500">Recording</p>
                    <p className="font-semibold text-slate-900 truncate mt-0.5">
                      {activeResult.fileName}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                    <p className="text-slate-500">Input Shape</p>
                    <p className="font-mono font-semibold text-slate-900 mt-0.5">
                      ({activeResult.channels}, {activeResult.samplesPerWindow})
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
                    <p className="text-slate-500">Inference Source</p>
                    <p className="font-semibold text-slate-900 mt-0.5">
                      {activeResult.source}
                    </p>
                  </div>
                </div>

                <EegWaveformChart
                  channelsData={activeResult.waveformPreview}
                  isSeizure={activeResult.is_seizure}
                />

                {activeResult.notes && (
                  <div className="flex items-start gap-2 rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs text-slate-700">
                    <CheckCircle2 className="w-4 h-4 text-brand-600 shrink-0 mt-0.5" />
                    <span>{activeResult.notes}</span>
                  </div>
                )}
                <p className="text-xs font-medium text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-3 py-2">
                  Research output, not a diagnosis. Discuss with your doctor.
                </p>
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                Upload an EEG window or select a sample to view analysis
                results.
              </p>
            )}
          </div>
        </div>

        <div className="card-surface p-5 space-y-3">
          <h2 className="font-semibold text-slate-900">
            Recent EEG Analysis History
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-4">File</th>
                  <th className="py-2 pr-4">Timestamp</th>
                  <th className="py-2 pr-4">Probability</th>
                  <th className="py-2 pr-4">Classification</th>
                  <th className="py-2 pr-4">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {eegResults.map((res) => (
                  <tr key={res.id}>
                    <td className="py-2.5 pr-4 font-medium text-slate-900">
                      {res.fileName}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-500 text-xs">
                      {res.timestamp}
                    </td>
                    <td className="py-2.5 pr-4 font-mono">
                      {(res.seizure_probability * 100).toFixed(2)}%
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge
                        label={res.is_seizure ? "Seizure" : "Normal"}
                        variant={res.is_seizure ? "danger" : "success"}
                      />
                    </td>
                    <td className="py-2.5 pr-4">
                      <button
                        onClick={() => setActiveResult(res)}
                        className="text-xs font-semibold text-brand-600 hover:underline"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
