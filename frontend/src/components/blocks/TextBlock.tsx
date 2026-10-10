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
  return (
    <div className="space-y-2">
      <input
        className={inputCls}
        placeholder="Subtítulo (ex. até 9 anos)"
        value={block.subtitle ?? ""}
        onChange={(e) => onChange({ ...block, subtitle: e.target.value })}
      />
      <input
        className={inputCls}
        placeholder="Título (ex. ORAÇÃO COM AS CRIANÇAS)"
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
  return (
    <input
      className={inputCls}
      placeholder="Observação (opcional)"
      value={block.notes ?? ""}
      onChange={(e) => onChange({ ...block, notes: e.target.value })}
    />
  );
}
