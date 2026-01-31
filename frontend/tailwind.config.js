/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      // FIZI Sporty Futuristic Color Palette
      colors: {
        // Primary: Crimson/Red energy
        fizi: {
          50:  '#fff1f1',
          100: '#ffe1e1',
          200: '#ffc8c8',
          300: '#ffa1a1',
          400: '#ff6b6b',
          500: '#f83b3b',  // Primary action color
          600: '#e51d1d',
          700: '#c11414',
          800: '#a01414',
          900: '#841818',
          950: '#480707',
        },
        // Neutral: Charcoal/Black sophistication
        carbon: {
          50:  '#f6f6f6',
          100: '#e7e7e7',
          200: '#d1d1d1',
          300: '#b0b0b0',
          400: '#888888',
          500: '#6d6d6d',
          600: '#5d5d5d',
          700: '#4f4f4f',
          800: '#454545',
          900: '#3d3d3d',
          950: '#1a1a1a',  // Primary background
        },
        // Accent: Electric blue for data/tech feel
        volt: {
          50:  '#effaff',
          100: '#def3ff',
          200: '#b6eaff',
          300: '#75dcff',
          400: '#2ccbff',
          500: '#00b4f0',  // Secondary accent
          600: '#0091cd',
          700: '#0073a6',
          800: '#026089',
          900: '#085071',
          950: '#06334b',
        },
        // Success: Neon green for positive feedback
        pulse: {
          50:  '#f0fdf4',
          100: '#dcfce7',
          200: '#bbf7d0',
          300: '#86efac',
          400: '#4ade80',
          500: '#22c55e',  // Success/optimal
          600: '#16a34a',
          700: '#15803d',
          800: '#166534',
          900: '#14532d',
          950: '#052e16',
        },
        // Warning: Amber for caution states
        flare: {
          50:  '#fffbeb',
          100: '#fef3c7',
          200: '#fde68a',
          300: '#fcd34d',
          400: '#fbbf24',
          500: '#f59e0b',  // Warning
          600: '#d97706',
          700: '#b45309',
          800: '#92400e',
          900: '#78350f',
          950: '#451a03',
        },
      },
      
      // Typography
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Rajdhani', 'Inter', 'sans-serif'],  // Sporty headers
        mono: ['JetBrains Mono', 'monospace'],
      },
      
      // Futuristic spacing and sizing
      spacing: {
        '18': '4.5rem',
        '88': '22rem',
        '128': '32rem',
      },
      
      // Glow and shadow effects
      boxShadow: {
        'glow-red': '0 0 20px rgba(248, 59, 59, 0.4)',
        'glow-red-lg': '0 0 40px rgba(248, 59, 59, 0.5)',
        'glow-blue': '0 0 20px rgba(0, 180, 240, 0.4)',
        'glow-green': '0 0 20px rgba(34, 197, 94, 0.4)',
        'inner-glow': 'inset 0 0 20px rgba(248, 59, 59, 0.1)',
      },
      
      // Background gradients
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'gradient-conic': 'conic-gradient(from 180deg at 50% 50%, var(--tw-gradient-stops))',
        'fizi-gradient': 'linear-gradient(135deg, #1a1a1a 0%, #2a1a1a 50%, #1a1a1a 100%)',
        'card-gradient': 'linear-gradient(180deg, rgba(255,255,255,0.05) 0%, rgba(255,255,255,0) 100%)',
        'mesh-pattern': `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.03'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`,
      },
      
      // Animation keyframes
      keyframes: {
        'pulse-glow': {
          '0%, 100%': { boxShadow: '0 0 20px rgba(248, 59, 59, 0.4)' },
          '50%': { boxShadow: '0 0 40px rgba(248, 59, 59, 0.7)' },
        },
        'slide-up': {
          '0%': { transform: 'translateY(10px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        'slide-in-right': {
          '0%': { transform: 'translateX(100%)', opacity: '0' },
          '100%': { transform: 'translateX(0)', opacity: '1' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'skeleton-pulse': {
          '0%, 100%': { opacity: '0.4' },
          '50%': { opacity: '0.8' },
        },
        'rep-count': {
          '0%': { transform: 'scale(1)' },
          '50%': { transform: 'scale(1.2)' },
          '100%': { transform: 'scale(1)' },
        },
        'phase-transition': {
          '0%': { backgroundColor: 'rgba(248, 59, 59, 0.2)' },
          '100%': { backgroundColor: 'rgba(248, 59, 59, 0)' },
        },
      },
      
      animation: {
        'pulse-glow': 'pulse-glow 2s ease-in-out infinite',
        'slide-up': 'slide-up 0.3s ease-out',
        'slide-in-right': 'slide-in-right 0.3s ease-out',
        'fade-in': 'fade-in 0.2s ease-out',
        'skeleton-pulse': 'skeleton-pulse 1.5s ease-in-out infinite',
        'rep-count': 'rep-count 0.3s ease-out',
        'phase-transition': 'phase-transition 0.5s ease-out',
      },
      
      // Border radius for futuristic card shapes
      borderRadius: {
        'xl': '1rem',
        '2xl': '1.5rem',
        '3xl': '2rem',
      },
      
      // Z-index system
      zIndex: {
        'skeleton': '10',
        'overlay': '20',
        'modal': '30',
        'toast': '40',
        'tooltip': '50',
      },
    },
  },
  plugins: [require("daisyui")],
  daisyui: {
    themes: [
      {
        fizi: {
          // Core DaisyUI semantic colors mapped to FIZI palette
          "primary": "#f83b3b",          // fizi-500
          "primary-content": "#ffffff",
          "secondary": "#00b4f0",         // volt-500
          "secondary-content": "#ffffff",
          "accent": "#22c55e",            // pulse-500
          "accent-content": "#ffffff",
          "neutral": "#3d3d3d",           // carbon-900
          "neutral-content": "#e7e7e7",
          "base-100": "#1a1a1a",          // carbon-950
          "base-200": "#252525",
          "base-300": "#3d3d3d",
          "base-content": "#e7e7e7",
          "info": "#00b4f0",
          "info-content": "#ffffff",
          "success": "#22c55e",
          "success-content": "#ffffff",
          "warning": "#f59e0b",           // flare-500
          "warning-content": "#1a1a1a",
          "error": "#f83b3b",
          "error-content": "#ffffff",
          
          // Custom CSS variables for FIZI
          "--rounded-box": "1rem",
          "--rounded-btn": "0.5rem",
          "--rounded-badge": "1rem",
          "--animation-btn": "0.25s",
          "--animation-input": "0.2s",
          "--btn-focus-scale": "0.98",
          "--border-btn": "1px",
          "--tab-border": "1px",
          "--tab-radius": "0.5rem",
        },
      },
      // Light theme for accessibility
      {
        "fizi-light": {
          "primary": "#c11414",           // fizi-700
          "primary-content": "#ffffff",
          "secondary": "#0073a6",         // volt-700
          "secondary-content": "#ffffff",
          "accent": "#15803d",            // pulse-700
          "accent-content": "#ffffff",
          "neutral": "#4f4f4f",           // carbon-700
          "neutral-content": "#ffffff",
          "base-100": "#ffffff",
          "base-200": "#f6f6f6",
          "base-300": "#e7e7e7",
          "base-content": "#1a1a1a",
          "info": "#0073a6",
          "success": "#15803d",
          "warning": "#b45309",
          "error": "#c11414",
        },
      },
    ],
    darkTheme: "fizi",
  },
}
