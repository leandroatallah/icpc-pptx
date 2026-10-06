import { BLOCK_LABELS } from "../lib/blocks";
import type { Block, FormState, SongCatalogEntry } from "../lib/types";

function describe(b: Block, catalog: SongCatalogEntry[]): string {
  switch (b.type) {
    case "song": {
      if (b.isBlank) return `${b.customTitle?.trim() || "Sem título"} (em branco)`;
      const found = catalog.find((e) => String(e.id) === String(b.songId));
      return found ? `${found.title} (#${found.id})` : `ID ${String(b.songId)} (fora do catálogo)`;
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
  const songs = state.program.filter((b) => b.type === "song");
  const kids = songs.filter((b) => b.isKids).length;
  const readings = state.program.filter((b) => b.type === "reading").length;

  return (
    <aside className="space-y-3 rounded-lg border border-stone-300 bg-white p-3 text-sm shadow-sm">
      <h2 className="font-semibold">Resumo</h2>
      <dl className="space-y-1">
        <div className="flex justify-between gap-2">
          <dt className="text-stone-500">Título</dt>
          <dd className="text-right font-medium">{state.title || "—"}</dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt className="text-stone-500">Ceia</dt>
          <dd className="font-medium">{state.supper ? "Sim" : "Não"}</dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt className="text-stone-500">Cânticos</dt>
          <dd className="font-medium">
            {songs.length} {kids > 0 && <span className="text-stone-500">({kids} infantil)</span>}
          </dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt className="text-stone-500">Leituras</dt>
          <dd className="font-medium">{readings}</dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt className="text-stone-500">Blocos</dt>
          <dd className="font-medium">{state.program.length}</dd>
        </div>
      </dl>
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
