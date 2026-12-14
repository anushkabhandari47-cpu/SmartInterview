/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#f0f7ff',
          100: '#e0effe',
          500: '#0284c7',
          600: '#0369a1',
          700: '#075985',
        },
        // Soft Sage & Lavender palette (custom colors)
        warmIvory: '#F8FAF5',
    softSage: '#C2D2B8',
    sageGreen: '#C2D2B8',
    mutedLavender: '#C9BDE5',
    warmBeige: '#E8D8C8',
    deepSage: '#405448',
    // custom animations
    animation: {
      'fade-in-up': 'fadeInUp 0.7s ease-out forwards',
      'float': 'float 6s ease-in-out infinite',
    },
    keyframes: {
      fadeInUp: {
        '0%': { opacity: '0', transform: 'translateY(20px)' },
        '100%': { opacity: '1', transform: 'translateY(0)' },
      },
      float: {
        '0%, 100%': { transform: 'translateY(0)' },
        '50%': { transform: 'translateY(-10px)' },
      },
    },
        softSage: '#E4EBDD',
        sageGreen: '#A8B99F',
        mutedLavender: '#B9AED6',
        warmBeige: '#D9C7B7',
        deepSage: '#35443B',
      },
    },
  },
  plugins: [],
};