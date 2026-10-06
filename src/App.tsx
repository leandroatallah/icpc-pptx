import { useEffect, useMemo, useState } from "react";
import ConfigLoader from "./components/ConfigLoader";
import IssuesModal from "./components/IssuesModal";
import ProgramEditor from "./components/ProgramEditor";
import ProgramSummary from "./components/ProgramSummary";
import ResultModal from "./components/ResultModal";
import TemplateMenu from "./components/TemplateMenu";
import { buildLegacyConfig, buildNewConfig, toJson } from "./lib/buildConfig";
import { createBlock, emptyForm } from "./lib/blocks";
import { loadCatalog } from "./lib/catalog";
import { copyText, downloadFile } from "./lib/download";
import { loadDraft, saveDraft } from "./lib/storage";
import type { BlockType, FormState, SongCatalogEntry } from "./lib/types";
import { collectIssues, validateBlock, validateFormFields } from "./lib/validation";
import { week18Example } from "./lib/week18Example";

export default function App() {
  const [state, setState] = useState<FormState>(() => loadDraft() ?? emptyForm());
  const [catalog, setCatalog] = useState<SongCatalogEntry[]>([]);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [issuesOpen, setIssuesOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    loadCatalog().then(setCatalog).catch((e: unknown) => {
      setCatalogError(e instanceof Error ? e.message : "Erro desconhecido");
    });
  }, []);

  useEffect(() => {
    saveDraft(state);
  }, [state]);

  const catalogIds = useMemo(
    () => new Set(catalog.map((e) => String(e.id))),
    [catalog],
  );
  const issues = useMemo(() => collectIssues(state, catalogIds), [state, catalogIds]);
  const fieldErrors = useMemo(() => validateFormFields(state), [state]);
  const titleError = fieldErrors.find((e) => e.key === "title")?.message;
  const blockErrors = useMemo(() => {
    const map: Record<string, string[]> = {};
    for (const b of state.program) {
      const msgs = validateBlock(b, catalogIds);
      if (msgs.length > 0) map[b.id] = msgs;
    }
    return map;
  }, [state.program, catalogIds]);
  const newJson = useMemo(() => toJson(buildNewConfig(state)), [state]);
  const legacyJson = useMemo(() => toJson(buildLegacyConfig(state)), [state]);

  const addBlock = (type: BlockType) =>
    setState((s) => ({ ...s, program: [...s.program, createBlock(type)] }));

  const copyLegacy = async () => {
    await copyText(legacyJson);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="min-h-screen pb-20">
      <header className="border-b border-stone-200 border-t-4 border-t-olive-600 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-3">
          <h1 className="text-lg font-semibold">
            ICPC — Gerador de Config (PPTX)
          </h1>
          <span className="ml-auto flex gap-2">
            <button
              type="button"
              className="rounded-md border border-stone-300 bg-white px-3 py-1 text-sm hover:bg-stone-100"
              onClick={() => setState(week18Example())}
            >
              Repor exemplo da semana 18
            </button>
          </span>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-4 px-4 py-4 lg:grid-cols-[1fr_20rem]">
        <section className="space-y-4">
          <ConfigLoader
            onLoad={setState}
            hasProgress={state.program.length > 0 || state.title.trim() !== "" || state.supper}
          />
          <div className="rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
            <div className="grid gap-3">
              <label className="block text-sm">
                <span className="mb-1 block font-medium">Título</span>
                <input
                  aria-invalid={!!titleError}
                  className={`w-full rounded-md border px-2 py-1 focus:outline-none ${
                    titleError
                      ? "border-red-500 bg-red-50"
                      : "border-stone-300 focus:border-olive-600"
                  }`}
                  placeholder="ex. 18º Domingo após o Pentecoste"
                  value={state.title}
                  onChange={(e) =>
                    setState((s) => ({ ...s, title: e.target.value }))
                  }
                />
              </label>
            </div>
            <label className="mt-3 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={state.supper}
                onChange={(e) =>
                  setState((s) => ({ ...s, supper: e.target.checked }))
                }
              />
              <span className="font-medium">Celebração da Ceia</span>
            </label>
          </div>

          {catalogError && (
            <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              Catálogo indisponível: {catalogError}
            </p>
          )}

          <ProgramEditor
            program={state.program}
            catalog={catalog}
            blockErrors={blockErrors}
            onChange={(program) => setState((s) => ({ ...s, program }))}
          />

          <div className="rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
            <p className="mb-2 text-sm font-medium">+ Adicionar bloco</p>
            <TemplateMenu onAdd={addBlock} />
          </div>
        </section>

        <div>
          <div className="lg:sticky lg:top-4">
            <ProgramSummary state={state} catalog={catalog} />
          </div>
        </div>
      </main>

      <footer className="fixed inset-x-0 bottom-0 z-40 border-t border-stone-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2 px-4 py-2">
          <span className="text-sm text-stone-600">
            {issues.length === 0 ? (
              <span className="font-medium text-olive-700">✓ Pronto para gerar</span>
            ) : (
              <button
                type="button"
                onClick={() => setIssuesOpen(true)}
                className="rounded-md bg-red-50 px-2 py-0.5 font-medium text-red-700 ring-1 ring-red-200 hover:bg-red-100"
                title="Ver pendências"
              >
                ⚠ {issues.length} {issues.length === 1 ? "pendência" : "pendências"} — ver
              </button>
            )}
            <span className="ml-2 text-stone-400">
              {state.program.length} {state.program.length === 1 ? "bloco" : "blocos"}
            </span>
          </span>
          <span className="ml-auto flex gap-2">
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-olive-100"
            >
              Pré-visualizar JSON
            </button>
            <button
              type="button"
              onClick={copyLegacy}
              className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-olive-100"
            >
              {copied ? "Copiado!" : "Copiar JSON"}
            </button>
            <button
              type="button"
              onClick={() => downloadFile("config.json", legacyJson)}
              className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800"
            >
              Baixar config.json
            </button>
          </span>
        </div>
      </footer>

      {modalOpen && (
        <ResultModal
          newJson={newJson}
          legacyJson={legacyJson}
          issueCount={issues.length}
          onClose={() => setModalOpen(false)}
        />
      )}
      {issuesOpen && (
        <IssuesModal issues={issues} onClose={() => setIssuesOpen(false)} />
      )}
    </div>
  );
}
