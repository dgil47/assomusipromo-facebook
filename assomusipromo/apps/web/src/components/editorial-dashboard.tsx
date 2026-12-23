import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";

import {
  approveDraft,
  createNews,
  editorialDraftsQuery,
  editorialNewsQuery,
  generateDraft,
  rejectDraft,
  updateDraft,
} from "@/editorial-api";
import type { DraftRead } from "@/api/generated/types.gen";

const INPUT_CLASS =
  "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100";
const BUTTON_CLASS =
  "rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50";
const SECONDARY_CLASS =
  "rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50";

const STATUS_LABELS: Record<string, string> = {
  pending: "À relire",
  approved: "Approuvé",
  rejected: "Rejeté",
  publishing: "Publication en cours",
  published: "Publié",
};

const formatDate = (value: string) =>
  new Date(value).toLocaleString("fr-FR", { timeZone: "Europe/Paris", dateStyle: "medium", timeStyle: "short" });

type Run = (key: string, action: () => Promise<unknown>, success: string) => Promise<void>;

const DraftCard = ({ draft, pending, run }: { draft: DraftRead; pending: string | null; run: Run }) => {
  const [content, setContent] = useState(draft.content);
  const [theme, setTheme] = useState(draft.theme);
  const [imageUrl, setImageUrl] = useState(draft.image_url ?? "");
  const locked = pending !== null || draft.status === "publishing" || draft.status === "published";

  const publish = () => {
    if (window.confirm("Publier maintenant ce texte sur la page Facebook AssoMusiPromo ?")) {
      void run(`publish-${draft.id}`, () => approveDraft(draft.id, false), "Publication Facebook confirmée.");
    }
  };

  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{draft.week_key}</p>
          <h3 className="text-lg font-semibold text-slate-900">{draft.theme}</h3>
        </div>
        <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
          {STATUS_LABELS[draft.status] ?? draft.status}
        </span>
      </div>
      {draft.is_external_event ? (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Événement extérieur : vérifier que le texte ne suggère aucune organisation par AssoMusiPromo.
        </p>
      ) : null}
      <label className="mt-4 block text-sm font-medium text-slate-700">
        Sujet
        <input className={`${INPUT_CLASS} mt-1`} value={theme} onChange={(event) => setTheme(event.target.value)} disabled={locked} />
      </label>
      <label className="mt-3 block text-sm font-medium text-slate-700">
        Texte du post
        <textarea className={`${INPUT_CLASS} mt-1`} rows={8} value={content} onChange={(event) => setContent(event.target.value)} disabled={locked} />
      </label>
      <label className="mt-3 block text-sm font-medium text-slate-700">
        URL de la photo
        <input className={`${INPUT_CLASS} mt-1`} value={imageUrl} onChange={(event) => setImageUrl(event.target.value)} disabled={locked} />
      </label>
      {draft.image_url ? <img className="mt-3 max-h-64 rounded-lg object-cover" src={draft.image_url} alt="Illustration du brouillon" /> : null}
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {draft.source_urls.map((url) => (
          <a key={url} className="text-emerald-700 underline" href={url} target="_blank" rel="noreferrer">
            Source
          </a>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <button
          className={SECONDARY_CLASS}
          disabled={locked}
          onClick={() => void run(`update-${draft.id}`, () => updateDraft(draft.id, content, theme, imageUrl || null), "Brouillon enregistré.")}
        >
          Enregistrer
        </button>
        <button
          className={SECONDARY_CLASS}
          disabled={locked}
          onClick={() => void run(`simulate-${draft.id}`, () => approveDraft(draft.id, true), "Simulation terminée : rien n’a été publié.")}
        >
          Simuler
        </button>
        <button
          className={SECONDARY_CLASS}
          disabled={locked}
          onClick={() => void run(`reject-${draft.id}`, () => rejectDraft(draft.id), "Brouillon rejeté.")}
        >
          Rejeter
        </button>
        <button className={BUTTON_CLASS} disabled={locked} onClick={publish}>
          Approuver et publier
        </button>
      </div>
      {draft.facebook_post_id ? (
        <a
          className="mt-3 inline-block text-sm text-emerald-700 underline"
          href={`https://www.facebook.com/${draft.facebook_post_id}`}
          target="_blank"
          rel="noreferrer"
        >
          Voir la publication Facebook
        </a>
      ) : null}
    </article>
  );
};

export const EditorialDashboard = () => {
  const queryClient = useQueryClient();
  const news = useQuery(editorialNewsQuery);
  const drafts = useQuery(editorialDraftsQuery);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [eventDate, setEventDate] = useState("");

  const run: Run = async (key, action, success) => {
    setPending(key);
    setError(null);
    setNotice(null);
    try {
      await action();
      await queryClient.invalidateQueries({ queryKey: ["editorial"] });
      setNotice(success);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "La requête a échoué.");
    } finally {
      setPending(null);
    }
  };

  const submitNews = (event: FormEvent) => {
    event.preventDefault();
    void run(
      "news",
      async () => {
        await createNews({
          title,
          body,
          source_url: sourceUrl || null,
          image_url: imageUrl || null,
          event_date: eventDate || null,
        });
        setTitle("");
        setBody("");
        setSourceUrl("");
        setImageUrl("");
        setEventDate("");
      },
      "Actualité ajoutée."
    );
  };

  return (
    <main className="min-h-full bg-slate-50 px-4 py-8 text-slate-900">
      <div className="mx-auto max-w-6xl">
        <header className="rounded-2xl bg-emerald-900 p-6 text-white">
          <p className="text-sm font-medium text-emerald-200">AssoMusiPromo · Pornichet</p>
          <h1 className="mt-1 text-3xl font-semibold">Publications Facebook</h1>
          <p className="mt-2 max-w-3xl text-sm text-emerald-100">
            Préparez chaque semaine un post à partir du site, de vos actualités et de l’agenda artistique municipal. Aucun tarif ne doit apparaître et rien n’est publié sans votre action.
          </p>
        </header>
        {error ? <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p> : null}
        {notice ? <p role="status" className="mt-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p> : null}
        <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.4fr]">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-xl font-semibold">Ajouter une actualité</h2>
            <form className="mt-4 space-y-3" onSubmit={submitNews}>
              <label className="block text-sm font-medium">
                Titre
                <input className={`${INPUT_CLASS} mt-1`} required value={title} onChange={(event) => setTitle(event.target.value)} />
              </label>
              <label className="block text-sm font-medium">
                Texte
                <textarea className={`${INPUT_CLASS} mt-1`} required rows={5} value={body} onChange={(event) => setBody(event.target.value)} />
              </label>
              <label className="block text-sm font-medium">
                Date de l’événement
                <input type="date" className={`${INPUT_CLASS} mt-1`} value={eventDate} onChange={(event) => setEventDate(event.target.value)} />
              </label>
              <label className="block text-sm font-medium">
                URL de la source
                <input type="url" className={`${INPUT_CLASS} mt-1`} value={sourceUrl} onChange={(event) => setSourceUrl(event.target.value)} />
              </label>
              <label className="block text-sm font-medium">
                URL de la photo
                <input type="url" className={`${INPUT_CLASS} mt-1`} value={imageUrl} onChange={(event) => setImageUrl(event.target.value)} />
              </label>
              <p className="text-xs text-slate-500">Utilisez uniquement des photos dont vous détenez les droits.</p>
              <button className={BUTTON_CLASS} disabled={pending !== null} type="submit">Ajouter l’actualité</button>
            </form>
            <div className="mt-6 space-y-3">
              <h3 className="font-semibold">Actualités enregistrées</h3>
              {news.isLoading ? <p className="text-sm text-slate-500">Chargement…</p> : null}
              {news.data?.length === 0 ? <p className="text-sm text-slate-500">Aucune actualité pour le moment.</p> : null}
              {news.data?.map((item) => (
                <div key={item.id} className="rounded-lg bg-slate-50 p-3 text-sm">
                  <p className="font-medium">{item.title}</p>
                  <p className="mt-1 whitespace-pre-wrap text-slate-600">{item.body}</p>
                  {item.event_date ? <p className="mt-1 text-xs text-slate-500">{item.event_date}</p> : null}
                </div>
              ))}
            </div>
          </section>
          <section>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-xl font-semibold">Brouillons hebdomadaires</h2>
              <button
                className={BUTTON_CLASS}
                disabled={pending !== null}
                onClick={() => void run("generate", () => generateDraft(true), "Brouillon prêt à relire.")}
              >
                {pending === "generate" ? "Préparation…" : "Préparer le brouillon de la semaine"}
              </button>
            </div>
            {drafts.isLoading ? <p className="text-sm text-slate-500">Chargement…</p> : null}
            {drafts.data?.length === 0 ? <p className="rounded-lg bg-white p-4 text-sm text-slate-500">Aucun brouillon. Lancez une première préparation.</p> : null}
            <div className="space-y-4">
              {drafts.data?.map((draft) => (
                <DraftCard key={`${draft.id}-${draft.updated_at}`} draft={draft} pending={pending} run={run} />
              ))}
            </div>
          </section>
        </div>
      </div>
    </main>
  );
};
