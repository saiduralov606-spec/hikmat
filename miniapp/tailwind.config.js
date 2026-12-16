/**
 * Dizayn tokenlari: docs/design/DESIGN.md, 1–3-bo'limlar.
 * Ranglarni komponentga to'g'ridan-to'g'ri yozmang — faqat shu tokenlar orqali (DESIGN.md, 8.1).
 * @type {import('tailwindcss').Config}
 */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: '#3E5A1F', dark: '#2A3E12', tint: '#E9EEDF', onDark: '#DCE5CB' },
        sand: { DEFAULT: '#C9965A', on: '#2A1A06', dark: '#A9773F' },
        bg: '#F6F0E6',
        surface: { DEFAULT: '#FFFFFF', muted: '#FBF8F2' },
        line: { DEFAULT: '#E4DCCD', soft: '#EFE8DB' },
        ink: { DEFAULT: '#1E2416', 2: '#3A4030', muted: '#5C6352' },
        warn: { bg: '#FFF6EA', border: '#EBCB9F', DEFAULT: '#7A4A12', strong: '#5A3509' },
        danger: { bg: '#FBE4DF', DEFAULT: '#8A2A17' },
        info: { bg: '#E3EDF7', DEFAULT: '#1F4E79' },
        neutral: { bg: '#F1ECE2' },
        // Ijtimoiy tarmoqlar belgisi (taniqli bo'lishi uchun o'z ranglarida)
        ig: { from: '#F58529', via: '#DD2A7B', to: '#8134AF' },
        tg: { DEFAULT: '#229ED9', light: '#2AABEE' },
        like: '#FF3B5C', // istoriyadagi ❤ (qora fon ustida yorqin bo'lishi kerak)
      },
      fontFamily: { sans: ['Manrope', 'system-ui', 'sans-serif'] },
      borderRadius: { chip: '8px', input: '12px', btn: '14px', card: '16px', 'card-lg': '20px' },
      boxShadow: { card: '0 1px 2px rgba(30,36,22,0.06), 0 6px 20px rgba(30,36,22,0.06)' },
      spacing: { screen: '20px', nav: '68px' }, // ekran cheti, pastki menyu balandligi (DESIGN.md, 3)
    },
  },
  plugins: [],
}
