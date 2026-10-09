import { BLOCK_LABELS } from "../lib/blocks";
import type { BlockType } from "../lib/types";

const TYPES: BlockType[] = ["song", "reading", "title", "text", "supper"];

export default function TemplateMenu({ onAdd, disabled }: { onAdd: (t: BlockType) => void; disabled?: boolean }) {
  return (
    <div className="flex flex-wrap gap-2">
      {TYPES.map((t) => (
        <button
          key={t}
          type="button"
          disabled={disabled}
          title={disabled ? "Aguarde sincronização" : undefined}
          className="rounded-md border border-stone-300 bg-white px-3 py-1 text-sm hover:border-olive-400 hover:bg-olive-100 disabled:opacity-40"
          onClick={() => onAdd(t)}
        >
          + {BLOCK_LABELS[t]}
        </button>
      ))}
    </div>
  );
}
