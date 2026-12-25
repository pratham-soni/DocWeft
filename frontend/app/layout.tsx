import type { Metadata } from "next";
import "./globals.css";
import "./liquid-glass.css";
import "./motion.css";

export const metadata: Metadata = {
  title: "DocWeft",
  description: "Crawl and explore your documentation.",
};

const refractionMap = `data:image/svg+xml,${encodeURIComponent(`
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 80">
    <defs>
      <linearGradient id="x">
        <stop stop-color="#498080"/><stop offset=".12" stop-color="#808080"/>
        <stop offset=".88" stop-color="#808080"/><stop offset="1" stop-color="#b78080"/>
      </linearGradient>
      <linearGradient id="y" x2="0" y2="1">
        <stop stop-color="#804980"/><stop offset=".22" stop-color="#808080"/>
        <stop offset=".78" stop-color="#808080"/><stop offset="1" stop-color="#80b780"/>
      </linearGradient>
    </defs>
    <rect width="240" height="80" fill="url(#x)"/>
    <rect width="240" height="80" fill="url(#y)" opacity=".5"/>
  </svg>
`)}`;

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en">
    <body>
      <svg className="liquid-filter" aria-hidden="true" focusable="false">
        <filter id="docweft-glass-refraction" colorInterpolationFilters="sRGB">
          <feImage href={refractionMap} width="100%" height="100%" preserveAspectRatio="none" result="map" />
          <feDisplacementMap in="SourceGraphic" in2="map" scale="12" xChannelSelector="R" yChannelSelector="G" />
        </filter>
      </svg>
      {children}
    </body>
  </html>;
}
