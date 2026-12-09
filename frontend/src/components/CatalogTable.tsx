export interface CatalogRow {
  id: string | number;
  title: string;
}

interface Props {
  rows: CatalogRow[];
  /** Id em carregamento (botão vira "Carregando…"). */
  loadingId?: string | null;
  /** Id com pré-visualização em geração (botão vira "Gerando…"). */
  previewLoadingId?: string | null;
  /** Desabilita ações (ex. sincronizando). */
  disabled?: boolean;
  emptyLabel: string;
  onEdit: (id: string | number) => void;
  /** Ação opcional: abre o item em pré-visualização de slides. */
  onPreview?: (id: string | number) => void;
}

/** Tabela base de admin: # | Código | Título | Ação. */
export default function CatalogTable({
  rows,
  loadingId,
  previewLoadingId,
  disabled,
  emptyLabel,
  onEdit,
  onPreview,
}: Props) {
  return (
    <div className="mt-3 overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-stone-300 text-stone-600">
            <th className="w-10 px-2 py-2 text-right">#</th>
            <th className="px-2 py-2">Código</th>
            <th className="px-2 py-2">Título</th>
            <th className="px-2 py-2 text-right">Ação</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((e, i) => {
            const id = String(e.id);
            const loading = loadingId === id;
            const previewing = previewLoadingId === id;
            return (
              <tr key={id} className="border-b border-stone-100">
                <td className="whitespace-nowrap px-2 py-2 text-right tabular-nums text-stone-500">
                  {i + 1}
                </td>
                <td className="whitespace-nowrap px-2 py-2">{e.id}</td>
                <td className="px-2 py-2">{e.title}</td>
                <td className="px-2 py-2 text-right">
                  <span className="inline-flex gap-2">
                    {onPreview && (
                      <button
                        type="button"
                        disabled={disabled || previewing}
                        title="Visualizar em slides"
                        className="whitespace-nowrap rounded-md border border-stone-300 px-2 py-1 text-xs hover:bg-stone-100 disabled:opacity-40"
                        onClick={() => onPreview(e.id)}
                      >
                        {previewing ? "Gerando…" : "Visualizar"}
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={disabled || loading}
                      className="whitespace-nowrap rounded-md border border-stone-300 px-2 py-1 text-xs hover:bg-stone-100 disabled:opacity-40"
                      onClick={() => onEdit(e.id)}
                    >
                      {loading ? "Carregando…" : "Editar"}
                    </button>
                  </span>
                </td>
              </tr>
            );
          })}
          {rows.length === 0 && (
            <tr>
              <td colSpan={4} className="px-2 py-4 text-center text-stone-500">
                {emptyLabel}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
