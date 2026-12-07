import { useEffect, useMemo, useState } from "react";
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
import { searchCatalog } from "../../lib/catalog";
import { loadLyrics } from "../../lib/songs";
import type {
  SongBlock as SongBlockData,
  SongCatalogEntry,
} from "../../lib/types";

interface Props {
  block: SongBlockData;
  catalog: SongCatalogEntry[];
  onChange: (b: SongBlockData) => void;
  /** Desabilita busca/troca durante sync (catálogo em atualização). */
  disabled?: boolean;
}

const inputCls =
  "w-full rounded-md border border-stone-300 bg-white px-2 py-1 text-sm focus:border-olive-600 focus:outline-none";

function paragraphId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);
}

function SortableParagraph({
  id,
  index,
  value,
  onChange,
  onDuplicate,
  onRemove,
}: {
  id: string;
  index: number;
  value: string;
  onChange: (value: string) => void;
  onDuplicate: () => void;
  onRemove: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition } = useSortable({ id });
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className="flex items-start gap-2"
    >
      <button
        type="button"
        className="mt-1 cursor-grab touch-none rounded px-1 text-stone-400 hover:bg-stone-100"
        title={`Arrastar parágrafo ${index + 1}`}
        aria-label={`Arrastar parágrafo ${index + 1}`}
        {...attributes}
        {...listeners}
      >
        ⠿
      </button>
      <textarea
        className={`${inputCls} min-h-16 flex-1`}
        placeholder={`Parágrafo ${index + 1}`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      <button
        type="button"
        className="self-start rounded-md px-2 py-1 text-sm text-olive-800 hover:bg-olive-50"
        title="Duplicar parágrafo"
        aria-label={`Duplicar parágrafo ${index + 1}`}
        onClick={onDuplicate}
      >
        ⧉
      </button>
      <button
        type="button"
        className="self-start rounded-md px-2 py-1 text-sm text-red-700 hover:bg-red-50"
        title="Remover parágrafo"
        aria-label={`Remover parágrafo ${index + 1}`}
        onClick={onRemove}
      >
        ×
      </button>
    </div>
  );
}

/** Drag-and-drop paragraph list shared by blank and catalog songs. */
function ParagraphList({
  paragraphs,
  ids,
  onEdit,
  onReorder,
  onDuplicate,
  onRemove,
}: {
  paragraphs: string[];
  ids: string[];
  onEdit: (index: number, value: string) => void;
  onReorder: (from: number, to: number) => void;
  onDuplicate: (index: number) => void;
  onRemove: (index: number) => void;
}) {
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  return (
    <DndContext
      sensors={sensors}
      collisionDetection={closestCenter}
      onDragEnd={(event: DragEndEvent) => {
        const from = ids.findIndex((id) => id === event.active.id);
        const to = ids.findIndex((id) => id === event.over?.id);
        if (from < 0 || to < 0 || from === to) return;
        onReorder(from, to);
      }}
    >
      <SortableContext items={ids} strategy={verticalListSortingStrategy}>
        <div className="space-y-2">
          {paragraphs.map((p, i) => (
            <SortableParagraph
              key={ids[i]}
              id={ids[i]}
              index={i}
              value={p}
              onChange={(value) => onEdit(i, value)}
              onDuplicate={() => onDuplicate(i)}
              onRemove={() => onRemove(i)}
            />
          ))}
        </div>
      </SortableContext>
    </DndContext>
  );
}

export default function SongBlockEditor({ block, catalog, onChange, disabled }: Props) {
  const selected = catalog.find((e) => String(e.id) === String(block.songId));
  const [query, setQuery] = useState(selected ? selected.title : "");
  // Results list starts closed; it opens on focus/typing (or "Trocar").
  const [open, setOpen] = useState(false);
  // Catalog songs alternate between the search box and the paragraph editor.
  const [searching, setSearching] = useState(block.songId === null);
  const [paragraphIds, setParagraphIds] = useState(() =>
    (block.paragraphs ?? [""]).map(() => paragraphId()),
  );
  useEffect(() => {
    setSearching(block.songId === null);
  }, [block.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    setParagraphIds((ids) => {
      const count = (block.paragraphs ?? [""]).length;
      if (ids.length === count) return ids;
      return [...ids.slice(0, count), ...Array.from({ length: Math.max(0, count - ids.length) }, paragraphId)];
    });
  }, [block.paragraphs?.length, block.id]);
  const matches = useMemo(
    () => searchCatalog(catalog, query),
    [catalog, query],
  );

  const closed = block.closed ?? false;
  const paragraphs = block.paragraphs ?? [""];
  const isCatalogSong = !block.isBlank && block.songId !== null;
  const hasLyrics = isCatalogSong && Array.isArray(block.paragraphs);
  const showParagraphEditor = block.isBlank || (hasLyrics && !searching && !closed);

  const setParagraph = (i: number, value: string) => {
    const next = [...paragraphs];
    next[i] = value;
    onChange({ ...block, paragraphs: next, lyricsEdited: true });
  };
  const reorderParagraphs = (from: number, to: number) => {
    setParagraphIds(arrayMove(paragraphIds, from, to));
    onChange({ ...block, paragraphs: arrayMove(paragraphs, from, to), lyricsEdited: true });
  };
  const duplicateParagraph = (i: number) => {
    const next = [...paragraphs];
    next.splice(i + 1, 0, paragraphs[i]);
    const ids = [...paragraphIds];
    ids.splice(i + 1, 0, paragraphId());
    setParagraphIds(ids);
    onChange({ ...block, paragraphs: next, lyricsEdited: true });
  };
  const removeParagraph = (i: number) => {
    setParagraphIds(paragraphIds.filter((_, j) => j !== i));
    onChange({ ...block, paragraphs: paragraphs.filter((_, j) => j !== i), lyricsEdited: true });
  };
  const addParagraph = () => {
    setParagraphIds([...paragraphIds, paragraphId()]);
    onChange({ ...block, paragraphs: [...paragraphs, ""], lyricsEdited: true });
  };

  /** Pick a catalog song: load its lyrics into editable paragraphs. */
  const chooseSong = async (entry: SongCatalogEntry) => {
    setQuery(entry.title);
    setOpen(false);
    setSearching(false);
    let next: string[] = [""];
    try {
      const lyrics = await loadLyrics(String(entry.id));
      if (lyrics.paragraphs.length > 0) next = lyrics.paragraphs;
    } catch {
      // offline / unknown: leave one empty paragraph for manual filling
    }
    onChange({
      ...block,
      songId: entry.id,
      isBlank: false,
      closed: false,
      paragraphs: next,
      lyricsEdited: false,
    });
  };

  if (block.isBlank) {
    const hasContent = block.customTitle || paragraphs.some((p) => p);

    if (closed && hasContent) {
      return (
        <div className="space-y-1">
          {block.customTitle && (
            <div className="text-sm font-medium">{block.customTitle}</div>
          )}
          {block.paragraphs?.filter((p) => p).map((p, i) => (
            <div key={i} className="rounded-md bg-stone-50 px-2 py-1 text-sm text-stone-700">
              {p}
            </div>
          ))}
        </div>
      );
    }

    return (
      <div className="space-y-2">
        <input
          className={inputCls}
          placeholder="Título do cântico em branco"
          value={block.customTitle ?? ""}
          onChange={(e) => onChange({ ...block, customTitle: e.target.value })}
        />
        <ParagraphList
          paragraphs={paragraphs}
          ids={paragraphIds}
          onEdit={setParagraph}
          onReorder={reorderParagraphs}
          onDuplicate={duplicateParagraph}
          onRemove={removeParagraph}
        />
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100"
            onClick={addParagraph}
          >
            + Adicionar parágrafo
          </button>
          <button
            type="button"
            className="text-sm text-stone-600 underline"
            onClick={() => onChange({ ...block, isBlank: false, songId: null, closed: false, lyricsEdited: false })}
          >
            Buscar no catálogo
          </button>
        </div>
      </div>
    );
  }

  if (isCatalogSong && closed) {
    return (
      <div className="flex items-center gap-2">
        <span className="min-w-0 flex-1 truncate rounded-md bg-olive-100 px-2 py-1 text-sm text-olive-900">
          ♪ {selected ? selected.title : "Cântico fora do catálogo"}
        </span>
        <button
          type="button"
          disabled={disabled}
          className="shrink-0 rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100 disabled:opacity-40"
          onClick={() => {
            setQuery(selected ? selected.title : "");
            setSearching(true);
            setOpen(true);
            onChange({ ...block, closed: false });
          }}
        >
          Trocar
        </button>
      </div>
    );
  }

  if (showParagraphEditor) {
    return (
      <div className="space-y-2">
        <div className="flex items-center gap-2 text-sm">
          <span className="min-w-0 flex-1 truncate rounded-md bg-olive-100 px-2 py-1 text-olive-900">
            ♪ {selected ? selected.title : "Cântico fora do catálogo"}
          </span>
          <button
            type="button"
            disabled={disabled}
            className="shrink-0 rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100 disabled:opacity-40"
            onClick={() => {
              setQuery(selected ? selected.title : "");
              setSearching(true);
              setOpen(true);
            }}
          >
            Trocar
          </button>
        </div>
        <ParagraphList
          paragraphs={paragraphs}
          ids={paragraphIds}
          onEdit={setParagraph}
          onReorder={reorderParagraphs}
          onDuplicate={duplicateParagraph}
          onRemove={removeParagraph}
        />
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100"
            onClick={addParagraph}
          >
            + Adicionar parágrafo
          </button>
          <button
            type="button"
            disabled={disabled}
            className="text-sm text-stone-600 underline disabled:opacity-40"
            onClick={() =>
              onChange({
                ...block,
                isBlank: true,
                songId: null,
                customTitle: "",
                paragraphs: [""],
                closed: false,
                lyricsEdited: false,
              })
            }
          >
            Criar em branco
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="relative">
        <input
          className={inputCls}
          placeholder="Buscar cântico por título"
          value={query}
          disabled={disabled}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
        />
        {open && (
          <ul className="absolute z-10 max-h-44 w-full overflow-auto rounded-md border border-stone-300 bg-white shadow-lg">
            {matches.map((e) => (
              <li key={String(e.id)}>
                <button
                  type="button"
                  disabled={disabled}
                  className="flex w-full justify-between gap-2 px-2 py-1 text-left text-sm hover:bg-stone-100 disabled:opacity-40"
                  onMouseDown={(ev) => ev.preventDefault()}
                  onClick={() => void chooseSong(e)}
                >
                  <span>{e.title}</span>
                </button>
              </li>
            ))}
            {matches.length === 0 && (
              <li className="px-2 py-1 text-sm text-stone-500">
                Nenhum cântico encontrado.
              </li>
            )}
          </ul>
        )}
      </div>
      <div className="flex items-center gap-3 text-sm">
        <span className="text-stone-600">
          {selected
            ? `Selecionado: ${selected.title}`
            : "Nenhum cântico selecionado."}
        </span>
        <button
          type="button"
          disabled={disabled}
          className="text-stone-600 underline disabled:opacity-40"
          onClick={() =>
            onChange({
              ...block,
              isBlank: true,
              songId: null,
              customTitle: "",
              paragraphs: [""],
              closed: false,
              lyricsEdited: false,
            })
          }
        >
          Criar em branco
        </button>
      </div>
    </div>
  );
}
