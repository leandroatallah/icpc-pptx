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
import { BLOCK_LABELS } from "../lib/blocks";
import type { Block, SongCatalogEntry } from "../lib/types";
import SongBlockEditor from "./blocks/SongBlock";
import ReadingBlockEditor from "./blocks/ReadingBlock";
import TitleBlockEditor from "./blocks/TitleBlock";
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
    case "title":
      return <TitleBlockEditor block={block} onChange={onChange} />;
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
        {block.type === "song" && block.isKids && (
          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
            Infantil
          </span>
        )}
        <span className="ml-auto flex gap-1">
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
}: {
  children: ReactNode;
  title: string;
  disabled?: boolean;
  onClick: () => void;
  danger?: boolean;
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
      }`}
    >
      {children}
    </button>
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
        <ul className="space-y-3">
          {program.map((b, i) => (
            <SortableCard
              key={b.id}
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
          ))}
          {program.length === 0 && (
            <li className="rounded-lg border border-dashed border-stone-300 p-6 text-center text-sm text-stone-500">
              Nenhum bloco. Adicione abaixo.
            </li>
          )}
        </ul>
      </SortableContext>
    </DndContext>
  );
}
