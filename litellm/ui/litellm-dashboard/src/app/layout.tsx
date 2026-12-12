import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

import { NuqsAdapter } from "nuqs/adapters/next/app";
import { ThemeProvider } from "next-themes";

import ReactQueryProvider from "@/contexts/ReactQueryProvider";
import HotkeysProvider from "@/contexts/HotkeysProvider";
import { TerminologyProvider } from "@/contexts/TerminologyContext";
import { Toaster } from "@/components/ui/sonner";
import I18nProvider from "@/i18n/I18nProvider";
import DashboardMode from "@/components/DashboardMode";

const barlow = localFont({
  src: [
    { path: "./fonts/barlow-400-latin.woff2", weight: "400" },
    { path: "./fonts/barlow-600-latin.woff2", weight: "600" },
  ],
  variable: "--font-barlow",
});
const sora = localFont({ src: "./fonts/sora-600-latin.woff2", weight: "600", variable: "--font-sora" });

export const metadata: Metadata = {
  title: "LiteLLM Dashboard",
  description: "LiteLLM Proxy Admin UI",
  icons: { icon: "/get_favicon" },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    // next-themes stamps the theme class on <html> before paint, which the exported markup
    // cannot predict; suppressHydrationWarning confines that mismatch to this element.
    <html lang="en" className={`${barlow.variable} ${sora.variable}`} suppressHydrationWarning>
      <body className={barlow.className}>
        <I18nProvider>
          <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
            <NuqsAdapter>
              <ReactQueryProvider>
                <DashboardMode>
                  <TerminologyProvider>
                    <HotkeysProvider>{children}</HotkeysProvider>
                  </TerminologyProvider>
                </DashboardMode>
                <Toaster />
              </ReactQueryProvider>
            </NuqsAdapter>
          </ThemeProvider>
        </I18nProvider>
      </body>
    </html>
  );
}
