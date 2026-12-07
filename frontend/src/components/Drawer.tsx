import { useEffect, type ReactNode } from "react";

interface Props {
  open: boolean;
  title: string;
  /** Bloqueia fechamento por Escape/backdrop (ex. salvando). */
  busy?: boolean;
  footer?: ReactNode;
  onClose: () => void;
  children: ReactNode;
}

/** Painel lateral direito: header fixo, corpo rolável, footer fixo. */
export default function Drawer({ open, title, busy, footer, onClose, children }: Props) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, busy, onClose]);

  useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/40"
      role="presentation"
      onClick={() => {
        if (!busy) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="absolute inset-y-0 right-0 flex w-full max-w-lg flex-col bg-white shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2 border-b border-stone-200 px-4 py-3">
          <h2 className="text-base font-semibold">{title}</h2>
          <button
            type="button"
            className="ml-auto rounded-md border border-stone-300 px-2 py-1 text-sm hover:bg-stone-100 disabled:opacity-40"
            onClick={onClose}
            disabled={busy}
            aria-label="Fechar"
          >
            ×
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-3">{children}</div>
        {footer && <div className="border-t border-stone-200 px-4 py-3">{footer}</div>}
      </div>
    </div>
  );
}
