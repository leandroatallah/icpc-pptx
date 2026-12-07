import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import type { ReactNode } from "react";
import { Fragment, useEffect, useRef, useState } from "react";
import { BLOCK_LABELS, BLOCK_PRESETS, createBlock, createPreset } from "../lib/blocks";
import type { Block, BlockType, SongCatalogEntry } from "../lib/types";
import SongBlockEditor from "./blocks/SongBlock";
import ReadingBlockEditor from "./blocks/ReadingBlock";
import {
  SupperBlockEditor,
  TextBlockEditor,
} from "./blocks/TextBlock";

interface Props {
  program: Block[];
  catalog: SongCatalogEntry[];
  /** block.id -> inline messages */
  blockErrors: Record<string, string[]>;
  onChange: (program: Block[]) => void;
  /** Trava busca de cânticos durante sync. */
  disabled?: boolean;
}

function BlockEditor({
  block,
  catalog,
  onChange,
  disabled,
}: {
  block: Block;
  catalog: SongCatalogEntry[];
  onChange: (b: Block) => void;
  disabled?: boolean;
}) {
  switch (block.type) {
    case "song":
      return (
        <SongBlockEditor
          block={block}
          catalog={catalog}
          onChange={onChange}
          disabled={disabled}
        />
      );
    case "reading":
      return <ReadingBlockEditor block={block} onChange={onChange} />;
    case "text":
      return <TextBlockEditor block={block} onChange={onChange} />;
    case "supper":
      return <SupperBlockEditor block={block} onChange={onChange} />;
  }
}

function SortableCard({
  block,
  index,
  total,
  catalog,
  errors,
  disabled,
  onChange,
  onMove,
  onRemove,
}: {
  block: Block;
  index: number;
  total: number;
  catalog: SongCatalogEntry[];
  errors: string[];
  disabled?: boolean;
  onChange: (b: Block) => void;
  onMove: (from: number, to: number) => void;
  onRemove: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition } =
    useSortable({ id: block.id });
  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };
  const invalid = errors.length > 0;
  const closed = block.closed ?? false;
  const hasContent = block.type === "song"
    ? block.songId !== null || block.isBlank
    : block.type === "reading"
    ? block.reference !== ""
    : block.type === "text"
    ? block.title !== "" || block.subtitle !== "" || block.body !== ""
    : block.notes !== "";
  return (
    <li
      ref={setNodeRef}
      style={style}
      aria-invalid={invalid}
      className={`rounded-lg border bg-white p-3 shadow-sm ${
        invalid ? "border-red-400 ring-1 ring-red-200" : "border-stone-300"
      }`}
    >
      <div className="mb-2 flex items-center gap-2">
        <button
          type="button"
          className="cursor-grab touch-none rounded px-1 text-stone-400 hover:bg-stone-100"
          title="Arrastar para reordenar"
          {...attributes}
          {...listeners}
        >
          ⠿
        </button>
        <span className="rounded-full bg-stone-200 px-2 py-0.5 text-xs font-medium">
          {index + 1} · {BLOCK_LABELS[block.type]}
        </span>

        <span className="ml-auto flex gap-1">
          {closed && hasContent ? (
            <CardButton
              title="Editar"
              disabled={disabled}
              onClick={() => onChange({ ...block, closed: false })}
            >
              Editar
            </CardButton>
          ) : (
            <CardButton
              title="Confirmar"
              disabled={disabled || !hasContent}
              onClick={() => onChange({ ...block, closed: true })}
              className="border-olive-300 text-olive-700 hover:bg-olive-50"
            >
              Confirmar
            </CardButton>
          )}
          <CardButton
            title="Subir"
            disabled={index === 0}
            onClick={() => onMove(index, index - 1)}
          >
            ↑
          </CardButton>
          <CardButton
            title="Descer"
            disabled={index === total - 1}
            onClick={() => onMove(index, index + 1)}
          >
            ↓
          </CardButton>
          <CardButton title="Remover" onClick={onRemove} danger>
            Remover
          </CardButton>
        </span>
      </div>
      <BlockEditor block={block} catalog={catalog} onChange={onChange} disabled={disabled} />
    </li>
  );
}

function CardButton({
  children,
  title,
  disabled,
  onClick,
  danger,
  className,
}: {
  children: ReactNode;
  title: string;
  disabled?: boolean;
  onClick: () => void;
  danger?: boolean;
  className?: string;
}) {
  return (
    <button
      type="button"
      title={title}
      disabled={disabled}
      onClick={onClick}
      className={`rounded-md border px-2 py-0.5 text-xs disabled:opacity-40 ${
        danger
          ? "border-red-200 text-red-700 hover:bg-red-50"
          : "border-stone-300 hover:bg-stone-100"
      } ${className ?? ""}`}
    >
      {children}
    </button>
  );
}

const INSERT_TYPES: BlockType[] = ["song", "reading", "text", "supper"];

function InsertSlot({
  onPick,
  disabled,
}: {
  onPick: (b: Block) => void;
  disabled?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open ]);

  if (disabled) return <div className="h-1" aria-hidden="true" />;
  return (
    <div ref={ref} className="group relative flex h-6 items-center justify-center focus-within:opacity-100">
      <div
        aria-hidden="true"
        className={`absolute inset-x-2 top-1/2 -translate-y-1/2 border-t border-dashed border-olive-400 transition-opacity ${
          open ? "opacity-100" : "opacity-25 group-hover:opacity-100"
        }`}
      />
      <button
        type="button"
        title="Adicionar bloco aqui"
        aria-label="Adicionar bloco aqui"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={`relative z-10 flex h-6 w-6 cursor-pointer items-center justify-center rounded-full border border-olive-400 bg-white text-base font-medium leading-none text-olive-700 shadow-sm transition-opacity hover:bg-olive-100 focus-visible:opacity-100 ${
          open ? "opacity-100" : "opacity-25 group-hover:opacity-100 focus:opacity-100"
        }`}
      >
        +
      </button>
      {open && (
        <div className="absolute left-1/2 top-6 z-20 flex max-w-[90vw] -translate-x-1/2 flex-wrap justify-center gap-1 rounded-lg border border-stone-200 bg-white p-1 opacity-100 shadow-lg">
          {INSERT_TYPES.map((t) => (
            <button
              key={t}
              type="button"
              title={BLOCK_LABELS[t]}
              onClick={() => {
                onPick(createBlock(t, false));
                setOpen(false);
              }}
              className="whitespace-nowrap rounded-md px-2 py-1 text-xs hover:bg-olive-100 hover:text-olive-800"
            >
              + {BLOCK_LABELS[t]}
            </button>
          ))}
          {BLOCK_PRESETS.map((p) => (
            <button
              key={p.key}
              type="button"
              title={p.hint}
              onClick={() => {
                onPick(createPreset(p.key));
                setOpen(false);
              }}
              className="whitespace-nowrap rounded-md border border-dashed border-olive-300 px-2 py-1 text-xs text-olive-800 hover:bg-olive-100"
            >
              + {p.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ProgramEditor({ program, catalog, blockErrors, onChange, disabled }: Props) {
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const handleDragEnd = (e: DragEndEvent) => {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const from = program.findIndex((b) => b.id === active.id);
    const to = program.findIndex((b) => b.id === over.id);
    if (from >= 0 && to >= 0) onChange(arrayMove(program, from, to));
  };

  const move = (from: number, to: number) => {
    if (to < 0 || to >= program.length) return;
    onChange(arrayMove(program, from, to));
  };

  const insertAt = (index: number, block: Block) => {
    onChange([
      ...program.slice(0, index),
      block,
      ...program.slice(index),
    ]);
  };

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      onDragEnd={handleDragEnd}
    >
      <SortableContext
        items={program.map((b) => b.id)}
        strategy={verticalListSortingStrategy}
      >
        <ul className="flex flex-col gap-1">
          {program.map((b, i) => (
            <Fragment key={b.id}>
              <li aria-hidden="true" className="list-none">
                <InsertSlot onPick={(t) => insertAt(i, t)} disabled={disabled} />
              </li>
            <SortableCard
              block={b}
              index={i}
              total={program.length}
              catalog={catalog}
              errors={blockErrors[b.id] ?? []}
              disabled={disabled}
              onChange={(nb) =>
                onChange(program.map((x) => (x.id === b.id ? nb : x)))
              }
              onMove={move}
              onRemove={() => onChange(program.filter((x) => x.id !== b.id))}
            />
            </Fragment>
          ))}
          {program.length === 0 ? (
            <li className="rounded-lg border border-dashed border-stone-300 p-6 text-center text-sm text-stone-500">
              Nenhum bloco. Adicione abaixo.
            </li>
          ) : (
            <li aria-hidden="true" className="list-none">
              <InsertSlot onPick={(t) => insertAt(program.length, t)} disabled={disabled} />
            </li>
          )}
        </ul>
      </SortableContext>
    </DndContext>
  );
}
