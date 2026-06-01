import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { Toaster } from "sonner";
import { ThemeProvider } from "@/components/common/providers/theme-provider";
import { QueryProvider } from "@/components/common/providers/query-provider";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "Aura — AI Agent Engineering Platform",
    template: "%s — Aura",
  },
  description:
    "Build, deploy, and monitor intelligent AI agents at scale. The professional platform for AI agent engineering teams.",
  keywords: ["AI agents", "LLM", "agent engineering", "AI platform", "deployment", "monitoring"],
  authors: [{ name: "Aura Team" }],
  creator: "Aura",
  openGraph: {
    type: "website",
    locale: "en_US",
    url: process.env.NEXT_PUBLIC_APP_URL ?? "https://aura.ai",
    siteName: "Aura",
    title: "Aura — AI Agent Engineering Platform",
    description:
      "Build, deploy, and monitor intelligent AI agents at scale.",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "Aura — AI Agent Engineering Platform",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Aura — AI Agent Engineering Platform",
    description: "Build, deploy, and monitor intelligent AI agents at scale.",
    images: ["/og-image.png"],
  },
  robots: {
    index: true,
    follow: true,
  },
  icons: {
    icon: "/favicon.ico",
    shortcut: "/favicon-16x16.png",
    apple: "/apple-touch-icon.png",
  },
};

interface RootLayoutProps {
  children: React.ReactNode;
}

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en" suppressHydrationWarning className={inter.variable}>
      <body className="min-h-screen bg-background font-sans antialiased">
        <ThemeProvider
          attribute="class"
          defaultTheme="dark"
          enableSystem
          disableTransitionOnChange
        >
          <QueryProvider>
            {children}
            <Toaster
              position="bottom-right"
              richColors
              closeButton
              toastOptions={{
                duration: 4000,
                className: "font-sans",
              }}
            />
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
