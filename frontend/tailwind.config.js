/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        verilens: {
          orange: '#E98242',
          orangeSoft: '#F3A16F',
          orangeTint: '#FFF4ED',
          charcoal: '#252525',
          sidebar: '#202124',
          bg: '#FAF9F7',
          card: '#FFFFFF',
          muted: '#777777',
          border: '#ECE8E3',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 2px 10px rgba(37, 37, 37, 0.04)',
        card: '0 4px 20px rgba(37, 37, 37, 0.05)',
      },
    },
  },
  plugins: [],
}
