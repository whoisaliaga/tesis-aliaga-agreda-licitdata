import { Button, Tabs, Typography } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { AnalisisRecientes } from './AnalisisRecientes';
import { PresenteWorkspace } from './PresenteWorkspace';

const { Paragraph, Title } = Typography;

export function AnalisisPage() {
  const [params] = useSearchParams();
  const codigo = params.get('licitacion');
  const navigate = useNavigate();

  if (codigo) {
    return (
      <div className="page">
        <div className="page-hero">
          <div>
            <Title level={2} className="page-hero__title">
              Análisis de la licitación
            </Title>
            <Paragraph className="page-hero__subtitle">
              Perfil Presente: ¿nos conviene participar en este proceso?
            </Paragraph>
          </div>
          <div className="page-hero__actions">
            <Button
              icon={<ArrowLeftOutlined />}
              onClick={() => navigate('/analisis')}
            >
              Volver al análisis general
            </Button>
          </div>
        </div>

        <PresenteWorkspace codigo={codigo} />
      </div>
    );
  }

  return (
    <div className="page">
      <div className="page-hero">
        <div>
          <Title level={2} className="page-hero__title">
            Análisis
          </Title>
          <Paragraph className="page-hero__subtitle">
            Perfil Presente: análisis de la licitación en curso.
          </Paragraph>
        </div>
      </div>

      <Tabs
        defaultActiveKey="presente"
        items={[
          {
            key: 'presente',
            label: 'Presente',
            children: <AnalisisRecientes />,
          },
        ]}
      />
    </div>
  );
}
