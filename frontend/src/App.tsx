import { useEffect, useMemo, useState } from "react";
import { onAuthStateChanged, signOut, type User } from "firebase/auth";
import ConfigLoader from "./components/ConfigLoader";
import IssuesModal from "./components/IssuesModal";
import LoginForm from "./components/LoginForm";
import ProgramEditor from "./components/ProgramEditor";
import ProgramSummary from "./components/ProgramSummary";
import ResultModal from "./components/ResultModal";
import PptxPreviewModal, { type PptxPreviewData } from "./components/PptxPreviewModal";
import SongAdmin from "./components/SongAdmin";
import TextAdmin from "./components/TextAdmin";
import TemplateMenu from "./components/TemplateMenu";
import ImportarPdf from "./pages/ImportarPdf";
import { buildConfig, toJson } from "./lib/buildConfig";
import { createBlock, createPreset, emptyForm } from "./lib/blocks";
import { clearCatalogCache, loadCatalog } from "./lib/catalog";
import { firebaseConfigured, getFirebaseAuth } from "./lib/firebase";
import { downloadBlob, generatePptx } from "./lib/generatePptx";
import { loadRuntimeConfig } from "./lib/runtimeConfig";
import { loadDraft, saveDraft } from "./lib/storage";
import type { BlockType, FormState, SongCatalogEntry } from "./lib/types";
import { collectIssues, validateBlock, validateFormFields } from "./lib/validation";

/** Build-time feature flags. Unset => enabled (local dev); Docker sets 0 for Stage 1. */
const ADMIN_ENABLED = import.meta.env.VITE_ENABLE_ADMIN !== "0";
const PDF_ENABLED = import.meta.env.VITE_ENABLE_PDF_IMPORT !== "0";

export default function App() {
  const [state, setState] = useState<FormState>(() => loadDraft() ?? emptyForm());
  const [catalog, setCatalog] = useState<SongCatalogEntry[]>([]);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [issuesOpen, setIssuesOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [pptxError, setPptxError] = useState<string | null>(null);
  const [pptxResult, setPptxResult] = useState<string | null>(null);
  const [preview, setPreview] = useState<PptxPreviewData | null>(null);
  const [view, setView] = useState<"culto" | "canticos" | "textos" | "importar-pdf">("culto");
  // null = ainda não consultado; fallback para a flag de build se o backend falhar.
  const [pdfEnabled, setPdfEnabled] = useState<boolean | null>(null);

  const navClasses = (active: boolean) =>
    `rounded-md px-3 py-1 text-sm font-medium transition-colors ${
      active
        ? "bg-olive-100 text-olive-800"
        : "border border-stone-300 bg-white text-stone-600 hover:bg-stone-100"
    }`;
  const [confirmClear, setConfirmClear] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [authReady, setAuthReady] = useState(false);

  useEffect(() => {
    const auth = getFirebaseAuth();
    if (!auth) {
      setAuthReady(true);
      return;
    }
    return onAuthStateChanged(auth, (u) => {
      setUser(u);
      setAuthReady(true);
    });
  }, []);

  useEffect(() => {
    loadCatalog().then(setCatalog).catch((e: unknown) => {
      setCatalogError(e instanceof Error ? e.message : "Erro desconhecido");
    });
  }, []);

  useEffect(() => {
    loadRuntimeConfig()
      .then((runtime) => setPdfEnabled(runtime.pdfEnabled))
      .catch(() => setPdfEnabled(PDF_ENABLED));
  }, []);

  const refreshCatalog = () => {
    clearCatalogCache();
    loadCatalog().then(setCatalog).catch((e: unknown) => {
      setCatalogError(e instanceof Error ? e.message : "Erro desconhecido");
    });
  };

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
  const config = useMemo(() => buildConfig(state), [state]);
  const json = useMemo(() => toJson(config), [config]);

  const addBlock = (type: BlockType) =>
    setState((s) => ({ ...s, program: [...s.program, createBlock(type)] }));

  const addPreset = (key: string) =>
    setState((s) => ({ ...s, program: [...s.program, createPreset(key)] }));

  const generateAndPreviewPptx = async () => {
    if (generating) return;
    if (issues.length > 0) {
      setIssuesOpen(true);
      return;
    }
    setGenerating(true);
    setPptxError(null);
    setPptxResult(null);
    try {
      const { blob, filename, slides, warnings } = await generatePptx(config);
      setPreview({ blob, filename, slides, warnings });
      const parts = [`${filename}`, slides !== null ? `${slides} slides` : null].filter(Boolean);
      setPptxResult(warnings.length > 0 ? `${parts.join(" · ")} — avisos: ${warnings.join(" | ")}` : parts.join(" · "));
    } catch (e: unknown) {
      setPptxError(e instanceof Error ? e.message : "Falha ao gerar PPTX");
    } finally {
      setGenerating(false);
    }
  };

  // Porta de entrada: sem sessão, só login. Sem Firebase configurado, segue sem gate.
  if (firebaseConfigured() && (!authReady || !user)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-stone-100 px-4">
        <div className="w-full max-w-sm rounded-lg border border-stone-300 bg-white p-5 shadow-sm">
          <h1 className="text-lg font-semibold">ICPC — Gerador de Config (PPTX)</h1>
          {!authReady ? (
            <p className="mt-3 text-sm text-stone-600">Carregando…</p>
          ) : (
            <>
              <p className="mb-3 mt-1 text-sm text-stone-600">
                Entre com email/senha da equipe para continuar.
              </p>
              <LoginForm />
            </>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen pb-20">
      <header className="border-b border-stone-200 border-t-4 border-t-olive-600 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-3">
          <h1 className="text-lg font-semibold">
            ICPC — Gerador de Config (PPTX)
          </h1>
          {syncing && (
            <span className="rounded-full bg-olive-100 px-2 py-0.5 text-xs font-medium text-olive-800">
              Sincronizando…
            </span>
          )}
          <span className="ml-auto flex gap-2">
            <button
              type="button"
              onClick={() => setView("culto")}
              className={navClasses(view === "culto")}
            >
              Montar culto
            </button>
            {ADMIN_ENABLED && (
              <button
                type="button"
                onClick={() => setView("canticos")}
                className={navClasses(view === "canticos")}
              >
                Cânticos
              </button>
            )}
            {ADMIN_ENABLED && (
              <button
                type="button"
                onClick={() => setView("textos")}
                className={navClasses(view === "textos")}
              >
                Textos
              </button>
            )}
            {PDF_ENABLED &&
              (pdfEnabled === false ? (
                <span title="Não disponível" className="inline-flex">
                  <button
                    type="button"
                    disabled
                    aria-disabled="true"
                    title="Não disponível"
                    className="cursor-not-allowed rounded-md border border-stone-300 bg-white px-3 py-1 text-sm font-medium text-stone-400"
                  >
                    Importar PDF
                  </button>
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => setView("importar-pdf")}
                  className={navClasses(view === "importar-pdf")}
                >
                  Importar PDF
                </button>
              ))}
            {user && (
              <button
                type="button"
                title={user.email ?? "Sair"}
                className="rounded-md border border-stone-300 bg-white px-3 py-1 text-sm hover:bg-stone-100"
                onClick={() => {
                  const auth = getFirebaseAuth();
                  if (auth) void signOut(auth);
                }}
              >
                Sair
              </button>
            )}
          </span>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-4 px-4 py-4 lg:grid-cols-[1fr_20rem]">
        {view === "canticos" && ADMIN_ENABLED ? (
          <section className="space-y-4 lg:col-span-2">
            <SongAdmin user={user} onCatalogChange={refreshCatalog} onSyncStateChange={setSyncing} />
          </section>
        ) : view === "textos" && ADMIN_ENABLED ? (
          <section className="space-y-4 lg:col-span-2">
            <TextAdmin user={user} onCatalogChange={refreshCatalog} onSyncStateChange={setSyncing} />
          </section>
        ) : view === "importar-pdf" && PDF_ENABLED && pdfEnabled !== false ? (
          <section className="lg:col-span-2">
            <ImportarPdf
              hasProgress={state.program.length > 0 || state.title.trim() !== ""}
              onImport={(s) => setState(s)}
              onBack={() => setView("culto")}
            />
          </section>
        ) : (
        <>
        <section className="space-y-4">
          <ConfigLoader
            onLoad={setState}
            hasProgress={state.program.length > 0 || state.title.trim() !== ""}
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
          </div>

          {catalogError && (
            <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              Catálogo indisponível: {catalogError}
            </p>
          )}

          {pptxError && (
            <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              Falha ao gerar PPTX: {pptxError}
            </p>
          )}

          {pptxResult && !pptxError && (
            <p className="rounded-lg border border-olive-200 bg-olive-50 p-3 text-sm text-olive-800">
              PPTX gerado: {pptxResult}
            </p>
          )}

          <ProgramEditor
            program={state.program}
            catalog={catalog}
            blockErrors={blockErrors}
            disabled={syncing}
            onChange={(program) => setState((s) => ({ ...s, program }))}
          />

          <div className="rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
            <div className="mb-2 flex items-center">
              <p className="text-sm font-medium">+ Adicionar bloco</p>
              {state.program.length > 0 && (
                <button
                  type="button"
                  disabled={syncing}
                  className="ml-auto text-sm text-red-700 hover:underline disabled:opacity-40"
                  onClick={() => setConfirmClear(true)}
                >
                  Limpar blocos
                </button>
              )}
            </div>
            {confirmClear && state.program.length > 0 && (
              <div className="mb-2 space-y-2 rounded-md border border-amber-300 bg-amber-50 p-3">
                <p className="text-sm font-medium text-amber-900" role="alert">
                  ⚠ Título e todos os {state.program.length} {state.program.length === 1 ? "bloco serão removidos" : "blocos serão removidos"}. Deseja limpar?
                </p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    className="rounded-md bg-amber-600 px-3 py-1 text-sm text-white hover:bg-amber-700"
                    onClick={() => {
                      setState((s) => ({ ...s, title: "", program: [] }));
                      setConfirmClear(false);
                    }}
                  >
                    Sim, limpar
                  </button>
                  <button
                    type="button"
                    className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
                    onClick={() => setConfirmClear(false)}
                  >
                    Manter
                  </button>
                </div>
              </div>
            )}
            <TemplateMenu onAdd={addBlock} onAddPreset={addPreset} disabled={syncing} />
          </div>
        </section>

        <div>
          <div className="lg:sticky lg:top-4">
            <ProgramSummary state={state} catalog={catalog} />
          </div>
        </div>
        </>
        )}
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
              onClick={generateAndPreviewPptx}
              disabled={generating}
              title={issues.length > 0 ? "Resolva as pendências antes de gerar" : "Gerar e visualizar apresentação"}
              className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {generating ? "Gerando PPTX…" : "Visualizar PPTX"}
            </button>
          </span>
        </div>
      </footer>

      {modalOpen && (
        <ResultModal
          json={json}
          issueCount={issues.length}
          onClose={() => setModalOpen(false)}
        />
      )}
      {preview && (
        <PptxPreviewModal
          data={preview}
          onClose={() => setPreview(null)}
          onDownload={() => downloadBlob(preview.filename, preview.blob)}
        />
      )}
      {syncing && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-white/70"
          role="alert"
          aria-busy="true"
          aria-label="Sincronizando cânticos"
        >
          <div className="flex items-center gap-3 rounded-lg border border-stone-300 bg-white px-5 py-4 shadow-lg">
            <span className="h-5 w-5 animate-spin rounded-full border-2 border-olive-700 border-t-transparent" />
            <span className="text-sm font-medium">Sincronizando cânticos…</span>
          </div>
        </div>
      )}
      {issuesOpen && (
        <IssuesModal issues={issues} onClose={() => setIssuesOpen(false)} />
      )}
    </div>
  );
}
