import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { ThemedApp } from './app/ThemedApp';
import { ThemeProvider } from './shared/theme/ThemeProvider';
import '@fontsource-variable/geist';
import '@fontsource-variable/geist-mono';
import './styles.css';
import './xai.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <ThemedApp />
    </ThemeProvider>
  </StrictMode>,
);
