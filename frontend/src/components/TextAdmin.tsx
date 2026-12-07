import { useEffect, useRef, useState } from "react";
import { signOut, type User } from "firebase/auth";
import { firebaseConfigured, getFirebaseAuth } from "../lib/firebase";
import { loadText, saveText, searchTexts, syncTexts, AuthExpiredError } from "../lib/texts";
import type { TextCatalogEntry } from "../lib/types";
import CatalogTable from "./CatalogTable";
import TextFormDrawer, { type TextFormValues } from "./TextFormDrawer";
import { inputCls } from "./adminStyles";

interface Props {
  /** Usuário autenticado (null só quando Firebase não configurado). */
  user: User | null;
  /** Chamado após sync com sucesso para recarregar catálogo no App. */
  onCatalogChange?: () => void;
  /** Reporta sync em curso para App travar editor culto. */
  onSyncStateChange?: (syncing: boolean) => void;
}

type TextFormState = TextFormValues & { mode: "create" | "edit" };

export default function TextAdmin({ user, onCatalogChange, onSyncStateChange }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<TextCatalogEntry[]>([]);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [form, setForm] = useState<TextFormState | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const autoSynced = useRef<string | null>(null);

  const expiredSession = (e: unknown): boolean => {
    if (e instanceof AuthExpiredError) {
      setSyncMsg(e.message);
      setStatus(e.message);
      return true;
    }
    return false;
  };

  const doSync = async () => {
    setSyncing(true);
    onSyncStateChange?.(true);
    setSyncMsg(null);
    try {
      const r = await syncTexts();
      const parts = [`${r.pulled} do Firestore`];
      if (r.pushed > 0) parts.push(`${r.pushed} enviados`);
      if (r.pending > 0) parts.push(`${r.pending} pendentes`);
      const warn = r.warnings?.length ? ` — avisos: ${r.warnings.join(" | ")}` : "";
      setSyncMsg(`Sincronizado: ${parts.join(" · ")}.${warn}`);
      onCatalogChange?.();
    } catch (e: unknown) {
      if (!expiredSession(e)) setSyncMsg(e instanceof Error ? e.message : "Falha ao sincronizar");
    } finally {
      setSyncing(false);
      onSyncStateChange?.(false);
    }
  };

  // Momento automático de sync: logo após montar (sessão vinda do gate do App).
  useEffect(() => {
    if (!user) return;
    if (autoSynced.current !== user.uid) {
      autoSynced.current = user.uid;
      void doSync();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const doSearch = async (q: string) => {
    setSearchError(null);
    try {
      setResults(await searchTexts(q, 500));
    } catch (e: unknown) {
      setResults([]);
      setSearchError(e instanceof Error ? e.message : "Falha ao carregar textos");
    }
  };

  useEffect(() => {
    if (firebaseConfigured()) void doSearch("");
    // Initial table load; further searches run only on submit.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!firebaseConfigured()) {
    return (
      <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
        Firebase não configurado. Defina VITE_FIREBASE_* no frontend/.env para ativar login da
        equipe. Leitura do catálogo continua via backend/SQLite.
      </p>
    );
  }

  const openCreate = () => {
    setStatus(null);
    setFormError(null);
    setForm({ mode: "create", code: "", title: "", subtitle: "", body: "" });
  };

  const openText = async (id: string | number) => {
    setStatus(null);
    setFormError(null);
    setLoadingId(String(id));
    try {
      const t = await loadText(String(id));
      setForm({
        mode: "edit",
        code: t.id,
        title: t.title,
        subtitle: t.subtitle,
        body: t.body,
      });
    } catch (e: unknown) {
      setForm({ mode: "edit", code: String(id), title: "", subtitle: "", body: "" });
      setFormError(e instanceof Error ? e.message : "Sem conteúdo em texto ainda");
    } finally {
      setLoadingId(null);
    }
  };

  const doSave = async (values: TextFormValues) => {
    const code = values.code.trim().toUpperCase();
    const title = values.title.trim();
    if (!code) {
      setFormError("Código obrigatório (ex. ORAÇÃO).");
      return;
    }
    if (!title) {
      setFormError("Título obrigatório.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const r = await saveText(code, {
        title,
        body: values.body,
        subtitle: values.subtitle,
      });
      setForm(null);
      setStatus(
        r.offline
          ? "Salvo local (offline). Entra no próximo sync."
          : "Salvo no Firestore + réplica local.",
      );
      await doSearch(query);
    } catch (e: unknown) {
      setFormError(e instanceof Error ? e.message : "Falha ao salvar");
      expiredSession(e);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-medium">{user?.email}</span>
          <span className="ml-auto flex gap-2">
            <button
              type="button"
              disabled={syncing}
              onClick={() => void doSync()}
              className="rounded-md bg-olive-700 px-3 py-1 text-white hover:bg-olive-800 disabled:opacity-60"
            >
              {syncing ? "Sincronizando…" : "Sincronizar"}
            </button>
            <button
              type="button"
              className="rounded-md border border-stone-300 px-2 py-1 hover:bg-stone-100"
              onClick={() => getFirebaseAuth() && signOut(getFirebaseAuth()!)}
            >
              Sair
            </button>
          </span>
        </div>
        {syncMsg && <p className="mt-2 text-sm text-stone-600">{syncMsg}</p>}
      </div>

      <div className="rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
        <div className="mb-2 flex items-center gap-2">
          <p className="text-sm font-medium">Textos</p>
          <button
            type="button"
            disabled={syncing}
            className="ml-auto rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:opacity-60"
            onClick={openCreate}
          >
            + Novo texto
          </button>
        </div>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void doSearch(query);
          }}
        >
          <input
            className={inputCls}
            placeholder="Buscar por título, conteúdo ou código"
            value={query}
            disabled={syncing}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" disabled={syncing} className="shrink-0 rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100 disabled:opacity-40">
            Buscar
          </button>
        </form>
        {searchError && <p role="alert" className="mt-2 text-sm text-red-700">{searchError}</p>}
        {status && <p className="mt-2 text-sm text-stone-600">{status}</p>}
        <CatalogTable
          rows={results}
          loadingId={loadingId}
          disabled={syncing}
          emptyLabel="Nenhum texto encontrado."
          onEdit={(id) => void openText(id)}
        />
      </div>

      {form && (
        <TextFormDrawer
          mode={form.mode}
          initial={form}
          saving={saving}
          disabled={syncing}
          error={formError}
          onSubmit={(values) => void doSave(values)}
          onClose={() => {
            if (!saving) setForm(null);
          }}
        />
      )}
    </div>
  );
}
