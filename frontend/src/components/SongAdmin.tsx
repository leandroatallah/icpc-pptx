import { useEffect, useRef, useState } from "react";
import { signOut, type User } from "firebase/auth";
import { firebaseConfigured, getFirebaseAuth } from "../lib/firebase";
import { loadLyrics, saveSong, searchSongs, syncNow, AuthExpiredError } from "../lib/songs";
import { buildConfig } from "../lib/buildConfig";
import { downloadBlob, generatePptx } from "../lib/generatePptx";
import type { SongCatalogEntry } from "../lib/types";
import CatalogTable from "./CatalogTable";
import PptxPreviewModal, { type PptxPreviewData } from "./PptxPreviewModal";
import SongFormDrawer, { type SongFormValues } from "./SongFormDrawer";
import { inputCls } from "./adminStyles";

interface Props {
  /** Usuário autenticado (null só quando Firebase não configurado). */
  user: User | null;
  /** Chamado após sync com sucesso para recarregar catálogo no App. */
  onCatalogChange?: () => void;
  /** Reporta sync em curso para App travar editor culto. */
  onSyncStateChange?: (syncing: boolean) => void;
}

type SongFormState = SongFormValues & { mode: "create" | "edit" };

export default function SongAdmin({ user, onCatalogChange, onSyncStateChange }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SongCatalogEntry[]>([]);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [form, setForm] = useState<SongFormState | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);
  const [preview, setPreview] = useState<PptxPreviewData | null>(null);
  const [previewingId, setPreviewingId] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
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
      const r = await syncNow();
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
      setResults(await searchSongs(q, 500));
    } catch (e: unknown) {
      setResults([]);
      setSearchError(e instanceof Error ? e.message : "Falha ao carregar cânticos");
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
    setForm({ mode: "create", code: "", title: "", lyrics: "" });
  };

  const openSong = async (id: string | number) => {
    setStatus(null);
    setFormError(null);
    setLoadingId(String(id));
    try {
      const s = await loadLyrics(String(id));
      setForm({ mode: "edit", code: s.id, title: s.title, lyrics: s.lyrics_text });
    } catch (e: unknown) {
      setForm({ mode: "edit", code: String(id), title: "", lyrics: "" });
      setFormError(e instanceof Error ? e.message : "Sem letra em texto ainda");
    } finally {
      setLoadingId(null);
    }
  };

  const previewSong = async (id: string | number) => {
    setStatus(null);
    setPreviewError(null);
    setPreviewingId(String(id));
    try {
      // Letra local (réplica) para refletir o que o editor usaria; se falhar,
      // o backend ainda resolve o cântico pelo código no catálogo.
      let title = String(id);
      let paragraphs: string[] = [];
      try {
        const s = await loadLyrics(String(id));
        title = s.title || title;
        paragraphs = s.paragraphs?.length
          ? s.paragraphs
          : s.lyrics_text
              .split("\n\n")
              .map((p) => p.trim())
              .filter(Boolean);
      } catch {
        // fallback: preview tenta o catálogo do backend
      }
      const config = buildConfig({
        title,
        program: [
          {
            id: "song-preview",
            type: "song",
            songId: String(id),
            isBlank: false,
            closed: true,
            lyricsEdited: paragraphs.length > 0,
            paragraphs,
          },
        ],
      });
      const { blob, filename, slides, warnings } = await generatePptx(config, {
        skipCover: true,
      });
      setPreview({ blob, filename, slides, warnings });
    } catch (e: unknown) {
      setPreviewError(e instanceof Error ? e.message : "Falha ao gerar pré-visualização");
    } finally {
      setPreviewingId(null);
    }
  };

  const doSave = async (values: SongFormValues) => {
    const code = values.code.trim().toUpperCase();
    const title = values.title.trim();
    if (!code) {
      setFormError("Código obrigatório (ex. A23).");
      return;
    }
    if (!code.startsWith("A") && !code.startsWith("C")) {
      setFormError("Código deve começar com A ou C.");
      return;
    }
    if (!title) {
      setFormError("Título obrigatório.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const r = await saveSong(code, { title, lyrics_text: values.lyrics });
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
          <p className="text-sm font-medium">Cânticos</p>
          <button
            type="button"
            disabled={syncing}
            className="ml-auto rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:opacity-60"
            onClick={openCreate}
          >
            + Novo cântico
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
            placeholder="Buscar por título, letra ou código (A23)"
            value={query}
            disabled={syncing}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" disabled={syncing} className="shrink-0 rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100 disabled:opacity-40">
            Buscar
          </button>
        </form>
        {searchError && <p role="alert" className="mt-2 text-sm text-red-700">{searchError}</p>}
        {previewError && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            Falha ao visualizar: {previewError}
          </p>
        )}
        {status && <p className="mt-2 text-sm text-stone-600">{status}</p>}
        <CatalogTable
          rows={results}
          loadingId={loadingId}
          previewLoadingId={previewingId}
          disabled={syncing}
          emptyLabel="Nenhum cântico encontrado."
          onEdit={(id) => void openSong(id)}
          onPreview={(id) => void previewSong(id)}
        />
      </div>

      {preview && (
        <PptxPreviewModal
          data={preview}
          onClose={() => setPreview(null)}
          onDownload={() => downloadBlob(preview.filename, preview.blob)}
        />
      )}

      {form && (
        <SongFormDrawer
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
