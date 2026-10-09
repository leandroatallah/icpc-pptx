import { useEffect, useRef, useState } from "react";
import { signOut, type User } from "firebase/auth";
import { firebaseConfigured, getFirebaseAuth } from "../lib/firebase";
import { loadLyrics, saveSong, searchSongs, syncNow, AuthExpiredError } from "../lib/songs";
import type { SongCatalogEntry } from "../lib/types";

const inputCls =
  "w-full rounded-md border border-stone-300 bg-white px-2 py-1 text-sm focus:border-olive-600 focus:outline-none";

interface Props {
  /** Usuário autenticado (null só quando Firebase não configurado). */
  user: User | null;
  /** Chamado após sync com sucesso para recarregar catálogo no App. */
  onCatalogChange?: () => void;
  /** Reporta sync em curso para App travar editor culto. */
  onSyncStateChange?: (syncing: boolean) => void;
}

export default function SongAdmin({ user, onCatalogChange, onSyncStateChange }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SongCatalogEntry[]>([]);
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [lyrics, setLyrics] = useState("");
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
      const r = await syncNow();
      const parts = [`${r.pulled} do Firestore`];
      if (r.pushed > 0) parts.push(`${r.pushed} enviados`);
      if (r.pending > 0) parts.push(`${r.pending} pendentes`);
      setSyncMsg(`Sincronizado: ${parts.join(" · ")}.`);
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

  if (!firebaseConfigured()) {
    return (
      <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
        Firebase não configurado. Defina VITE_FIREBASE_* no frontend/.env para ativar login da
        equipe. Leitura do catálogo continua via backend/SQLite.
      </p>
    );
  }

  const doSearch = async (q: string) => {
    setQuery(q);
    try {
      setResults(await searchSongs(q));
    } catch {
      setResults([]);
    }
  };

  const openSong = async (id: string | number) => {
    setStatus(null);
    try {
      const s = await loadLyrics(String(id));
      setCode(s.id);
      setTitle(s.title);
      setLyrics(s.lyrics_text);
    } catch (e: unknown) {
      setCode(String(id));
      setTitle("");
      setLyrics("");
      setStatus(e instanceof Error ? e.message : "Sem letra em texto ainda");
    }
  };

  const doSave = async () => {
    if (!code.trim() || !title.trim()) {
      setStatus("Código e título obrigatórios (ex. A23).");
      return;
    }
    setSaving(true);
    setStatus(null);
    try {
      const r = await saveSong(code.trim().toUpperCase(), { title: title.trim(), lyrics_text: lyrics });
      setStatus(r.offline ? "Salvo local (offline). Entra no próximo sync." : "Salvo no Firestore + réplica local.");
      onCatalogChange?.();
    } catch (e: unknown) {
      if (!expiredSession(e)) setStatus(e instanceof Error ? e.message : "Falha ao salvar");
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
        <p className="mb-2 text-sm font-medium">Buscar cântico</p>
        <input
          className={inputCls}
          placeholder="título, letra ou código (A23)"
          value={query}
          disabled={syncing}
          onChange={(e) => void doSearch(e.target.value)}
        />
        <ul className="mt-2 max-h-44 divide-y overflow-auto">
          {results.map((e) => (
            <li key={String(e.id)}>
              <button type="button" disabled={syncing} className="flex w-full justify-between px-1 py-1 text-left text-sm hover:bg-stone-100 disabled:opacity-40" onClick={() => void openSong(e.id)}>
                <span>{e.title}</span>
                <span className="text-stone-500">#{e.id}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
          <p className="mb-2 text-sm font-medium">Editar letra (texto, parágrafos separados por linha em branco)</p>
          <div className="grid gap-2 sm:grid-cols-[8rem_1fr]">
            <input className={inputCls} placeholder="Código A23/C3" value={code} disabled={syncing} onChange={(e) => setCode(e.target.value.toUpperCase())} />
            <input className={inputCls} placeholder="Título" value={title} disabled={syncing} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <textarea
            className={`${inputCls} mt-2 min-h-48`}
            placeholder={"Estrofe 1\n\nEstrofe 2\n\nCoro"}
            value={lyrics}
            disabled={syncing}
            onChange={(e) => setLyrics(e.target.value)}
          />
          <div className="mt-2 flex items-center gap-2">
            <button
              type="button"
              disabled={saving || syncing}
              className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:opacity-60"
              onClick={() => void doSave()}
            >
              {saving ? "Salvando…" : "Salvar letra"}
            </button>
            {status && <span className="text-sm text-stone-600">{status}</span>}
          </div>
        </div>
    </div>
  );
}
