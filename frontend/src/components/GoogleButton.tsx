import { useEffect, useRef, useState } from "react";
import { getAuthConfig, googleSignIn } from "../api";

type GoogleId = {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void;
  renderButton: (el: HTMLElement, o: Record<string, string | number>) => void;
};
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

const SCRIPT = "https://accounts.google.com/gsi/client";

function loadScript(): Promise<void> {
  if (window.google?.accounts) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${SCRIPT}"]`);
    const el = existing ?? Object.assign(document.createElement("script"), { src: SCRIPT, async: true });
    el.addEventListener("load", () => resolve());
    el.addEventListener("error", () => reject(new Error("Google sign-in couldn't load")));
    if (!existing) document.head.appendChild(el);
  });
}

/** "Sign in with Google". Renders nothing unless the server has GOOGLE_CLIENT_ID set. */
export default function GoogleButton({ onDone }: { onDone: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [enabled, setEnabled] = useState(false);
  const [error, setError] = useState("");
  const done = useRef(onDone);
  done.current = onDone; // always call the latest, without re-initializing Google when it changes

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { google_client_id } = await getAuthConfig();
        if (!google_client_id) return;
        await loadScript();
        if (cancelled || !box.current || !window.google) return;
        window.google.accounts.id.initialize({
          client_id: google_client_id,
          callback: async ({ credential }) => {
            setError("");
            try {
              await googleSignIn(credential);
              done.current();
            } catch (err) {
              setError((err as Error).message);
            }
          },
        });
        window.google.accounts.id.renderButton(box.current, {
          theme: "outline",
          size: "large",
          text: "continue_with",
          width: Math.min(box.current.clientWidth || 320, 400),
        });
        setEnabled(true);
      } catch {
        /* Google blocked or offline: email login still works, so stay quiet. */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="google" hidden={!enabled && !error}>
      <div ref={box} />
      {error && <p className="error" role="alert">{error}</p>}
      {enabled && <p className="muted small-print">or use your email</p>}
    </div>
  );
}
