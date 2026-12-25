/* Firebase Cloud Messaging Service Worker for SeizureIQ */
importScripts("https://www.gstatic.com/firebasejs/11.3.1/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/11.3.1/firebase-messaging-compat.js");

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

// Configure via query params or replace with your Firebase project config
const urlParams = new URL(location).searchParams;
const apiKey = urlParams.get("apiKey");
const projectId = urlParams.get("projectId");
const messagingSenderId = urlParams.get("messagingSenderId");
const appId = urlParams.get("appId");

if (apiKey && projectId && messagingSenderId && appId) {
  firebase.initializeApp({
    apiKey,
    projectId,
    messagingSenderId,
    appId,
  });

  const messaging = firebase.messaging();
  messaging.onBackgroundMessage((payload) => {
    const title = payload.notification?.title || "SeizureIQ Alert";
    const options = {
      body: payload.notification?.body || "New monitoring notification received.",
      icon: "/favicon.ico",
      data: payload.data || {},
    };
    self.registration.showNotification(title, options);
  });
}
