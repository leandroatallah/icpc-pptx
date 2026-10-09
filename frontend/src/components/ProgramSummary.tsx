import { BLOCK_LABELS } from "../lib/blocks";
import type { Block, FormState, SongCatalogEntry } from "../lib/types";

function describe(b: Block, catalog: SongCatalogEntry[]): string {
  switch (b.type) {
    case "song": {
      if (b.isBlank) return `${b.customTitle?.trim() || "Sem título"} (em branco)`;
      const found = catalog.find((e) => String(e.id) === String(b.songId));
      return found ? found.title : "Cântico fora do catálogo";
    }
    case "reading":
      return b.reference.trim() || "Sem referência";
    case "title":
      return b.title.trim() || "Sem título";
    case "text":
      return b.title?.trim() || b.body.slice(0, 40).trim() || "Texto vazio";
    case "supper":
      return b.notes?.trim() || "Ceia";
  }
}

export default function ProgramSummary({
  state,
  catalog,
}: {
  state: FormState;
  catalog: SongCatalogEntry[];
}) {
  const total = state.program.length;
  return (
    <aside className="space-y-3 rounded-lg border border-stone-300 bg-white p-3 text-sm shadow-sm">
      <h2 className="font-semibold">
        Resumo · {total} {total === 1 ? "bloco" : "blocos"}
      </h2>
      <ol className="max-h-[50vh] space-y-1 overflow-auto border-t border-stone-200 pt-2">
        {state.program.map((b, i) => (
          <li key={b.id} className="flex gap-2">
            <span className="w-6 shrink-0 text-right text-stone-400">{i + 1}.</span>
            <span className="min-w-0">
              <span className="mr-1 rounded bg-olive-100 px-1 text-xs font-medium text-olive-900">
                {BLOCK_LABELS[b.type]}
              </span>
              <span className="break-words text-stone-700">{describe(b, catalog)}</span>
            </span>
          </li>
        ))}
        {state.program.length === 0 && (
          <li className="text-stone-500">Nenhum bloco.</li>
        )}
      </ol>
    </aside>
  );
}
