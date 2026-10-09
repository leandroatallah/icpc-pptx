import { useEffect, useRef, useState } from "react";

type Viewer = { preview: (buf: ArrayBuffer) => Promise<unknown>; destroy: () => void };

export interface PptxPreviewData {
  blob: Blob;
  filename: string;
  slides: number | null;
  warnings: string[];
}

export default function PptxPreviewModal({
  data,
  onClose,
  onDownload,
}: {
  data: PptxPreviewData;
  onClose: () => void;
  onDownload: () => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [renderError, setRenderError] = useState<string | null>(null);
  const [rendering, setRendering] = useState(true);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    let viewer: Viewer | null = null;
    let cancelled = false;
    setRendering(true);
    setRenderError(null);
    // Dynamic import: preview lib loads only when modal opens (code-split).
    void (async () => {
      try {
        const { init } = await import("pptx-preview");
        if (cancelled) return;
        const width = Math.max(320, el.clientWidth || 960);
        viewer = init(el, { width, height: Math.round((width * 9) / 16), mode: "list" });
        const buf = await data.blob.arrayBuffer();
        if (!cancelled) await viewer.preview(buf);
      } catch (e: unknown) {
        if (!cancelled) setRenderError(e instanceof Error ? e.message : "Falha ao renderizar");
      } finally {
        if (!cancelled) setRendering(false);
      }
    })();
    return () => {
      cancelled = true;
      viewer?.destroy();
    };
  }, [data]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Pré-visualização da apresentação"
    >
      <div
        className="flex max-h-[90vh] w-full max-w-5xl flex-col rounded-lg bg-white shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-wrap items-center gap-2 border-b border-stone-200 px-4 py-3">
          <h2 className="min-w-0 flex-1 truncate text-sm font-semibold">{data.filename}</h2>
          {data.slides !== null && (
            <span className="rounded-full bg-olive-100 px-2 py-0.5 text-xs font-medium text-olive-800">
              {data.slides} {data.slides === 1 ? "slide" : "slides"}
            </span>
          )}
          <button
            type="button"
            onClick={onDownload}
            className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800"
          >
            Baixar PPTX
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-stone-300 px-3 py-1 text-sm hover:bg-stone-100"
          >
            Fechar
          </button>
        </div>
        {data.warnings.length > 0 && (
          <p className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900" role="alert">
            Avisos: {data.warnings.join(" | ")}
          </p>
        )}
        <div className="min-h-0 flex-1 overflow-auto bg-stone-100 p-4">
          {rendering && <p className="text-center text-sm text-stone-500">Renderizando slides…</p>}
          {renderError && (
            <p className="text-center text-sm text-red-700" role="alert">
              {renderError} — use Baixar PPTX para abrir o arquivo.
            </p>
          )}
          <div ref={containerRef} className="mx-auto w-full" />
        </div>
      </div>
    </div>
  );
}
