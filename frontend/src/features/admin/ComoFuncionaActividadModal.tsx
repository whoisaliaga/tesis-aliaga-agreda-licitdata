import { Modal, Typography } from 'antd';
import {
  ClockCircleOutlined,
  EyeOutlined,
  FilterOutlined,
  SafetyOutlined,
  StopOutlined,
} from '@ant-design/icons';

const { Paragraph, Text } = Typography;

const PUNTOS = [
  {
    icono: <EyeOutlined />,
    titulo: 'Qué se registra',
    texto:
      'Las acciones con valor para una auditoría: consultar o exportar procesos, subir y consultar documentos, solicitar y revisar análisis con IA, responder preguntas y todos los cambios de administración (usuarios, IA, criterios y sincronizaciones).',
  },
  {
    icono: <StopOutlined />,
    titulo: 'Qué no se registra',
    texto:
      'Las búsquedas del listado, que son el ruido más frecuente y no dicen qué hizo la persona con el resultado, ni la consulta de esta misma página. Nunca se guardan contraseñas ni API keys.',
  },
  {
    icono: <FilterOutlined />,
    titulo: 'Cómo leer cada fila',
    texto:
      'Quién (correo), qué hizo (acción), cuándo (fecha), desde dónde (IP) y si funcionó (resultado). En Detalle aparecen datos extra cuando la acción los tiene.',
  },
  {
    icono: <SafetyOutlined />,
    titulo: 'Actividad frente a Auditoría',
    texto:
      'Actividad muestra qué hizo cada usuario dentro de la plataforma. Auditoría muestra la seguridad del acceso: inicios y cierres de sesión, intentos fallidos, cambios y recuperación de contraseña, MFA y cambios de API keys. Juntas responden quién entró y qué hizo.',
  },
  {
    icono: <ClockCircleOutlined />,
    titulo: 'Cuánto tiempo se guarda',
    texto: 'Los registros se conservan 180 días y luego se eliminan automáticamente.',
  },
];

interface Props {
  abierto: boolean;
  onCerrar: () => void;
}

export function ComoFuncionaActividadModal({ abierto, onCerrar }: Props) {
  return (
    <Modal
      open={abierto}
      onCancel={onCerrar}
      onOk={onCerrar}
      okText="Entendido"
      cancelButtonProps={{ style: { display: 'none' } }}
      title="Cómo funciona el registro de actividad"
      width={680}
    >
      <Paragraph type="secondary">
        Es la bitácora de uso de la plataforma: permite responder quién hizo qué y cuándo, por
        ejemplo ante una revisión interna o una duda sobre un cambio de configuración. Se llena
        sola; nadie tiene que acordarse de registrar nada.
      </Paragraph>
      <ul className="seguridad-claves">
        {PUNTOS.map((punto) => (
          <li key={punto.titulo} className="seguridad-claves__capa">
            <span className="seguridad-claves__icono" aria-hidden>
              {punto.icono}
            </span>
            <div>
              <Text strong>{punto.titulo}</Text>
              <Paragraph className="seguridad-claves__texto">{punto.texto}</Paragraph>
            </div>
          </li>
        ))}
      </ul>
      <Paragraph type="secondary" className="seguridad-claves__nota">
        Consejo: filtra por acción y rango de fechas para revisar, por ejemplo, quién cambió la
        configuración de IA en la última semana.
      </Paragraph>
    </Modal>
  );
}
