import { theme } from 'antd';
import type { ThemeConfig } from 'antd';

import { brand } from '../brand';
import type { ThemeMode } from './themeContext';

export function buildTheme(mode: ThemeMode): ThemeConfig {
  const dark = mode === 'dark';
  const c = dark ? brand.dark : brand.light;
  return {
    algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
    token: {
      colorPrimary: brand.primary,
      colorLink: dark ? '#ededed' : brand.light.ink,
      colorTextBase: c.ink,
      colorBgBase: c.bg,
      colorBgLayout: c.surface,
      colorBgContainer: c.bg,
      colorBgElevated: c.elevated,
      colorTextSecondary: c.muted,
      colorTextTertiary: c.muted,
      colorTextDescription: c.muted,
      colorTextPlaceholder: dark ? '#8a8a8a' : '#6f6f6f',
      colorBorder: c.border,
      colorBorderSecondary: c.border,
      fontFamily: brand.fontFamily,
      borderRadius: 6,
      boxShadow: 'none',
      boxShadowSecondary: dark
        ? '0 0 0 1px rgba(255,255,255,0.1), 0 8px 24px rgba(0,0,0,0.5)'
        : '0 0 0 1px rgba(0,0,0,0.06), 0 8px 24px rgba(0,0,0,0.08)',
    },
    components: {
      Button: { primaryShadow: 'none', defaultShadow: 'none', fontWeight: 500 },
      Menu: {
        itemBg: 'transparent',
        itemSelectedBg: c.hover,
        itemSelectedColor: c.ink,
        itemHoverBg: c.hover,
        itemColor: c.muted,
        itemBorderRadius: 6,
      },
      Table: { headerBg: c.surface, headerColor: c.muted, borderColor: c.border },
      Card: { boxShadowTertiary: 'none' },
      Tabs: {
        itemSelectedColor: c.ink,
        itemActiveColor: c.ink,
        itemHoverColor: c.ink,
        inkBarColor: brand.primary,
      },
    },
  };
}
