import { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  App,
  Button,
  Card,
  Checkbox,
  Empty,
  Input,
  InputNumber,
  Select,
  Slider,
  Space,
  Typography,
} from 'antd';
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';

import { ApiError } from '../../shared/api/client';
import { useCatalogos } from '../catalogos/queries';
import {
  guardarCriterios,
  normalizarFrase,
  obtenerCriterios,
  ordenarKeywords,
  zonas,
} from './criteriosVigilancia';
import type { CriteriosVigilancia } from './criteriosVigilancia';

const { Paragraph, Text, Title } = Typography;

const VACIOS: CriteriosVigilancia = {
  keywords: {},
  exclusiones: [],
  areas: [],
  entidades: [],
  montoMinimo: null,
  montoMaximo: null,
  bandaBaja: 30,
  bandaAlta: 80,
};

const PUNTAJE = [
  { etiqueta: 'Keywords', puntos: 'hasta 60' },
  { etiqueta: 'Área de interés', puntos: '+20' },
  { etiqueta: 'Entidad prioritaria', puntos: '+10' },
  { etiqueta: 'Monto en rango', puntos: '+10' },
];

const formatoCop = (valor?: string | number) =>
  valor === undefined || valor === '' ? '' : `$ ${valor}`.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
const leerCop = (valor?: string) => Number((valor ?? '').replace(/[^\d]/g, '')) || 0;

export function CriteriosVigilanciaPage() {
  const { message } = App.useApp();
  const catalogos = useCatalogos();
  const [original, setOriginal] = useState<CriteriosVigilancia>(VACIOS);
  const [criterios, setCriterios] = useState<CriteriosVigilancia>(VACIOS);
  const [configurados, setConfigurados] = useState(true);
  const [cargando, setCargando] = useState(true);
  const [guardando, setGuardando] = useState(false);
  const [nuevaFrase, setNuevaFrase] = useState('');
  const [nuevoPeso, setNuevoPeso] = useState<number>(20);

  useEffect(() => {
    obtenerCriterios()
      .then((datos) => {
        setConfigurados(datos.configurados !== false);
        setOriginal(datos);
        setCriterios(datos);
      })
      .catch((error) => {
        message.error(
          error instanceof ApiError ? error.message : 'No fue posible cargar los criterios',
        );
      })
      .finally(() => setCargando(false));
  }, [message]);

  const keywords = useMemo(() => ordenarKeywords(criterios.keywords), [criterios.keywords]);
  const cambios = JSON.stringify(criterios) !== JSON.stringify(original);
  const actualizar = (parcial: Partial<CriteriosVigilancia>) =>
    setCriterios((actual) => ({ ...actual, ...parcial }));

  const agregarKeyword = () => {
    const frase = normalizarFrase(nuevaFrase);
    if (!frase) return;
    actualizar({ keywords: { ...criterios.keywords, [frase]: nuevoPeso } });
    setNuevaFrase('');
  };

  const cambiarPeso = (frase: string, peso: number | null) => {
    if (!peso) return;
    actualizar({ keywords: { ...criterios.keywords, [frase]: peso } });
  };

  const quitarKeyword = (frase: string) => {
    const resto = { ...criterios.keywords };
    delete resto[frase];
    actualizar({ keywords: resto });
  };

  const onGuardar = async () => {
    setGuardando(true);
    try {
      const guardados = await guardarCriterios(criterios);
      setOriginal(guardados);
      setCriterios(guardados);
      setConfigurados(true);
      message.success('Criterios de vigilancia guardados');
    } catch (error) {
      message.error(error instanceof ApiError ? error.message : 'No fue posible guardar');
    } finally {
      setGuardando(false);
    }
  };

  const areas = catalogos.data?.areasNegocio ?? [];

  return (
    <div className="page criterios">
      <div className="page-hero">
        <div>
          <Title level={2} className="page-hero__title">
            Criterios de vigilancia
          </Title>
          <Paragraph className="page-hero__subtitle">
            Cada licitación nueva recibe un puntaje de 0 a 100 calculado con estas reglas. Lo
            evidente lo decide el sistema sin costo; solo los casos dudosos se envían a la IA.
          </Paragraph>
        </div>
      </div>

      {!configurados && (
        <Alert
          type="warning"
          showIcon
          className="criterios__alerta"
          message="Sin criterios guardados"
          description="Mientras no se guarden, todas las licitaciones candidatas pasan por la IA."
        />
      )}

      <Card className="panel criterios__card" loading={cargando}>
        <div className="criterios__head">
          <span className="criterios__paso">1</span>
          <div>
            <Title level={4}>Qué pasa con cada puntaje</Title>
            <Text type="secondary">
              Arrastra los dos extremos para definir cuándo se descarta y cuándo se notifica.
            </Text>
          </div>
        </div>
        <div className="criterios__barra" aria-hidden>
          {zonas(criterios.bandaBaja, criterios.bandaAlta).map((zona) => (
            <div
              key={zona.clave}
              className={`criterios__zona criterios__zona--${zona.clave}`}
              style={{ flexGrow: Math.max(zona.hasta - zona.desde + 1, 1) }}
            >
              <strong>{zona.titulo}</strong>
              <span>
                {zona.desde}–{zona.hasta}
              </span>
            </div>
          ))}
        </div>
        <Slider
          range
          min={0}
          max={100}
          value={[criterios.bandaBaja, criterios.bandaAlta]}
          onChange={([baja, alta]) => {
            if (baja < alta) actualizar({ bandaBaja: baja, bandaAlta: alta });
          }}
          aria-label="Bandas de puntaje"
        />
        <div className="criterios__puntaje">
          <Text type="secondary">Cómo se suma el puntaje:</Text>
          {PUNTAJE.map((item) => (
            <span key={item.etiqueta} className="criterios__chip">
              {item.etiqueta} <strong>{item.puntos}</strong>
            </span>
          ))}
        </div>
      </Card>

      <Card className="panel criterios__card" loading={cargando}>
        <div className="criterios__head">
          <span className="criterios__paso">2</span>
          <div>
            <Title level={4}>Palabras clave</Title>
            <Text type="secondary">
              Si el nombre o la descripción contiene la frase, suma su peso. Más peso, más
              relevante para la empresa. {keywords.length} palabras clave.
            </Text>
          </div>
        </div>
        <Space.Compact className="criterios__agregar">
          <Input
            placeholder="Nueva palabra clave, por ejemplo: mesa de servicio"
            value={nuevaFrase}
            onChange={(e) => setNuevaFrase(e.target.value)}
            onPressEnter={agregarKeyword}
            aria-label="Nueva palabra clave"
          />
          <InputNumber
            min={1}
            max={100}
            value={nuevoPeso}
            onChange={(v) => setNuevoPeso(v ?? 20)}
            addonBefore="Peso"
            aria-label="Peso de la nueva palabra clave"
          />
          <Button type="primary" icon={<PlusOutlined />} onClick={agregarKeyword}>
            Agregar
          </Button>
        </Space.Compact>
        {keywords.length === 0 ? (
          <Empty description="Agrega al menos una palabra clave" />
        ) : (
          <ul className="criterios__keywords">
            {keywords.map(({ frase, peso }) => (
              <li key={frase} className="criterios__keyword">
                <span className="criterios__frase" title={frase}>
                  {frase}
                </span>
                <div
                  className="criterios__peso-barra"
                  style={{ '--peso': `${Math.min(peso, 60) / 0.6}%` } as React.CSSProperties}
                  aria-hidden
                />
                <InputNumber
                  size="small"
                  min={1}
                  max={100}
                  value={peso}
                  onChange={(v) => cambiarPeso(frase, v)}
                  aria-label={`Peso de ${frase}`}
                />
                <Button
                  type="text"
                  size="small"
                  icon={<DeleteOutlined />}
                  onClick={() => quitarKeyword(frase)}
                  aria-label={`Quitar ${frase}`}
                />
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="criterios__grid">
        <Card className="panel criterios__card" loading={cargando}>
          <div className="criterios__head">
            <span className="criterios__paso">3</span>
            <div>
              <Title level={4}>Áreas de interés</Title>
              <Text type="secondary">Suman +20 si la licitación es de alguna de estas áreas.</Text>
            </div>
          </div>
          <Checkbox.Group
            className="criterios__areas"
            value={criterios.areas}
            onChange={(valores) => actualizar({ areas: valores as number[] })}
            options={areas.map((area) => ({ value: area.codigo, label: area.nombre }))}
          />
        </Card>

        <Card className="panel criterios__card" loading={cargando}>
          <div className="criterios__head">
            <span className="criterios__paso">4</span>
            <div>
              <Title level={4}>Rango de monto (COP)</Title>
              <Text type="secondary">
                Fuera del rango se descarta. Dentro del rango suma +10.
              </Text>
            </div>
          </div>
          <div className="criterios__montos">
            <label>
              <Text>Mínimo</Text>
              <InputNumber
                min={0}
                value={criterios.montoMinimo}
                onChange={(v) => actualizar({ montoMinimo: v ?? null })}
                formatter={formatoCop}
                parser={leerCop}
                placeholder="Sin mínimo"
              />
            </label>
            <label>
              <Text>Máximo</Text>
              <InputNumber
                min={0}
                value={criterios.montoMaximo}
                onChange={(v) => actualizar({ montoMaximo: v ?? null })}
                formatter={formatoCop}
                parser={leerCop}
                placeholder="Sin máximo"
              />
            </label>
          </div>
        </Card>

        <Card className="panel criterios__card" loading={cargando}>
          <div className="criterios__head">
            <span className="criterios__paso">5</span>
            <div>
              <Title level={4}>Entidades prioritarias</Title>
              <Text type="secondary">
                Suman +10 si la entidad contiene alguno de estos nombres.
              </Text>
            </div>
          </div>
          <Select
            mode="tags"
            className="criterios__tags"
            value={criterios.entidades}
            onChange={(valores) => actualizar({ entidades: valores })}
            placeholder="Escribe y presiona Enter"
            tokenSeparators={[',']}
            open={false}
            aria-label="Entidades prioritarias"
          />
        </Card>

        <Card className="panel criterios__card" loading={cargando}>
          <div className="criterios__head">
            <span className="criterios__paso criterios__paso--alerta">6</span>
            <div>
              <Title level={4}>Exclusiones</Title>
              <Text type="secondary">
                Si aparece alguna, la licitación se descarta sin importar el puntaje.
              </Text>
            </div>
          </div>
          <Select
            mode="tags"
            className="criterios__tags criterios__tags--exclusion"
            value={criterios.exclusiones}
            onChange={(valores) => actualizar({ exclusiones: valores })}
            placeholder="Escribe y presiona Enter"
            tokenSeparators={[',']}
            open={false}
            aria-label="Exclusiones"
          />
        </Card>
      </div>

      <div className={`criterios__barra-guardar${cambios ? ' is-visible' : ''}`}>
        <Text>Tienes cambios sin guardar.</Text>
        <Space>
          <Button onClick={() => setCriterios(original)} disabled={!cambios}>
            Descartar
          </Button>
          <Button type="primary" onClick={onGuardar} loading={guardando} disabled={!cambios}>
            Guardar cambios
          </Button>
        </Space>
      </div>
    </div>
  );
}
