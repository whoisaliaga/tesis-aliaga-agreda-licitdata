import type { ReactNode } from 'react';
import { Typography } from 'antd';

interface PageHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
}

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <div className="page-hero">
      <div>
        <Typography.Title level={2} className="page-hero__title">
          {title}
        </Typography.Title>
        {description && (
          <Typography.Paragraph className="page-hero__subtitle">
            {description}
          </Typography.Paragraph>
        )}
      </div>
      {actions && <div className="page-hero__actions">{actions}</div>}
    </div>
  );
}
