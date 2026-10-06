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
  return (
    <input
      className={inputCls}
      placeholder="Referência (ex. Rm 8:28-30)"
      value={block.reference}
      onChange={(e) => onChange({ ...block, reference: e.target.value })}
    />
  );
}
