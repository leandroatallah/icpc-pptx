import { BLOCK_LABELS, BLOCK_PRESETS } from "../lib/blocks";
import type { BlockType } from "../lib/types";

const TYPES: BlockType[] = ["song", "reading", "text", "supper"];

export default function TemplateMenu({
  onAdd,
  onAddPreset,
  disabled,
}: {
  onAdd: (t: BlockType) => void;
  onAddPreset: (key: string) => void;
  disabled?: boolean;
}) {
  return (
    <div className="space-y-2">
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
      <div className="flex flex-wrap gap-2">
        {BLOCK_PRESETS.map((p) => (
          <button
            key={p.key}
            type="button"
            disabled={disabled}
            title={disabled ? "Aguarde sincronização" : p.hint}
            className="rounded-md border border-dashed border-olive-400 bg-olive-50 px-3 py-1 text-sm text-olive-800 hover:bg-olive-100 disabled:opacity-40"
            onClick={() => onAddPreset(p.key)}
          >
            + {p.label}
          </button>
        ))}
      </div>
    </div>
  );
}
