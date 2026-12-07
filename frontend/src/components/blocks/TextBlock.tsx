import type { SupperBlock, TextBlock } from "../../lib/types";

const inputCls =
  "w-full rounded-md border border-stone-300 bg-white px-2 py-1 text-sm focus:border-olive-600 focus:outline-none";

export function TextBlockEditor({
  block,
  onChange,
}: {
  block: TextBlock;
  onChange: (b: TextBlock) => void;
}) {
  const closed = block.closed ?? false;

  if (closed && (block.title || block.subtitle || block.body)) {
    return (
      <div className="space-y-1">
        {(block.subtitle || block.title) && (
          <div className="whitespace-pre-line text-sm font-medium">{block.title || block.subtitle}</div>
        )}
        <div className="rounded-md bg-stone-50 px-2 py-1 text-sm text-stone-700">
          {block.body || "(sem texto)"}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <input
        className={inputCls}
        placeholder="Subtítulo (ex. até 9 anos)"
        value={block.subtitle ?? ""}
        onChange={(e) => onChange({ ...block, subtitle: e.target.value })}
      />
      <textarea
        className={`${inputCls} min-h-16`}
        placeholder="Título (ex. ORAÇÃO COM AS CRIANÇAS)"
        rows={2}
        value={block.title ?? ""}
        onChange={(e) => onChange({ ...block, title: e.target.value })}
      />
      <textarea
        className={`${inputCls} min-h-20`}
        placeholder="Texto (ex. Pai Nosso, Credo, avisos)"
        value={block.body}
        onChange={(e) => onChange({ ...block, body: e.target.value })}
      />
    </div>
  );
}

export function SupperBlockEditor({
  block,
  onChange,
}: {
  block: SupperBlock;
  onChange: (b: SupperBlock) => void;
}) {
  const closed = block.closed ?? false;

  if (closed && block.notes) {
    return (
      <div className="flex items-center gap-2">
        <span className="flex-1 truncate rounded-md bg-olive-100 px-2 py-1 text-sm text-olive-900">
          {block.notes}
        </span>
      </div>
    );
  }

  return (
    <input
      className={inputCls}
      placeholder="Observação (opcional)"
      value={block.notes ?? ""}
      onChange={(e) => onChange({ ...block, notes: e.target.value })}
    />
  );
}
