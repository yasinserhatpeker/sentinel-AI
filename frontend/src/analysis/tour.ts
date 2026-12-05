/** First-visit tour: pure step list, navigation and the browser-local "seen" flag. */
export type TourTarget = "home" | "overview" | "service" | "incidents" | "experiments";

export interface TourStep { id: string; target: TourTarget; title: string; text: string; link?: { to: string; label: string } }

export const TOUR_STORAGE_KEY = "sentinel-dashboard-intro-seen";

export const TOUR_STEPS: TourStep[] = [
  { id: "welcome", target: "home", title: "Ben Sentinel", text: "Servislerinizi izler, olağan dışı dakikaları size gösteririm. Ana sayfada neler yaptığımı ve ekranları kısaca anlattım." },
  { id: "overview", target: "overview", title: "Genel durum", text: "Sistemin şu anki durumunu burada tek cümleyle özetlerim. Ritim şeridindeki turuncu işaretler fark ettiğim dakikalardır.", link: { to: "/genel-durum", label: "Sayfayı aç" } },
  { id: "service", target: "service", title: "Servisler", text: "Bir servisin yanıt süresini, hatalarını ve trafiğini burada görürsünüz. Gölgeli alan o servisin normal aralığıdır.", link: { to: "/servisler", label: "Sayfayı aç" } },
  { id: "incidents", target: "incidents", title: "Olaylar", text: "Birbiriyle ilişkili sapmaları tek olayda toplarım. İsterseniz olası nedeni ve önce nereye bakmanız gerektiğini de çıkarırım.", link: { to: "/olaylar", label: "Sayfayı aç" } },
  { id: "experiments", target: "experiments", title: "Deneyler", text: "Yerel ortamda bilerek bir arıza başlatıp ne kadar sürede fark ettiğimi görebilirsiniz. Süre dolunca servis eski haline döner.", link: { to: "/deneyler", label: "Sayfayı aç" } },
  { id: "replay", target: "home", title: "Hazırsınız", text: "Turu istediğiniz zaman Ana sayfadan yeniden başlatabilirsiniz." },
];

/** Moves forward; past the last step the tour is finished (null). */
export function nextStep(index: number, total = TOUR_STEPS.length): number | null {
  return index + 1 >= total ? null : index + 1;
}

export function previousStep(index: number): number {
  return Math.max(0, index - 1);
}

interface FlagStorage { getItem(key: string): string | null; setItem(key: string, value: string): void }

/** A storage error counts as "seen" so the tour can never loop. */
export function shouldAutoStart(storage: FlagStorage | null | undefined): boolean {
  try {
    return Boolean(storage) && storage!.getItem(TOUR_STORAGE_KEY) !== "1";
  } catch {
    return false;
  }
}

export function markSeen(storage: FlagStorage | null | undefined): void {
  try {
    storage?.setItem(TOUR_STORAGE_KEY, "1");
  } catch {
    // Private mode or a full store: the tour simply may show again next time.
  }
}
