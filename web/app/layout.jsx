import { Martian_Mono, IBM_Plex_Mono } from "next/font/google";
import "./globals.css";

/* Display face: Martian Mono — wide, technical, faintly instrument-panel.
   Body face: IBM Plex Mono — an engineering mono that stays readable at 5 m.
   next/font self-hosts both at build time, so the demo needs no network. */
const display = Martian_Mono({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap",
});

const body = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-body",
  display: "swap",
});

export const metadata = {
  title: "PRISM — live lab board",
  description: "Autonomous research lab: hypotheses, attacks, and the facts that survive.",
};

export const viewport = { themeColor: "#060a11" };

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable}`}>
      <body>{children}</body>
    </html>
  );
}
