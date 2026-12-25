import type { Metadata } from "next";
import "./globals.css";
import { SeizureIQProvider } from "@/context/SeizureIQContext";

export const metadata: Metadata = {
  title: "SeizureIQ — AI-Based Epileptic Seizure Monitoring",
  description:
    "Research prototype for EEG seizure detection, patient & caregiver monitoring, and clinical review.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">
        <SeizureIQProvider>{children}</SeizureIQProvider>
      </body>
    </html>
  );
}
