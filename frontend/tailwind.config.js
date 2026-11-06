/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        sigarm: {
          50: '#ecfdf5',
          100: '#d1fae5',
          400: '#34d399',
          500: '#10b981',
          600: '#059669',
          700: '#047857',
          800: '#065f46',
          900: '#064e3b',
        },
        tact: {
          950: '#04070a',
          900: '#0a1216',
          850: '#0d1a1f',
          800: '#11221c',
          700: '#18362c',
          600: '#1f4033',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        display: ['Rajdhani', 'Inter', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'Cascadia Code', 'Consolas', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 0 1px rgba(16,185,129,.35), 0 0 22px rgba(16,185,129,.28)',
        'glow-sm': '0 0 12px rgba(16,185,129,.22)',
        'glow-red': '0 0 0 1px rgba(244,63,94,.35), 0 0 18px rgba(244,63,94,.25)',
      },
      backgroundImage: {
        'tact-grid':
          'linear-gradient(rgba(16,185,129,.06) 1px, transparent 1px), linear-gradient(90deg, rgba(16,185,129,.06) 1px, transparent 1px)',
      },
      backgroundSize: {
        'tact-grid': '34px 34px',
      },
    },
  },
  plugins: [],
}