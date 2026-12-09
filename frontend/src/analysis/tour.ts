/** First-visit tour: pure step list, navigation and the browser-local "seen" flag. */
import { defineCopy } from "../i18n";

export type TourTarget = "home" | "overview" | "service" | "incidents" | "experiments";

export interface TourStep { id: string; target: TourTarget; title: string; text: string; link?: { to: string; label: string } }

export const TOUR_STORAGE_KEY = "sentinel-dashboard-intro-seen";

const steps = defineCopy<TourStep[]>({
  tr: [
    { id: "welcome", target: "home", title: "Ben Sentinel", text: "Servislerinizi izler, olağan dışı dakikaları size gösteririm. Ana sayfada neler yaptığımı ve ekranları kısaca anlattım." },
    { id: "overview", target: "overview", title: "Genel durum", text: "Sistemin şu anki durumunu burada tek cümleyle özetlerim. Ritim şeridindeki turuncu işaretler fark ettiğim dakikalardır.", link: { to: "/genel-durum", label: "Sayfayı aç" } },
    { id: "service", target: "service", title: "Servisler", text: "Bir servisin yanıt süresini, hatalarını ve trafiğini burada görürsünüz. Gölgeli alan o servisin normal aralığıdır.", link: { to: "/servisler", label: "Sayfayı aç" } },
    { id: "incidents", target: "incidents", title: "Olaylar", text: "Birbiriyle ilişkili sapmaları tek olayda toplarım. İsterseniz olası nedeni ve önce nereye bakmanız gerektiğini de çıkarırım.", link: { to: "/olaylar", label: "Sayfayı aç" } },
    { id: "experiments", target: "experiments", title: "Deneyler", text: "Demo ortamında bilerek bir arıza başlatıp ne kadar sürede fark ettiğimi görebilirsiniz. Süre dolunca servis eski haline döner.", link: { to: "/deneyler", label: "Sayfayı aç" } },
    { id: "replay", target: "home", title: "Hazırsınız", text: "Turu istediğiniz zaman Ana sayfadan yeniden başlatabilirsiniz." },
  ],
  en: [
    { id: "welcome", target: "home", title: "I'm Sentinel", text: "I watch your services and show you the minutes that look unusual. The home page has a short tour of what I do and of each screen." },
    { id: "overview", target: "overview", title: "Overview", text: "Here I sum up how the system is doing in one sentence. Orange marks on the rhythm strip are the minutes I noticed.", link: { to: "/genel-durum", label: "Open page" } },
    { id: "service", target: "service", title: "Services", text: "See a service's response time, errors and traffic here. The shaded band is that service's normal range.", link: { to: "/servisler", label: "Open page" } },
    { id: "incidents", target: "incidents", title: "Incidents", text: "I group related deviations into one incident. If you like, I can also work out the likely cause and what to check first.", link: { to: "/olaylar", label: "Open page" } },
    { id: "experiments", target: "experiments", title: "Experiments", text: "Start a fault on purpose in the demo environment and see how quickly I notice it. The service goes back to normal when time is up.", link: { to: "/deneyler", label: "Open page" } },
    { id: "replay", target: "home", title: "You're all set", text: "You can restart the tour from the home page at any time." },
  ],
});

/** The tour in the current language. Both languages have the same steps in the same order. */
export const tourSteps = (): TourStep[] => steps();
export const TOUR_STEP_COUNT = 6;

/** Moves forward; past the last step the tour is finished (null). */
export function nextStep(index: number, total = TOUR_STEP_COUNT): number | null {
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
