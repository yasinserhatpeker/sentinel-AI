import { defineCopy } from "./index";

/** Dashboard section names, shared by the side menu, the page title and the tour. */
export const navLabels = defineCopy({
  tr: { home: "Ana sayfa", overview: "Genel durum", service: "Servisler", incidents: "Olaylar", experiments: "Deneyler", setup: "Kurulum" },
  en: { home: "Home", overview: "Overview", service: "Services", incidents: "Incidents", experiments: "Experiments", setup: "Setup" },
});

export type NavKey = keyof ReturnType<typeof navLabels>;
