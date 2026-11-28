import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "TabFlow Suspend | Interactive lab",
  description: "Explore dependency-aware tab suspension and watch the Python min-heap update live.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
