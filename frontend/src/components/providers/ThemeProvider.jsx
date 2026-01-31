import { useEffect } from 'react';
import { useSettingsStore } from '../../stores';

/**
 * ThemeProvider - Manages the FIZI sporty theme
 * Applies the theme on mount and syncs with system preferences
 */
export default function ThemeProvider({ children }) {
  const { theme, setTheme } = useSettingsStore();

  useEffect(() => {
    // Apply the theme to the document
    document.documentElement.setAttribute('data-theme', theme);
    
    // Add FIZI-specific body classes
    document.body.classList.add('bg-carbon-950', 'text-carbon-100', 'antialiased');
    
    return () => {
      document.body.classList.remove('bg-carbon-950', 'text-carbon-100', 'antialiased');
    };
  }, [theme]);

  // Listen for system preference changes
  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    
    const handleChange = (e) => {
      // Only auto-switch if user hasn't explicitly set a preference
      const storedTheme = localStorage.getItem('fizi-settings-store');
      if (!storedTheme) {
        setTheme(e.matches ? 'fizi' : 'fizi-light');
      }
    };

    mediaQuery.addEventListener('change', handleChange);
    return () => mediaQuery.removeEventListener('change', handleChange);
  }, [setTheme]);

  return children;
}
