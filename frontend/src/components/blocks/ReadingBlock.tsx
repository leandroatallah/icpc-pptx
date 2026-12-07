import type { ReadingBlock } from "../../lib/types";

const inputCls =
  "w-full rounded-md border border-stone-300 bg-white px-2 py-1 text-sm focus:border-olive-600 focus:outline-none";

export default function ReadingBlockEditor({
  block,
  onChange,
}: {
  block: ReadingBlock;
  onChange: (b: ReadingBlock) => void;
}) {
  const closed = block.closed ?? false;

  if (closed && block.reference) {
    return (
      <div className="flex items-center gap-2">
        <span className="flex-1 truncate rounded-md bg-olive-100 px-2 py-1 text-sm text-olive-900">
          {block.reference}
        </span>
      </div>
    );
  }

  return (
    <input
      className={inputCls}
      placeholder="Referência (ex. Rm 8:28-30)"
      value={block.reference}
      onChange={(e) => onChange({ ...block, reference: e.target.value })}
    />
  );
}
