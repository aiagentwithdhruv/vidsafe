import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: {
    default: 'VidSafe — AI Video Moderation Platform',
    template: '%s | VidSafe',
  },
  description:
    'Production-grade AI video intelligence and content moderation. Multi-signal analysis, configurable policies, and real-time moderation decisions.',
  keywords: ['video moderation', 'content moderation', 'AI', 'video intelligence', 'NSFW detection'],
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="font-sans antialiased">{children}</body>
    </html>
  )
}
