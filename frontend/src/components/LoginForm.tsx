import { useState } from "react";
import { sendResetEmail, signInEmail } from "../lib/firebase";

const inputCls =
  "w-full rounded-md border border-stone-300 bg-white px-2 py-1 text-sm focus:border-olive-600 focus:outline-none";

/** Form email/senha da equipe. Sucesso propaga via onAuthStateChanged (App). */
export default function LoginForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);
  const [resetMsg, setResetMsg] = useState<string | null>(null);

  const doLogin = async () => {
    setError(null);
    setBusy(true);
    try {
      await signInEmail(email, password);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Falha no login");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-2">
      <input
        className={inputCls}
        placeholder="email da equipe"
        autoComplete="email"
        // eslint-disable-next-line jsx-a11y/no-autofocus
        autoFocus
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />
      <input
        className={inputCls}
        placeholder="senha"
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") void doLogin();
        }}
      />
      <button
        type="button"
        disabled={busy}
        className="rounded-md bg-olive-700 px-3 py-1 text-sm text-white hover:bg-olive-800 disabled:opacity-60"
        onClick={() => void doLogin()}
      >
        {busy ? "Entrando…" : "Entrar"}
      </button>
      <button
        type="button"
        disabled={resetBusy}
        className="text-sm text-stone-600 underline hover:text-stone-900 disabled:opacity-60"
        onClick={() => {
          setError(null);
          setResetMsg(null);
          setResetBusy(true);
          sendResetEmail(email)
            .then(() => setResetMsg(`Link enviado a ${email.trim()}. Verifique a caixa de entrada.`))
            .catch((e: unknown) => setError(e instanceof Error ? e.message : "Falha ao enviar link"))
            .finally(() => setResetBusy(false));
        }}
      >
        {resetBusy ? "Enviando…" : "Esqueci a senha"}
      </button>
      {resetMsg && <p className="text-sm text-olive-700">{resetMsg}</p>}
      {error && <p className="text-sm text-red-700">{error}</p>}
    </div>
  );
}
