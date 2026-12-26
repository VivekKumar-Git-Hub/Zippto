/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f4f6fa',
          100: '#e8ecf4',
          700: '#243452',
          800: '#18243b',
          900: '#0f172a',
        },
      },
    },
  },
  plugins: [],
}
