import type { Config } from 'tailwindcss'
import forms from '@tailwindcss/forms'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: '#0A66C2',
          hover: '#004182',
        },
        surface: '#FFFFFF',
        bg: '#F3F6F8',
        border: '#E5E7EB',
        'input-border': '#D1D5DB',
        'text-primary': '#111827',
        'text-muted': '#6B7280',
        success: '#057642',
        warning: '#B45309',
        error: '#B91C1C',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        pill: '9999px',
      },
    },
  },
  plugins: [forms],
}

export default config
