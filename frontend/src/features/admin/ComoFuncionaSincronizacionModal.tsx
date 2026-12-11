import { Modal, Typography } from 'antd';
import {
  BellOutlined,
  CloudDownloadOutlined,
  DatabaseOutlined,
  FileSearchOutlined,
  TeamOutlined,
} from '@ant-design/icons';

const { Paragraph, Text } = Typography;

const PASOS = [
  {
    icono: <CloudDownloadOutlined />,
    titulo: 'Descarga los procesos de SECOP II',
    texto:
      'Consulta el dataset oficial de datos abiertos de Colombia (datos.gov.co) y trae los procesos publicados o modificados dentro de la ventana de fechas.',
  },
  {
    icono: <DatabaseOutlined />,
    titulo: 'Guarda solo lo que cambió',
    texto:
      'Si el proceso no existía, se crea (columna Nuevas). Si ya existía, se actualiza con los datos más recientes (columna Actualizadas). Nunca se duplica.',
  },
  {
    icono: <TeamOutlined />,
    titulo: 'Actualiza los oferentes',
    texto:
      'Trae las empresas que se presentaron a los procesos abiertos, a los que la empresa participa y a los que se siguen, para el análisis de competencia.',
  },
  {
    icono: <BellOutlined />,
    titulo: 'Genera las alertas de cierre',
    texto: 'Crea las notificaciones de los procesos seguidos que cierran hoy.',
  },
  {
    icono: <FileSearchOutlined />,
    titulo: 'Indexa los documentos',
    texto:
      'Descarga y registra los pliegos y anexos de los procesos abiertos, para que el análisis con IA pueda leerlos.',
  },
];

const COLUMNAS = [
  ['Ventana', 'Rango de fechas consultado en SECOP.'],
  ['Leídas', 'Procesos que devolvió SECOP para esa ventana.'],
  ['Nuevas', 'Procesos que no existían y se crearon.'],
  ['Actualizadas', 'Procesos que ya existían y se refrescaron.'],
  ['Errores', 'Filas que no se pudieron guardar; el detalle queda en Mensaje.'],
];

interface Props {
  abierto: boolean;
  onCerrar: () => void;
}

export function ComoFuncionaSincronizacionModal({ abierto, onCerrar }: Props) {
  return (
    <Modal
      open={abierto}
      onCancel={onCerrar}
      onOk={onCerrar}
      okText="Entendido"
      cancelButtonProps={{ style: { display: 'none' } }}
      title="Cómo funciona la sincronización"
      width={680}
    >
      <Paragraph type="secondary">
        La sincronización mantiene la plataforma al día con SECOP II. Corre sola cada 24 horas
        sobre los últimos 2 días, y también se puede lanzar a mano con otro rango de fechas.
        Cada ejecución hace cinco pasos:
      </Paragraph>
      <ol className="seguridad-claves">
        {PASOS.map((paso, indice) => (
          <li key={paso.titulo} className="seguridad-claves__capa">
            <span className="seguridad-claves__icono" aria-hidden>
              {paso.icono}
            </span>
            <div>
              <Text strong>
                {indice + 1}. {paso.titulo}
              </Text>
              <Paragraph className="seguridad-claves__texto">{paso.texto}</Paragraph>
            </div>
          </li>
        ))}
      </ol>
      <div className="como-funciona__glosario">
        <Text strong>Cómo leer el historial</Text>
        <dl>
          {COLUMNAS.map(([columna, significado]) => (
            <div key={columna}>
              <dt>{columna}</dt>
              <dd>{significado}</dd>
            </div>
          ))}
        </dl>
      </div>
      <Paragraph type="secondary" className="seguridad-claves__nota">
        Es normal ver muchas Actualizadas y pocas Nuevas: SECOP republica los procesos cada vez
        que cambian. Una ventana más amplia tarda más; úsala solo para recuperar días
        perdidos.
      </Paragraph>
    </Modal>
  );
}
