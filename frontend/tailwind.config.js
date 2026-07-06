/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#0B0F19',
        card: '#151D30',
        primary: '#3B82F6',
        secondary: '#10B981',
        border: '#1F2937',
      }
    },
  },
  plugins: [],
}
