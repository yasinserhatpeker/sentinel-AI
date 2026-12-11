import { defineCopy } from "../i18n";

/** Static Başlarken copy in a neutral voice, no question or slogan headings (spec dashboard-ui-refresh). */
export const homeCopy = defineCopy({
  tr: {
    intro: {
      say: "SentinelAI servislerinizi dakika dakika izler ve olağan dışı bir şey olduğunda hemen gösterir.",
      note: "SentinelAI ölçümleri, olayları ve inceleme adımlarını tek yerde toplar. Bir sorun çıktığında hangi servisin etkilendiğini, ne zaman başladığını ve nereye bakmanız gerektiğini görürsünüz.",
    },
    flow: [
      { title: "Ölçümler toplanır", text: "Her servisin istekleri, hataları, yanıt süresi ve kaynak kullanımı her dakika kaydedilir." },
      { title: "Sapmalar bulunur", text: "Her dakika servisin alışılmış davranışıyla karşılaştırılır. Farklı çıkan dakikalar turuncu işaretlenir." },
      { title: "İlgili sapmalar birleşir", text: "Aynı anda, birbirine bağlı servislerde görülen sapmalar tek olayda toplanır." },
      { title: "Öneri hazırlanır", text: "Olay sayfasında, istediğinizde olası neden ve önce nereye bakılacağı Sentinel önerisi olarak gösterilir." },
    ],
    screens: [
      { to: "/genel-durum", title: "Genel durum", shows: "Sistemin şu anki hali, seçilen aralığın ritmi ve servis tablosu.", when: "Güne başlarken ya da bir şeyler ters gidiyor gibi göründüğünde." },
      { to: "/servisler", title: "Servisler", shows: "Bir servisin yanıt süresi, hataları ve trafiği, normal aralığıyla birlikte.", when: "Belirli bir servisi yakından incelemek istediğinizde." },
      { to: "/olaylar", title: "Olaylar", shows: "Açılan olaylar, bulgular, kanıtlar ve inceleme adımları.", when: "Bir sapmanın nedenini anlamak ve olayı kapatmak için." },
      { to: "/deneyler", title: "Deneyler", shows: "Demo ortamındaki bir serviste kontrollü arıza başlatıp nasıl fark edildiğini izleme.", when: "Neyin ne kadar sürede yakalandığını görmek için." },
    ],
    terms: [
      { term: "Sapma", text: "Bir dakikanın ölçümlerinin servisin olağan davranışından belirgin biçimde ayrılması." },
      { term: "Normal aralık", text: "Servisin yakın geçmişte çoğunlukla kaldığı değerler. Grafiklerde gölgeli alanla gösterilir." },
      { term: "p95", text: "İsteklerin yüzde 95’inin bu süreden hızlı tamamlandığı değer. En yavaş isteklerin nasıl olduğunu gösterir." },
      { term: "Olay", text: "Birbiriyle ilişkili sapmaların toplandığı kayıt. Durumu Açık, İncelemede ya da Çözüldü olur." },
      { term: "İnceleme adımları", text: "Olay özetinden çıkarılan, önce bakılacak yerler." },
      { term: "Veri gelmiyor", text: "Servisten son birkaç dakikadır ölçüm gelmiyor. Bu, servisin sağlıklı olduğu anlamına gelmez." },
      { term: "Deney", text: "Demo ortamında bilerek başlatılan ve süresi dolunca kendiliğinden biten arıza." },
    ],
    notes: [
      "SentinelAI servislere kendi başına müdahale etmez.",
      "Deneyler yalnızca demo ortamında çalışır, süre dolunca servis eski haline döner.",
    ],
  },
  en: {
    intro: {
      say: "SentinelAI watches your services minute by minute and shows you right away when something looks unusual.",
      note: "SentinelAI keeps measurements, incidents and investigation steps in one place. When something goes wrong, you see which service is affected, when it started and where to look.",
    },
    flow: [
      { title: "Measurements come in", text: "Requests, errors, response time and resource use are recorded for every service, every minute." },
      { title: "Changes are spotted", text: "Each minute is compared with how the service usually behaves. Minutes that stand out are marked in orange." },
      { title: "Related changes are grouped", text: "Changes that happen at the same time in connected services go into one incident." },
      { title: "A suggestion is prepared", text: "On the incident page, the likely cause and what to check first are shown as a Sentinel suggestion whenever you ask." },
    ],
    screens: [
      { to: "/genel-durum", title: "Overview", shows: "How the system is doing right now, the rhythm of the chosen range and the services table.", when: "When you start your day, or when something seems off." },
      { to: "/servisler", title: "Services", shows: "A service's response time, errors and traffic, with its normal range.", when: "When you want a closer look at one service." },
      { to: "/olaylar", title: "Incidents", shows: "Open and resolved incidents, with findings, evidence and investigation steps.", when: "To understand why something changed and to close the incident." },
      { to: "/deneyler", title: "Experiments", shows: "Start a controlled fault on a demo service and watch how it is noticed.", when: "To see what gets caught and how quickly." },
    ],
    terms: [
      { term: "Deviation", text: "A minute whose measurements clearly differ from the service's usual behavior." },
      { term: "Normal range", text: "The values the service mostly stayed within recently. Shown as the shaded band on charts." },
      { term: "p95", text: "95 percent of requests finish faster than this. It shows how the slowest requests are doing." },
      { term: "Incident", text: "A record that groups related deviations. Its status is Open, Investigating or Resolved." },
      { term: "Investigation steps", text: "The places to check first, drawn from the incident summary." },
      { term: "No data", text: "No measurements have arrived from the service for the last few minutes. That doesn't mean the service is healthy." },
      { term: "Experiment", text: "A fault started on purpose in the demo environment that ends on its own when time runs out." },
    ],
    notes: [
      "SentinelAI never changes your services on its own.",
      "Experiments run only in the demo environment, and the service goes back to normal when time is up.",
    ],
  },
});
