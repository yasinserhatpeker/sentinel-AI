import { defineCopy } from "./index";

/** Dashboard section names, shared by the side menu, the page title and the tour. */
export const navLabels = defineCopy({
  tr: { home: "Ana sayfa", overview: "Genel durum", service: "Servisler", incidents: "Olaylar", experiments: "Deneyler", setup: "Kurulum", team: "Ekip", history: "Değişiklik geçmişi" },
  en: { home: "Home", overview: "Overview", service: "Services", incidents: "Incidents", experiments: "Experiments", setup: "Setup", team: "Team", history: "Change history" },
});

export type NavKey = keyof ReturnType<typeof navLabels>;
