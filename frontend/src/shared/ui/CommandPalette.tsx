import { useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { SearchOutlined } from '@ant-design/icons';
import { Input, Modal } from 'antd';
import type { InputRef } from 'antd';

export interface Comando {
  key: string;
  label: string;
  icon?: ReactNode;
  hint?: string;
  run: () => void;
}

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  comandos: Comando[];
  /** Acción libre cuando se escribe texto: p. ej. buscar licitaciones. */
  onBuscar?: (texto: string) => void;
  /** Resultados del servidor para el texto escrito (se consulta con retardo). */
  buscarRemoto?: (texto: string) => Promise<Comando[]>;
}

function sinTildes(texto: string): string {
  return texto.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

export function CommandPalette({ open, onClose, comandos, onBuscar, buscarRemoto }: CommandPaletteProps) {
  const [texto, setTexto] = useState('');
  const [activo, setActivo] = useState(0);
  // Los resultados remotos llevan el texto que los originó: solo se muestran
  // mientras siga siendo el texto actual.
  const [respuesta, setRespuesta] = useState<{ q: string; items: Comando[] }>({ q: '', items: [] });
  const remotos = useMemo(
    () => (respuesta.q === texto.trim() ? respuesta.items : []),
    [respuesta, texto],
  );
  const inputRef = useRef<InputRef>(null);

  const filtrados = useMemo(() => {
    const q = sinTildes(texto.trim());
    const locales = q ? comandos.filter((c) => sinTildes(c.label).includes(q)) : comandos;
    return [...locales, ...remotos];
  }, [comandos, texto, remotos]);

  const total = filtrados.length + (texto.trim() && onBuscar ? 1 : 0);

  useEffect(() => {
    const q = texto.trim();
    if (!buscarRemoto || q.length < 3) return;
    let vigente = true;
    const temporizador = setTimeout(() => {
      buscarRemoto(q)
        .then((items) => vigente && setRespuesta({ q, items }))
        .catch(() => vigente && setRespuesta({ q, items: [] }));
    }, 250);
    return () => {
      vigente = false;
      clearTimeout(temporizador);
    };
  }, [texto, buscarRemoto]);

  // Al abrir se limpia la búsqueda en el mismo render; el foco sí va en un efecto.
  const [abiertoPrevio, setAbiertoPrevio] = useState(open);
  if (abiertoPrevio !== open) {
    setAbiertoPrevio(open);
    if (open) {
      setTexto('');
      setActivo(0);
    }
  }

  useEffect(() => {
    if (!open) return;
    const id = setTimeout(() => inputRef.current?.focus(), 50);
    return () => clearTimeout(id);
  }, [open]);

  const ejecutar = (indice: number) => {
    const comando = filtrados[indice];
    if (comando) comando.run();
    else if (onBuscar && texto.trim()) onBuscar(texto.trim());
    onClose();
  };

  const onKeyDown = (evento: React.KeyboardEvent) => {
    if (evento.key === 'ArrowDown') {
      evento.preventDefault();
      setActivo((i) => (total ? (i + 1) % total : 0));
    } else if (evento.key === 'ArrowUp') {
      evento.preventDefault();
      setActivo((i) => (total ? (i - 1 + total) % total : 0));
    } else if (evento.key === 'Enter') {
      evento.preventDefault();
      ejecutar(activo);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={onClose}
      footer={null}
      closable={false}
      destroyOnHidden
      width={560}
      className="cmdk"
      styles={{ body: { padding: 0 } }}
    >
      <div data-testid="cmdk">
      <Input
        ref={inputRef}
        variant="borderless"
        size="large"
        prefix={<SearchOutlined />}
        placeholder="Ir a una sección o buscar licitaciones…"
        value={texto}
        onChange={(e) => {
          setTexto(e.target.value);
          setActivo(0);
        }}
        onKeyDown={onKeyDown}
        className="cmdk__input"
      />
      <ul className="cmdk__list" role="listbox">
        {filtrados.map((comando, i) => (
          <li
            key={comando.key}
            role="option"
            aria-selected={i === activo}
            className={`cmdk__item${i === activo ? ' is-active' : ''}`}
            onMouseEnter={() => setActivo(i)}
            onClick={() => ejecutar(i)}
          >
            <span className="cmdk__icon">{comando.icon}</span>
            <span>{comando.label}</span>
            {comando.hint && <span className="cmdk__hint">{comando.hint}</span>}
          </li>
        ))}
        {texto.trim() && onBuscar && (
          <li
            role="option"
            aria-selected={activo === filtrados.length}
            className={`cmdk__item${activo === filtrados.length ? ' is-active' : ''}`}
            onMouseEnter={() => setActivo(filtrados.length)}
            onClick={() => ejecutar(filtrados.length)}
          >
            <span className="cmdk__icon">
              <SearchOutlined />
            </span>
            <span>Buscar licitaciones: “{texto.trim()}”</span>
          </li>
        )}
        {total === 0 && <li className="cmdk__empty">Sin resultados</li>}
      </ul>
      </div>
    </Modal>
  );
}
