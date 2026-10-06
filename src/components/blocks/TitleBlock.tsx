import type { TitleBlock } from "../../lib/types";

const inputCls =
  "w-full rounded-md border border-stone-300 bg-white px-2 py-1 text-sm focus:border-olive-600 focus:outline-none";

export default function TitleBlockEditor({
  block,
  onChange,
}: {
  block: TitleBlock;
  onChange: (b: TitleBlock) => void;
}) {
  return (
    <div className="space-y-2">
      <input
        className={inputCls}
        placeholder="Título (ex. ORAÇÃO COM AS CRIANÇAS)"
        value={block.title}
        onChange={(e) => onChange({ ...block, title: e.target.value })}
      />
      <input
        className={inputCls}
        placeholder="Subtítulo (ex. até 9 anos)"
        value={block.subtitle ?? ""}
        onChange={(e) => onChange({ ...block, subtitle: e.target.value })}
      />
    </div>
  );
}
