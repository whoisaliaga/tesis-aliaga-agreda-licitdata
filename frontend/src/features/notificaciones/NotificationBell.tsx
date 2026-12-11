import { Badge, Button } from 'antd';
import { BellOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

import { useNoLeidas } from './queries';

export function NotificationBell() {
  const navigate = useNavigate();
  const { data } = useNoLeidas();
  const total = data?.noLeidas ?? 0;

  return (
    <Badge count={total} size="small" offset={[-2, 4]}>
      <Button
        type="text"
        aria-label={`Notificaciones${total ? `: ${total} sin leer` : ''}`}
        icon={<BellOutlined style={{ fontSize: 18 }} />}
        onClick={() => navigate('/notificaciones')}
      />
    </Badge>
  );
}
