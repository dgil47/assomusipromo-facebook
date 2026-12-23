import type { RootScreens, RootTexts } from "../root-screens";

const FRENCH: RootTexts = {
  lang: "fr",
  dir: "ltr",
  missingChunkTitle: "L’application a été mise à jour",
  missingChunk: "Rechargez la page pour charger la nouvelle version.",
  reload: "Recharger",
  errorTitle: "Une erreur est survenue",
  errorDescription: "Réessayez dans un instant.",
  retry: "Réessayer",
  errorDetails: "Détails de l’erreur",
  notFound: "Page introuvable",
  notFoundDescription: "Cette page n’existe pas.",
  home: "Retour à l’accueil",
  starterEyebrow: "AssoMusiPromo",
  starterHint: () => <></>,
};

const screens: RootScreens = {
  resolveLocale: () => "fr",
  texts: () => FRENCH,
};

export default screens;
