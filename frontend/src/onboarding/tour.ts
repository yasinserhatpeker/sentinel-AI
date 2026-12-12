/** First-visit tour: pure step list, navigation and the browser-local "seen" flag. */
import { defineCopy } from "../i18n";

export type TourTarget = "home" | "overview" | "service" | "incidents" | "experiments";

export interface TourStep { id: string; target: TourTarget; title: string; text: string; link?: { to: string; label: string } }

export const TOUR_STORAGE_KEY = "sentinel-dashboard-intro-seen";

const steps = defineCopy<TourStep[]>({
  tr: [
    { id: "welcome", target: "home", title: "SentinelAI’a hoş geldiniz", text: "SentinelAI servislerinizi izler ve olağan dışı dakikaları gösterir. Bu tur ekranları kısaca tanıtır. İlk servisinizi Kurulum sayfasından bağlarsınız." },
    { id: "overview", target: "overview", title: "Genel durum", text: "Kaç olayın sürdüğü, hangi servislerin normalinden saptığı ve en yavaş servis burada. Sapma haritasında koyulaşan kareler sapma görülen dakikalardır.", link: { to: "/genel-durum", label: "Sayfayı aç" } },
    { id: "service", target: "service", title: "Servisler", text: "Bir servisin yanıt süresini, hatalarını ve trafiğini burada görürsünüz. Gölgeli alan o servisin normal aralığıdır.", link: { to: "/servisler", label: "Sayfayı aç" } },
    { id: "incidents", target: "incidents", title: "Olaylar", text: "Birbiriyle ilişkili sapmalar tek olayda toplanır. İsterseniz olası neden ve önce nereye bakılacağı Sentinel önerisi olarak hazırlanır.", link: { to: "/olaylar", label: "Sayfayı aç" } },
    { id: "experiments", target: "experiments", title: "Deneyler", text: "Demo ortamında bilerek bir arıza başlatıp ne kadar sürede fark edildiğini görebilirsiniz. Süre dolunca servis eski haline döner.", link: { to: "/deneyler", label: "Sayfayı aç" } },
    { id: "replay", target: "home", title: "Hazırsınız", text: "Turu istediğiniz zaman hesap menüsünden ya da Başlarken sayfasından yeniden başlatabilirsiniz." },
  ],
  en: [
    { id: "welcome", target: "home", title: "Welcome to SentinelAI", text: "SentinelAI watches your services and shows the minutes that look unusual. This tour introduces each screen. You connect your first service on the Setup page." },
    { id: "overview", target: "overview", title: "Overview", text: "How many incidents are running, which services are off their normal and the slowest service are shown here. Darker squares on the deviation map are minutes with a deviation.", link: { to: "/genel-durum", label: "Open page" } },
    { id: "service", target: "service", title: "Services", text: "See a service's response time, errors and traffic here. The shaded band is that service's normal range.", link: { to: "/servisler", label: "Open page" } },
    { id: "incidents", target: "incidents", title: "Incidents", text: "Related deviations are grouped into one incident. If you like, the likely cause and what to check first are prepared as a Sentinel suggestion.", link: { to: "/olaylar", label: "Open page" } },
    { id: "experiments", target: "experiments", title: "Experiments", text: "Start a fault on purpose in the demo environment and see how quickly it is noticed. The service goes back to normal when time is up.", link: { to: "/deneyler", label: "Open page" } },
    { id: "replay", target: "home", title: "You're all set", text: "You can restart the tour at any time from the account menu or the Get started page." },
  ],
});

/**
 * The tour in the current language. Both languages have the same steps in the same order.
 * Experiments exist only in the demo project, so other projects skip that step.
 */
export const tourSteps = (withExperiments = true): TourStep[] =>
  steps().filter((step) => withExperiments || step.target !== "experiments");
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
