import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: "DHAAGA · keep the looms running",
  description: "Agentic AI that prevents unfair GST shutdowns of textile MSMEs. Synthetic demo data only.",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#231C55" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-dvh antialiased"><AuthProvider>{children}</AuthProvider></body>
    </html>
  );
}
