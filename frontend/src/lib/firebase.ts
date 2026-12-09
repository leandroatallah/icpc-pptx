import { getApps, initializeApp, type FirebaseApp } from "firebase/app";
import {
  getAuth,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  type Auth,
} from "firebase/auth";

let app: FirebaseApp | null = null;

export function firebaseConfigured(): boolean {
  return Boolean(import.meta.env.VITE_FIREBASE_API_KEY);
}

export function getFirebaseApp(): FirebaseApp | null {
  if (!firebaseConfigured()) return null;
  if (app) return app;
  if (getApps().length > 0) {
    app = getApps()[0]!;
    return app;
  }
  app = initializeApp({
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY as string,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN as string | undefined,
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID as string | undefined,
  });
  return app;
}

export function getFirebaseAuth(): Auth | null {
  const fb = getFirebaseApp();
  return fb ? getAuth(fb) : null;
}

export async function signInEmail(email: string, password: string) {
  const auth = getFirebaseAuth();
  if (!auth) throw new Error("Firebase não configurado (VITE_FIREBASE_API_KEY)");
  return signInWithEmailAndPassword(auth, email, password);
}

export async function currentIdToken(): Promise<string | null> {
  const auth = getFirebaseAuth();
  if (!auth?.currentUser) return null;
  return auth.currentUser.getIdToken();
}

export async function sendResetEmail(email: string) {
  const auth = getFirebaseAuth();
  if (!auth) throw new Error("Firebase não configurado (VITE_FIREBASE_API_KEY)");
  const target = email.trim();
  if (!target) throw new Error("Digite o email da equipe para receber o link.");
  try {
    await sendPasswordResetEmail(auth, target);
  } catch (e: unknown) {
    if (e instanceof Error && "code" in e && e.code === "auth/user-not-found") {
      throw new Error("Email não cadastrado.");
    }
    throw e;
  }
}
