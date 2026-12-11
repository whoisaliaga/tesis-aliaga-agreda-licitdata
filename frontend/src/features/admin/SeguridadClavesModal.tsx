import { Modal, Typography } from 'antd';
import {
  AuditOutlined,
  CloudServerOutlined,
  EyeInvisibleOutlined,
  LockOutlined,
  SafetyCertificateOutlined,
  UserSwitchOutlined,
} from '@ant-design/icons';

const { Paragraph, Text } = Typography;

const CAPAS = [
  {
    icono: <CloudServerOutlined />,
    titulo: 'El servidor tiene la última palabra',
    texto:
      'Si la key está en el archivo .env del servidor, manda esa y no se puede cambiar desde acá. Así, en producción, el equipo de infraestructura puede fijarla y nadie la reemplaza desde la web.',
  },
  {
    icono: <UserSwitchOutlined />,
    titulo: 'Solo un superadmin puede cargarla',
    texto:
      'Los administradores eligen proveedor y modelo, pero no ven ni tocan las keys. Así, una sesión de admin comprometida no alcanza para cambiarla.',
  },
  {
    icono: <SafetyCertificateOutlined />,
    titulo: 'Se valida antes de guardarse',
    texto:
      'Al apretar Validar y guardar, la key se prueba contra el proveedor real. Si no responde bien, no se guarda nada: nunca queda una key rota ni una cualquiera.',
  },
  {
    icono: <LockOutlined />,
    titulo: 'Se guarda cifrada',
    texto:
      'La key se guarda cifrada en la base de datos con una clave maestra (SECRETS_KEY) que vive solo en el servidor. Una copia de la base, sin esa clave, no sirve para leerla.',
  },
  {
    icono: <EyeInvisibleOutlined />,
    titulo: 'Nunca se vuelve a mostrar',
    texto:
      'Después de guardarla solo se ven los últimos 4 caracteres, para reconocerla. La API nunca devuelve la key completa, ni siquiera al superadmin.',
  },
  {
    icono: <AuditOutlined />,
    titulo: 'Cada cambio queda auditado',
    texto:
      'Cada intento de cargar o quitar una key, exitoso o no, queda registrado en Auditoría con quién, cuándo y qué proveedor. La key nunca se escribe en el registro.',
  },
];

interface Props {
  abierto: boolean;
  onCerrar: () => void;
}

export function SeguridadClavesModal({ abierto, onCerrar }: Props) {
  return (
    <Modal
      open={abierto}
      onCancel={onCerrar}
      onOk={onCerrar}
      okText="Entendido"
      cancelButtonProps={{ style: { display: 'none' } }}
      title="Cómo protegemos las API keys"
      width={640}
    >
      <Paragraph type="secondary">
        Una API key es como la tarjeta de crédito de la IA: quien la tiene puede consumir a cuenta
        de la empresa. Por eso pasa por seis capas de protección.
      </Paragraph>
      <ol className="seguridad-claves">
        {CAPAS.map((capa) => (
          <li key={capa.titulo} className="seguridad-claves__capa">
            <span className="seguridad-claves__icono" aria-hidden>
              {capa.icono}
            </span>
            <div>
              <Text strong>{capa.titulo}</Text>
              <Paragraph className="seguridad-claves__texto">{capa.texto}</Paragraph>
            </div>
          </li>
        ))}
      </ol>
      <Paragraph type="secondary" className="seguridad-claves__nota">
        Recomendación: si una key se compartió por chat o correo, rótala en el panel del
        proveedor y carga la nueva.
      </Paragraph>
    </Modal>
  );
}
