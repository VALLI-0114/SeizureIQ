"use client";

import { initializeApp, getApps, type FirebaseApp } from "firebase/app";
import { getMessaging, getToken, onMessage, isSupported } from "firebase/messaging";

export interface FcmRegistrationResult {
  supported: boolean;
  permission: NotificationPermission | "unsupported";
  token: string | null;
  configured: boolean;
  message: string;
}

function getFirebaseConfig() {
  return {
    apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY || "",
    authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN || "",
    projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID || "",
    storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET || "",
    messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID || "",
    appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID || "",
  };
}

export function isFirebaseConfigured(): boolean {
  const cfg = getFirebaseConfig();
  return Boolean(cfg.apiKey && cfg.projectId && cfg.messagingSenderId && cfg.appId);
}

function getOrInitApp(): FirebaseApp | null {
  if (!isFirebaseConfigured()) return null;
  if (getApps().length > 0) return getApps()[0];
  return initializeApp(getFirebaseConfig());
}

/**
 * Requests browser Notification permission, registers the FCM Service Worker,
 * and retrieves the FCM device token (with a clean demo-token fallback when
 * Firebase env keys are not yet configured).
 */
export async function registerForWebPush(): Promise<FcmRegistrationResult> {
  if (typeof window === "undefined" || !("Notification" in window)) {
    return {
      supported: false,
      permission: "unsupported",
      token: null,
      configured: isFirebaseConfigured(),
      message: "Browser notifications are not supported in this environment.",
    };
  }

  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    return {
      supported: true,
      permission,
      token: null,
      configured: isFirebaseConfigured(),
      message: `Notification permission was ${permission}. Please allow notifications in browser settings.`,
    };
  }

  const configured = isFirebaseConfigured();
  if (!configured) {
    // Provide a deterministic prototype token when .env.local Firebase keys are not set yet
    const demoToken = `fcm_demo_${Math.random().toString(36).slice(2, 12)}_${Date.now().toString(36)}`;
    return {
      supported: true,
      permission,
      token: demoToken,
      configured: false,
      message:
        "Browser permission granted! Firebase env keys are not set in .env.local, so a prototype FCM token was generated for UI testing.",
    };
  }

  try {
    const supported = await isSupported();
    if (!supported) {
      return {
        supported: false,
        permission,
        token: null,
        configured: true,
        message: "Firebase Messaging is not supported in this browser.",
      };
    }

    const app = getOrInitApp();
    if (!app) {
      throw new Error("Firebase app initialization failed.");
    }

    const cfg = getFirebaseConfig();
    const swUrl = `/firebase-messaging-sw.js?apiKey=${encodeURIComponent(cfg.apiKey)}&projectId=${encodeURIComponent(cfg.projectId)}&messagingSenderId=${encodeURIComponent(cfg.messagingSenderId)}&appId=${encodeURIComponent(cfg.appId)}`;

    const registration = await navigator.serviceWorker.register(swUrl);
    const messaging = getMessaging(app);
    const vapidKey = process.env.NEXT_PUBLIC_FIREBASE_VAPID_KEY;

    const token = await getToken(messaging, {
      vapidKey: vapidKey || undefined,
      serviceWorkerRegistration: registration,
    });

    return {
      supported: true,
      permission,
      token,
      configured: true,
      message: "FCM Web Push token registered successfully.",
    };
  } catch (err) {
    return {
      supported: true,
      permission,
      token: null,
      configured: true,
      message: err instanceof Error ? err.message : "Failed to register FCM token.",
    };
  }
}

export async function subscribeForegroundMessages(
  callback: (title: string, body: string) => void
): Promise<(() => void) | null> {
  if (typeof window === "undefined" || !isFirebaseConfigured()) return null;
  const supported = await isSupported().catch(() => false);
  if (!supported) return null;

  const app = getOrInitApp();
  if (!app) return null;

  const messaging = getMessaging(app);
  return onMessage(messaging, (payload) => {
    const title = payload.notification?.title || "SeizureIQ Alert";
    const body = payload.notification?.body || "New monitoring alert.";
    callback(title, body);
  });
}
