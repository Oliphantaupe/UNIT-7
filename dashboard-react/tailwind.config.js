/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        void: {
          900: '#04080f',
          800: '#070d1a',
          700: '#0d1526',
          600: '#111e34',
          500: '#162540',
        },
        cyber: {
          cyan: '#00d4ff',
          green: '#00ff88',
          purple: '#bf5fff',
          orange: '#ff8c42',
          red: '#ff4466',
        },
      },
      fontFamily: {
        mono: ['"JetBrains Mono"', '"Fira Code"', 'ui-monospace', 'monospace'],
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow': 'glow 2s ease-in-out infinite alternate',
      },
      keyframes: {
        glow: {
          '0%': { boxShadow: '0 0 5px #00d4ff33' },
          '100%': { boxShadow: '0 0 20px #00d4ff66, 0 0 40px #00d4ff22' },
        },
      },
    },
  },
  plugins: [],
}
