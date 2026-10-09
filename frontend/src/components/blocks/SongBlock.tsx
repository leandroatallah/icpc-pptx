import { useEffect, useMemo, useState } from "react";
import { searchCatalog } from "../../lib/catalog";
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

export default function SongBlockEditor({ block, catalog, onChange, disabled }: Props) {
  const selected = catalog.find((e) => String(e.id) === String(block.songId));
  const [query, setQuery] = useState(selected ? selected.title : "");
  // Open by default so options show without typing (empty query lists first entries).
  const [open, setOpen] = useState(block.songId === null);
  // Locked once a song is chosen; click "Trocar" to edit.
  const [editing, setEditing] = useState(block.songId === null);
  useEffect(() => {
    setEditing(block.songId === null);
  }, [block.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const matches = useMemo(
    () => searchCatalog(catalog, query),
    [catalog, query],
  );

  if (!block.isBlank && !editing && block.songId !== null) {
    return (
      <div className="flex items-center gap-2">
        <span className="min-w-0 flex-1 truncate rounded-md bg-olive-100 px-2 py-1 text-sm text-olive-900">
          ♪ {selected ? selected.title : "Cântico fora do catálogo"}
          {block.isKids && <span className="ml-1 text-amber-700">(Infantil)</span>}
        </span>
        <button
          type="button"
          disabled={disabled}
          className="shrink-0 rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100 disabled:opacity-40"
          onClick={() => {
            setQuery(selected ? selected.title : "");
            setEditing(true);
            setOpen(true);
          }}
        >
          Trocar
        </button>
      </div>
    );
  }

  if (block.isBlank) {
    const paragraphs = block.paragraphs ?? [""];
    const setParagraph = (i: number, value: string) => {
      const next = [...paragraphs];
      next[i] = value;
      onChange({ ...block, paragraphs: next });
    };
    return (
      <div className="space-y-2">
        <input
          className={inputCls}
          placeholder="Título do cântico em branco"
          value={block.customTitle ?? ""}
          onChange={(e) => onChange({ ...block, customTitle: e.target.value })}
        />
        {paragraphs.map((p, i) => (
          <div key={i} className="flex gap-2">
            <textarea
              className={`${inputCls} min-h-16 flex-1`}
              placeholder={`Parágrafo ${i + 1}`}
              value={p}
              onChange={(e) => setParagraph(i, e.target.value)}
            />
            <button
              type="button"
              className="self-start rounded-md px-2 py-1 text-sm text-red-700 hover:bg-red-50"
              title="Remover parágrafo"
              onClick={() =>
                onChange({
                  ...block,
                  paragraphs: paragraphs.filter((_, j) => j !== i),
                })
              }
            >
              ×
            </button>
          </div>
        ))}
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100"
            onClick={() => onChange({ ...block, paragraphs: [...paragraphs, ""] })}
          >
            + Adicionar parágrafo
          </button>
          <label className="flex items-center gap-1 text-sm">
            <input
              type="checkbox"
              checked={block.isKids}
              onChange={(e) => onChange({ ...block, isKids: e.target.checked })}
            />
            Infantil
          </label>
          <button
            type="button"
            className="text-sm text-stone-600 underline"
            onClick={() => onChange({ ...block, isBlank: false, songId: null })}
          >
            Buscar no catálogo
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
                  onClick={() => {
                    onChange({ ...block, songId: e.id });
                    setQuery(e.title);
                    setOpen(false);
                    setEditing(false);
                  }}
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
        <label className="flex items-center gap-1">
          <input
            type="checkbox"
            checked={block.isKids}
            onChange={(e) => onChange({ ...block, isKids: e.target.checked })}
          />
          Infantil
        </label>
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
            })
          }
        >
          Criar em branco
        </button>
      </div>
    </div>
  );
}
