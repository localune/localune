import { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate, Navigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowLeft,
  Download,
  LockKeyhole,
  Eye,
  EyeOff,
  X,
} from "lucide-react";
import { requestInstall } from "./sandbox";
import App from "../src/App";
import { AccountContext } from "../src/account-context";
import { Button } from "../src/components/ui/button";
import { pl, t, visitor, hasExample, resetWorkspaces } from "./fixtures";
import "../src/styles.css";
import "../src/localune.css";
import "./tour.css";

const home = pl ? "/pl/" : "/";
const install = home + "install/";
function Welcome({ enter }: { enter: () => void }) {
  const [visible, toggle] = useState(false);
  return (
    <main className="account-entry">
      <div className="account-entry-brand">
        <img className="brand-symbol" src="/try/station.svg" alt="" />
        <strong>Localune</strong>
      </div>
      <section className="account-entry-card" aria-labelledby="account-heading">
        <div className="account-entry-icon">
          <LockKeyhole size={23} />
        </div>
        <div className="eyebrow">
          {t("INTERACTIVE DEMO", "DEMO INTERAKTYWNE")}
        </div>
        <h1 id="account-heading">{t("Welcome back.", "Witaj ponownie.")}</h1>
        <p className="account-entry-intro">
          {t(
            "Your demo account is ready. Sign in to explore sample chats, films and music. No registration required.",
            "Konto demonstracyjne jest gotowe. Zaloguj się, żeby zobaczyć rozmowy, filmy i muzykę. Bez rejestracji.",
          )}
        </p>
        <form
          className="account-form"
          autoComplete="off"
          onSubmit={(e) => {
            e.preventDefault();
            enter();
          }}
        >
          <label>
            {t("Username", "Login")}
            <input value={visitor.username} readOnly autoComplete="off" />
          </label>
          <label>
            {t("Password", "Hasło")}
            <span className="account-password-input">
              <input
                value="localune-demo"
                readOnly
                type={visible ? "text" : "password"}
                autoComplete="off"
              />
              <button
                type="button"
                aria-label={t("Show password", "Pokaż hasło")}
                className="icon-button"
                aria-pressed={visible}
                onClick={() => toggle(!visible)}
              >
                {visible ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </span>
          </label>
          <Button type="submit">
            {t("Sign in", "Zaloguj się")}
            <ArrowRight size={16} />
          </Button>
        </form>
      </section>
    </main>
  );
}
const sections = [
  ["/chat", t("Chat", "Czat")],
  ["/chat/tokyo", t("Photo", "Zdjęcie")],
  ["/chat/music", t("Music", "Muzyka")],
  ["/chat/film", t("Film", "Film")],
  ["/chat/ferry", t("Podcast", "Podcast")],
  ["/library", t("Library", "Biblioteka")],
];
export function Tour() {
  const cache = useQueryClient();
  const [active, setActive] = useState(false);
  const { pathname } = useLocation(),
    navigate = useNavigate();
  const dialog = useRef<HTMLDialogElement>(null);
  const valid = hasExample(pathname);
  // A finished example should open at its last question, including on short screens.
  useEffect(() => {
    if (!active || !pathname.startsWith("/chat/")) return;
    let frame = 0;
    const showQuestion = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const panel = document.querySelector(".chat-transcript");
        const question =
          panel?.querySelectorAll<HTMLElement>(".chat-message.user");
        if (!panel || !question?.length) return;
        observer.disconnect();
        panel.scrollTop +=
          question[question.length - 1].getBoundingClientRect().top -
          panel.getBoundingClientRect().top -
          8;
      });
    };
    const observer = new MutationObserver(showQuestion);
    observer.observe(document.getElementById("root")!, {
      childList: true,
      subtree: true,
    });
    showQuestion();
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [active, pathname]);
  useEffect(() => {
    const open = () => dialog.current?.showModal();
    const click = (e: MouseEvent) => {
      if (!(e.target instanceof Element)) return;
      const link = e.target.closest("a")?.getAttribute("href");
      if (link?.startsWith("#/") && !hasExample(link.slice(1).split("?")[0])) {
        e.preventDefault();
        e.stopPropagation();
        open();
        return;
      }
      if (
        e.target.closest(
          '.controller-deliverables button,input[type=file],button[aria-label*="dictat" i],button[title*="record" i]',
        )
      ) {
        e.preventDefault();
        e.stopPropagation();
        open();
      }
    };
    const send = (e: Event) => {
      const el = e.target;
      if (!(el instanceof Element) || !el.closest(".shared-chat-composer"))
        return;
      if (
        e instanceof KeyboardEvent &&
        (e.key !== "Enter" ||
          e.shiftKey ||
          e.isComposing ||
          !el.matches("textarea"))
      )
        return;
      if (!el.closest("form")?.querySelector("textarea")?.value.trim()) return;
      e.preventDefault();
      e.stopPropagation();
      open();
    };
    const blockFiles = (e: DragEvent | ClipboardEvent) => {
      const transfer = "dataTransfer" in e ? e.dataTransfer : e.clipboardData;
      if (!transfer?.files.length) return;
      e.preventDefault();
      e.stopPropagation();
      open();
    };
    document.addEventListener("drop", blockFiles, true);
    document.addEventListener("paste", blockFiles, true);
    window.addEventListener("tour-install", open);
    document.addEventListener("submit", send, true);
    document.addEventListener("keydown", send, true);
    document.addEventListener("click", click, true);
    return () => {
      document.removeEventListener("drop", blockFiles, true);
      document.removeEventListener("paste", blockFiles, true);
      window.removeEventListener("tour-install", open);
      document.removeEventListener("submit", send, true);
      document.removeEventListener("keydown", send, true);
      document.removeEventListener("click", click, true);
    };
  }, []);
  useEffect(() => {
    if (active && !valid) requestInstall();
  }, [active, valid]);
  return (
    <>
      <header className="tour-bar">
        <a href={home} className="tour-back" aria-label="Localune">
          <ArrowLeft size={15} />
          <span>Localune</span>
        </a>
        {active ? (
          <nav aria-label={t("Demo examples", "Przykłady demonstracyjne")}>
            {sections.map(([link, label]) => (
              <NavLink end key={link} to={link}>
                {label}
              </NavLink>
            ))}
          </nav>
        ) : (
          <span>{t("Try Localune", "Wypróbuj Localune")}</span>
        )}
        <a
          className="tour-download"
          aria-label={t("Download Localune", "Pobierz Localune")}
          href={install}
        >
          <Download size={15} />
          {t("Download", "Pobierz")}
        </a>
      </header>
      {!active ? (
        <Welcome
          enter={() => {
            if (!valid || pathname === "/")
              navigate("/chat", { replace: true });
            setActive(true);
          }}
        />
      ) : !valid ? (
        <Navigate to="/chat" replace />
      ) : (
        <AccountContext.Provider
          value={{
            mode: "accounts",
            user: visitor,
            signOut: async () => {
              cache.clear();
              resetWorkspaces();
              sessionStorage.clear();
              localStorage.clear();
              setActive(false);
              navigate("/", { replace: true });
            },
          }}
        >
          <App />
        </AccountContext.Provider>
      )}
      <dialog
        ref={dialog}
        className="tour-dialog"
        aria-labelledby="tour-title"
        onClick={(e) => {
          if (e.target === dialog.current) dialog.current.close();
        }}
      >
        <section>
          <button
            className="tour-close"
            type="button"
            aria-label={t("Close", "Zamknij")}
            onClick={() => dialog.current?.close()}
          >
            <X size={20} />
          </button>
          <div className="eyebrow">
            {t("INTERACTIVE DEMO", "DEMO INTERAKTYWNE")}
          </div>
          <h2 id="tour-title">
            {t("Ready to create your own?", "Chcesz stworzyć coś własnego?")}
          </h2>
          <p>
            {t(
              "This demo lets you explore sample projects. Install Localune for free to run AI on your computer. Nothing you type here is sent to a model.",
              "To demo z przykładowymi projektami. Pobierz bezpłatnie Localune i uruchom AI na własnym komputerze. Wpisany tekst nie trafia do modelu.",
            )}
          </p>
          <div className="tour-actions">
            <a href={install}>
              <Download size={16} />
              {t("Download Localune", "Pobierz Localune")}
            </a>
            <button onClick={() => dialog.current?.close()}>
              {t("Keep exploring", "Wróć do demo")}
            </button>
          </div>
        </section>
      </dialog>
    </>
  );
}
