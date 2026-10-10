import { useCallback, useEffect, useRef, useState } from "react";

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
  const scrollerRef = useRef<HTMLDivElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  // Slide wrappers rendered by pptx-preview (list mode), in document order.
  const wrappersRef = useRef<HTMLElement[]>([]);
  // Thumbnail slots rendered by React, keyed by slide index.
  const thumbSlotsRef = useRef<Map<number, HTMLDivElement>>(new Map());
  const [renderError, setRenderError] = useState<string | null>(null);
  const [rendering, setRendering] = useState(true);
  const [renderTick, setRenderTick] = useState(0);
  const [slideCount, setSlideCount] = useState(0);
  const [activeSlide, setActiveSlide] = useState(0);
  const [showNotice, setShowNotice] = useState(true);

  const goToSlide = useCallback((index: number) => {
    const scroller = scrollerRef.current;
    const wrapper = wrappersRef.current[index];
    if (!scroller || !wrapper) return;
    const top =
      scroller.scrollTop +
      wrapper.getBoundingClientRect().top -
      scroller.getBoundingClientRect().top;
    scroller.scrollTo({ top, behavior: "smooth" });
    setActiveSlide(index);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (slideCount > 1 && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
        e.preventDefault();
        const delta = e.key === "ArrowRight" ? 1 : -1;
        goToSlide(Math.min(slideCount - 1, Math.max(0, activeSlide + delta)));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, slideCount, activeSlide, goToSlide]);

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
        // No `height` in list mode: the lib would clip its inner wrapper to a fixed
        // height and scroll there; we want the modal's scroller to own scrolling
        // so the slide track can sync with it.
        viewer = init(el, { width, mode: "list" });
        const buf = await data.blob.arrayBuffer();
        if (cancelled) return;
        await viewer.preview(buf);
        if (cancelled) return;
        wrappersRef.current = Array.from(
          el.querySelectorAll<HTMLElement>(".pptx-preview-slide-wrapper"),
        );
        setSlideCount(wrappersRef.current.length);
        setActiveSlide(0);
        setRenderTick((t) => t + 1);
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

  // Build scaled-down clones of each slide into the track's thumbnail slots.
  useEffect(() => {
    if (renderTick === 0) return;
    wrappersRef.current.forEach((wrapper, i) => {
      const slot = thumbSlotsRef.current.get(i);
      if (!slot) return;
      slot.replaceChildren();
      const w = wrapper.offsetWidth;
      const h = wrapper.offsetHeight;
      if (!w || !h || !slot.clientWidth) return;
      const scale = slot.clientWidth / w;
      slot.style.height = `${Math.round(h * scale)}px`;
      const clone = wrapper.cloneNode(true) as HTMLElement;
      clone.style.margin = "0";
      clone.style.pointerEvents = "none";
      clone.style.transformOrigin = "top left";
      clone.style.transform = `scale(${scale})`;
      // Cloned <canvas> elements are blank; copy the painted pixels over.
      const srcCanvases = wrapper.querySelectorAll("canvas");
      const dstCanvases = clone.querySelectorAll("canvas");
      srcCanvases.forEach((src, ci) => {
        const dst = dstCanvases[ci];
        if (!dst) return;
        dst.width = src.width;
        dst.height = src.height;
        try {
          dst.getContext("2d")?.drawImage(src, 0, 0);
        } catch {
          /* tainted/blank canvas — thumbnail just omits the chart */
        }
      });
      slot.appendChild(clone);
    });
  }, [renderTick, slideCount]);

  // Keep the active thumbnail visible in the track.
  useEffect(() => {
    const track = trackRef.current;
    const item = thumbSlotsRef.current.get(activeSlide)?.parentElement;
    if (!track || !item) return;
    const t = track.getBoundingClientRect();
    const r = item.getBoundingClientRect();
    if (r.top < t.top) track.scrollTop -= t.top - r.top + 8;
    else if (r.bottom > t.bottom) track.scrollTop += r.bottom - t.bottom + 8;
  }, [activeSlide]);

  const handleScroll = () => {
    const scroller = scrollerRef.current;
    if (!scroller) return;
    const scRect = scroller.getBoundingClientRect();
    let idx = 0;
    wrappersRef.current.forEach((w, i) => {
      if (w.getBoundingClientRect().top - scRect.top <= 40) idx = i;
    });
    setActiveSlide(idx);
  };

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
        <div className="relative flex min-h-0 flex-1 bg-stone-100">
          {showNotice && (
            <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex justify-center p-3">
              <p
                role="note"
                aria-label="Aviso sobre pré-visualização"
                className="pointer-events-auto flex max-w-full items-center gap-2 rounded-full border border-amber-300 bg-amber-50/95 py-1.5 pl-3 pr-2 text-xs font-medium text-amber-900 shadow-lg backdrop-blur"
              >
                <span>
                  ⚠ Pré-visualização aproximada — pode diferir do arquivo final. Confira no
                  PowerPoint após baixar.
                </span>
                <button
                  type="button"
                  onClick={() => setShowNotice(false)}
                  title="Dispensar aviso"
                  aria-label="Dispensar aviso"
                  className="rounded-full px-1.5 py-0.5 text-amber-700 hover:bg-amber-100"
                >
                  ✕
                </button>
              </p>
            </div>
          )}
          {slideCount > 1 && (
            <aside
              className="flex w-44 shrink-0 flex-col border-r border-stone-200 bg-white"
              aria-label="Faixa de slides"
            >
              <p className="border-b border-stone-200 px-3 py-2 text-xs font-medium text-stone-500">
                Slides
              </p>
              <div ref={trackRef} className="min-h-0 flex-1 space-y-2 overflow-y-auto p-2">
                {Array.from({ length: slideCount }, (_, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => goToSlide(i)}
                    title={`Ir para o slide ${i + 1}`}
                    aria-label={`Ir para o slide ${i + 1}`}
                    aria-current={activeSlide === i ? "true" : undefined}
                    className={`block w-full rounded-md border p-1 transition-colors ${
                      activeSlide === i
                        ? "border-olive-600 bg-olive-50 ring-1 ring-olive-600"
                        : "border-stone-200 hover:border-stone-400"
                    }`}
                  >
                    <div
                      ref={(el) => {
                        if (el) thumbSlotsRef.current.set(i, el);
                        else thumbSlotsRef.current.delete(i);
                      }}
                      className="mx-auto w-[8.5rem] overflow-hidden bg-white"
                    />
                    <span
                      className={`mt-1 block text-center text-[11px] font-medium ${
                        activeSlide === i ? "text-olive-800" : "text-stone-500"
                      }`}
                    >
                      {i + 1}
                    </span>
                  </button>
                ))}
              </div>
            </aside>
          )}
          <div ref={scrollerRef} onScroll={handleScroll} className="min-h-0 flex-1 overflow-auto p-4">
            {rendering && <p className="text-center text-sm text-stone-500">Renderizando slides…</p>}
            {renderError && (
              <p className="text-center text-sm text-red-700" role="alert">
                {renderError} — use Baixar PPTX para abrir o arquivo.
              </p>
            )}
            <div ref={containerRef} className="pptx-preview-list mx-auto w-full" />
          </div>
        </div>
      </div>
    </div>
  );
}
