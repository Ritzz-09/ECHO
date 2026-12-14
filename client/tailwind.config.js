/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#07111e',
          900: '#0b1829',
          800: '#102238',
          700: '#16304d',
        },
        cyan: {
          accent: '#22d3ee',
        },
        emerald: {
          accent: '#10b981',
        },
      },
    },
  },
  plugins: [],
}
