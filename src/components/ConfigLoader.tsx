import { useRef, useState } from "react";
import { parseConfigJson } from "../lib/importConfig";
import type { FormState } from "../lib/types";

export default function ConfigLoader({
  onLoad,
  hasProgress,
}: {
  onLoad: (s: FormState) => void;
  /** true when the editor holds content that loading would replace */
  hasProgress: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [pending, setPending] = useState<FormState | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const reset = () => {
    setOpen(false);
    setText("");
    setError(null);
    setWarnings([]);
    setPending(null);
  };

  /** Stage content: parse now, apply directly or ask for confirmation. */
  const stage = (raw: string) => {
    setError(null);
    setWarnings([]);
    setPending(null);
    try {
      const { state, warnings } = parseConfigJson(raw);
      if (hasProgress) {
        setPending(state);
        setWarnings(warnings);
      } else {
        setWarnings(warnings);
        onLoad(state);
        if (warnings.length === 0) reset();
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao carregar.");
    }
  };

  const confirm = () => {
    if (!pending) return;
    onLoad(pending);
    reset();
  };

  const onFile = (f: File | undefined) => {
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => stage(String(reader.result ?? ""));
    reader.onerror = () => setError("Falha ao ler o arquivo.");
    reader.readAsText(f);
  };

  if (!open) {
    return (
      <button
        type="button"
        className="w-full rounded-lg border border-dashed border-stone-300 bg-white p-2 text-sm text-stone-600 hover:bg-stone-50"
        onClick={() => setOpen(true)}
      >
        Carregar de config.json (colar ou enviar arquivo)
      </button>
    );
  }

  return (
    <div className="space-y-2 rounded-lg border border-stone-300 bg-white p-3 shadow-sm">
      <div className="flex items-center">
        <p className="text-sm font-medium">Carregar de config.json</p>
        <button
          type="button"
          className="ml-auto text-sm text-stone-500 hover:text-stone-800"
          onClick={reset}
        >
          Fechar
        </button>
      </div>
      {pending ? (
        <div className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-3">
          <p className="text-sm font-medium text-amber-900" role="alert">
            ⚠ O conteúdo atual será perdido. Deseja substituir pelo arquivo colado/enviado?
          </p>
          {warnings.map((w) => (
            <p key={w} className="text-sm text-amber-800">
              {w}
            </p>
          ))}
          <div className="flex gap-2">
            <button
              type="button"
              className="rounded-md bg-amber-600 px-3 py-1 text-sm text-white hover:bg-amber-700"
              onClick={confirm}
            >
              Sim, substituir
            </button>
            <button
              type="button"
              className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
              onClick={() => setPending(null)}
            >
              Manter atual
            </button>
          </div>
        </div>
      ) : (
        <>
          <div className="flex gap-2">
            <input
              ref={fileRef}
              type="file"
              accept="application/json,.json"
              className="hidden"
              onChange={(e) => {
                onFile(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
              onClick={() => fileRef.current?.click()}
            >
              Enviar arquivo
            </button>
            <span className="self-center text-xs text-stone-500">
              ou cole o conteúdo abaixo
            </span>
          </div>
          {hasProgress && (
            <p className="text-xs text-amber-700">
              Atenção: carregar um arquivo substitui o conteúdo atual.
            </p>
          )}
          <textarea
            className="min-h-28 w-full rounded-md border border-stone-300 px-2 py-1 font-mono text-xs focus:border-olive-600 focus:outline-none"
            placeholder='Cole aqui o conteúdo do config.json (formatos "program" ou "music/read")'
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          {error && (
            <p className="text-sm text-red-700" role="alert">
              {error}
            </p>
          )}
          {warnings.map((w) => (
            <p key={w} className="text-sm text-amber-800">
              {w}
            </p>
          ))}
          <button
            type="button"
            disabled={!text.trim()}
            className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:opacity-40"
            onClick={() => stage(text)}
          >
            {hasProgress ? "Carregar (pede confirmação)" : "Carregar"}
          </button>
        </>
      )}
    </div>
  );
}
