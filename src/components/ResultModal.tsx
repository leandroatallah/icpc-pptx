import { useEffect } from "react";
import JsonPreview from "./JsonPreview";

export default function ResultModal({
  newJson,
  legacyJson,
  issueCount,
  onClose,
}: {
  newJson: string;
  legacyJson: string;
  issueCount: number;
  onClose: () => void;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Resultado JSON"
    >
      <div
        className="max-h-[90vh] w-full max-w-3xl overflow-auto"
        onClick={(e) => e.stopPropagation()}
      >
        {issueCount > 0 && (
          <p
            className="mb-2 rounded-lg border border-red-200 bg-red-50 p-2 text-sm text-red-800"
            role="alert"
          >
            ⚠ Há {issueCount} {issueCount === 1 ? "pendência" : "pendências"} no
            formulário — o JSON abaixo pode estar incompleto ou inválido.
          </p>
        )}
        <JsonPreview newJson={newJson} legacyJson={legacyJson} onClose={onClose} />
      </div>
    </div>
  );
}
