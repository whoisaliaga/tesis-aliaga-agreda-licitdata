import { BrowserRouter } from 'react-router-dom';
import { useMemo } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp, ConfigProvider } from 'antd';
import esES from 'antd/locale/es_ES';

import { AppRoutes } from './router';
import { AuthProvider } from '../features/auth/AuthProvider';
import { useTheme } from '../shared/theme/themeContext';
import { useSpotlight } from '../shared/hooks/useSpotlight';
import { buildTheme } from '../shared/theme/antdTheme';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { refetchOnWindowFocus: false, retry: 1 },
  },
});

export function ThemedApp() {
  const { mode } = useTheme();
  useSpotlight();
  // El tema se construye una vez por modo: rehacerlo en cada render
  // reinyectaba los tokens de antd en todo el árbol.
  const tema = useMemo(() => buildTheme(mode), [mode]);
  return (
    <ConfigProvider locale={esES} theme={tema}>
      <AntApp message={{ top: 16, maxCount: 3 }}>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <AuthProvider>
              <AppRoutes />
            </AuthProvider>
          </BrowserRouter>
        </QueryClientProvider>
      </AntApp>
    </ConfigProvider>
  );
}
