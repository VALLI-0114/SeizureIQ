"use client";

import React, { useState } from "react";
import { MapPin, Navigation, ShieldCheck, AlertTriangle } from "lucide-react";
import { useSeizureIQ } from "@/context/SeizureIQContext";
import { StatusBadge } from "./StatusBadge";

export function LocationSharingCard() {
  const { location, setLocationState, toggleLocationSharing, addNotification } =
    useSeizureIQ();
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const requestLiveLocation = () => {
    setErrorMsg(null);
    if (typeof window === "undefined" || !("geolocation" in navigator)) {
      setErrorMsg("Geolocation API is not supported by this browser.");
      return;
    }
    setLoading(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLoading(false);
        const nextLoc = {
          latitude: Number(pos.coords.latitude.toFixed(5)),
          longitude: Number(pos.coords.longitude.toFixed(5)),
          accuracyMeters: Math.round(pos.coords.accuracy),
          timestamp: new Date().toLocaleString(),
          sharingEnabled: true,
          addressLabel: "Live GPS Coordinates (Permission Granted)",
        };
        setLocationState(nextLoc);
        addNotification({
          title: "Location Permission Granted",
          body: `Live coordinates (${nextLoc.latitude}, ${nextLoc.longitude}) shared with caregiver.`,
          category: "location",
          severity: "info",
          channel: "In-App",
        });
      },
      (err) => {
        setLoading(false);
        setErrorMsg(
          err.message ||
            "Location permission denied. Enable location access in your browser."
        );
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const triggerSosBroadcast = () => {
    addNotification({
      title: "SOS Location Broadcast Sent",
      body: `Emergency location (${location.latitude}, ${location.longitude}) dispatched to caregiver & neurologist.`,
      category: "location",
      severity: "critical",
      channel: "Caregiver SMS",
    });
  };

  return (
    <div className="card-surface p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-brand-50 text-brand-600">
            <MapPin className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-semibold text-slate-900">
              Patient Location Sharing
            </h3>
            <p className="text-xs text-slate-500">
              Permission-gated GPS sharing for caregiver safety
            </p>
          </div>
        </div>
        <StatusBadge
          label={location.sharingEnabled ? "Sharing Active" : "Sharing Paused"}
          variant={location.sharingEnabled ? "success" : "neutral"}
        />
      </div>

      <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-3.5 text-sm space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-slate-500">Coordinates:</span>
          <span className="font-mono font-medium text-slate-900">
            {location.latitude}, {location.longitude}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-slate-500">Accuracy:</span>
          <span className="text-slate-800">±{location.accuracyMeters} m</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-slate-500">Last Updated:</span>
          <span className="text-slate-800">{location.timestamp}</span>
        </div>
        {location.addressLabel && (
          <p className="text-xs text-slate-500 pt-1">{location.addressLabel}</p>
        )}
      </div>

      {errorMsg && (
        <div className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-800">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <button
          onClick={requestLiveLocation}
          disabled={loading}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-brand-600 text-white text-sm font-medium hover:bg-brand-700 transition disabled:opacity-60"
        >
          <Navigation className="w-4 h-4" />
          {loading ? "Requesting GPS..." : "Grant & Update Location"}
        </button>

        <button
          onClick={toggleLocationSharing}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-medium hover:bg-slate-50 transition"
        >
          <ShieldCheck className="w-4 h-4" />
          {location.sharingEnabled ? "Pause Sharing" : "Enable Sharing"}
        </button>

        <button
          onClick={triggerSosBroadcast}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-rose-600 text-white text-sm font-medium hover:bg-rose-700 transition ml-auto"
        >
          SOS Broadcast
        </button>
      </div>
    </div>
  );
}
