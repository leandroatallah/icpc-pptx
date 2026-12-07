import { useRef, useState } from "react";
import { parseConfigJson } from "../lib/importConfig";
import { extractConfigFromPdf, PdfExtractError } from "../lib/pdfExtract";
import type { FormState } from "../lib/types";

type Status =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "done"; configJson: string }
  | { kind: "error"; message: string };

interface ConfirmDialogProps {
  onConfirm: () => void;
  onCancel: () => void;
}

function ConfirmDialog({ onConfirm, onCancel }: ConfirmDialogProps) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-4">
      <div className="w-full max-w-sm rounded-lg border border-amber-300 bg-white p-5 shadow-lg">
        <p className="text-sm font-medium text-amber-900" role="alertdialog">
          ⚠ O conteúdo atual do editor será substituído pelo config gerado a partir do PDF.
          Deseja continuar?
        </p>
        <div className="mt-4 flex gap-2">
          <button
            type="button"
            className="rounded-md bg-amber-600 px-3 py-1 text-sm text-white hover:bg-amber-700"
            onClick={onConfirm}
          >
            Sim, importar
          </button>
          <button
            type="button"
            className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
            onClick={onCancel}
          >
            Cancelar
          </button>
        </div>
      </div>
    </div>
  );
}

interface ImportarPdfProps {
  /** Called when user confirms "Importar" — replaces editor state. */
  onImport: (state: FormState) => void;
  /** True if the editor currently has content (triggers confirm dialog). */
  hasProgress: boolean;
  /** Navigate back to the main editor view. */
  onBack: () => void;
}

export default function ImportarPdf({ onImport, hasProgress, onBack }: ImportarPdfProps) {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const [confirmPending, setConfirmPending] = useState<FormState | null>(null);
  const [copied, setCopied] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  const reset = () => {
    abortRef.current?.abort();
    setFile(null);
    setStatus({ kind: "idle" });
    setConfirmPending(null);
    setCopied(false);
  };

  const handleFileChange = (picked: File | undefined) => {
    if (!picked) return;
    setFile(picked);
    setStatus({ kind: "idle" });
    setConfirmPending(null);
    setCopied(false);
  };

  const handleGenerate = async () => {
    if (!file) return;
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;

    setStatus({ kind: "loading" });
    setCopied(false);
    setConfirmPending(null);

    try {
      const { configJson } = await extractConfigFromPdf(file, ctrl.signal);
      setStatus({ kind: "done", configJson });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      const message =
        err instanceof PdfExtractError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Erro desconhecido.";
      setStatus({ kind: "error", message });
    }
  };

  const handleImport = () => {
    if (status.kind !== "done") return;
    let parsed: FormState;
    try {
      parsed = parseConfigJson(status.configJson).state;
    } catch (e) {
      setStatus({
        kind: "error",
        message: `JSON inválido: ${e instanceof Error ? e.message : String(e)}`,
      });
      return;
    }
    if (hasProgress) {
      setConfirmPending(parsed);
    } else {
      onImport(parsed);
      onBack();
    }
  };

  const handleConfirm = () => {
    if (!confirmPending) return;
    onImport(confirmPending);
    setConfirmPending(null);
    onBack();
  };

  const handleCopy = async () => {
    if (status.kind !== "done") return;
    try {
      await navigator.clipboard.writeText(status.configJson);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard unavailable — user can select the textarea manually
    }
  };

  const isDone = status.kind === "done";

  return (
    <div className="mx-auto max-w-2xl space-y-4 px-4 py-6">
      {confirmPending && (
        <ConfirmDialog
          onConfirm={handleConfirm}
          onCancel={() => setConfirmPending(null)}
        />
      )}

      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onBack}
          className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
        >
          ← Voltar
        </button>
        <h2 className="text-base font-semibold">Importar PDF do culto</h2>
      </div>

      <div className="rounded-lg border border-stone-300 bg-white p-4 shadow-sm">
        <p className="mb-3 text-sm text-stone-600">
          Envie o PDF da programação do culto. O Claude irá identificar os blocos e
          gerar automaticamente o config.json usando o catálogo de cânticos e textos.
        </p>

        {/* File picker */}
        <div className="flex flex-wrap items-center gap-3">
          <input
            ref={fileRef}
            type="file"
            accept="application/pdf,.pdf"
            className="hidden"
            onChange={(e) => {
              handleFileChange(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            disabled={status.kind === "loading"}
            onClick={() => fileRef.current?.click()}
            className="rounded-md border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-100 disabled:opacity-40"
          >
            {file ? "Trocar PDF" : "Selecionar PDF"}
          </button>
          {file && (
            <span className="max-w-xs truncate text-sm text-stone-700" title={file.name}>
              {file.name}
            </span>
          )}
          {file && status.kind !== "loading" && (
            <button
              type="button"
              onClick={reset}
              className="text-sm text-stone-400 hover:text-stone-700"
              title="Remover arquivo"
            >
              ✕
            </button>
          )}
        </div>

        {/* Generate button */}
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={!file || status.kind === "loading"}
            onClick={handleGenerate}
            className="rounded-md bg-olive-700 px-4 py-1.5 text-sm text-white hover:bg-olive-800 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {status.kind === "loading" ? (
              <span className="flex items-center gap-2">
                <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                Gerando…
              </span>
            ) : (
              "Gerar config"
            )}
          </button>
          {status.kind === "loading" && (
            <button
              type="button"
              onClick={() => { abortRef.current?.abort(); setStatus({ kind: "idle" }); }}
              className="text-sm text-stone-500 hover:text-stone-800"
            >
              Cancelar
            </button>
          )}
        </div>

        {status.kind === "loading" && (
          <p className="mt-2 text-xs text-stone-500">
            O Claude está lendo o PDF e consultando o catálogo. Pode levar 30–60 segundos.
          </p>
        )}
      </div>

      {/* Error */}
      {status.kind === "error" && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3">
          <p className="text-sm font-medium text-red-800">Erro ao gerar config:</p>
          <p className="mt-1 text-sm text-red-700">{status.message}</p>
        </div>
      )}

      {/* Result */}
      {isDone && (
        <div className="rounded-lg border border-olive-200 bg-white p-4 shadow-sm">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium text-olive-800">✓ Config gerado</span>
            <span className="ml-auto flex gap-2">
              <button
                type="button"
                onClick={handleCopy}
                className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
              >
                {copied ? "Copiado!" : "Copiar JSON"}
              </button>
              <button
                type="button"
                onClick={handleImport}
                className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800"
              >
                Importar no editor
              </button>
            </span>
          </div>
          <textarea
            readOnly
            className="min-h-64 w-full rounded-md border border-stone-200 bg-stone-50 px-2 py-1.5 font-mono text-xs text-stone-700 focus:outline-none"
            value={status.configJson}
          />
        </div>
      )}
    </div>
  );
}
