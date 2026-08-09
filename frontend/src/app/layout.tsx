import type { Metadata } from "next";
import "./globals.css";
import "./local-fonts.css";
export const metadata: Metadata = { title: "RecallVault", description: "Funded product recall compensation on GenLayer." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
