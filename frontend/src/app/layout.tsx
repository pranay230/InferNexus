import "./style.css";
import type { Metadata } from "next";
export const metadata: Metadata = { title: "InferNexus · Private AI Infrastructure", description: "Your Private AI Infrastructure. One Platform. Every Model." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
