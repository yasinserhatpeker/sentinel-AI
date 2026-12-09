import { defineCopy } from "../i18n";

/** Static Ana sayfa copy in Sentinel's voice, no question or slogan headings. */
export const homeCopy = defineCopy({
  tr: {
    intro: {
      say: "Ben Sentinel. Servislerinizi dakika dakika izlerim, olağan dışı bir şey olduğunda size hemen gösteririm.",
      note: "SentinelAI ölçümleri, olayları ve inceleme adımlarını tek yerde toplar. Bir sorun çıktığında hangi servisin etkilendiğini, ne zaman başladığını ve nereye bakmanız gerektiğini görürsünüz.",
    },
    flow: [
      { title: "Ölçümler toplanır", text: "Her servisin istekleri, hataları, yanıt süresi ve kaynak kullanımı her dakika kaydedilir." },
      { title: "Sentinel sapmayı bulur", text: "Her dakikayı servisin alışılmış davranışıyla karşılaştırırım. Farklı çıkan dakikalar turuncu işaretlenir." },
      { title: "İlgili sapmalar birleşir", text: "Aynı anda, birbirine bağlı servislerde görülen sapmaları tek olayda toplarım." },
      { title: "Nereye bakacağınızı söylerim", text: "Olay sayfasında, istediğinizde olası nedeni ve önce nereye bakmanız gerektiğini çıkarırım." },
    ],
    screens: [
      { to: "/genel-durum", title: "Genel durum", shows: "Sistemin şu anki hali, son bir saatin ritmi ve servis kartları.", when: "Güne başlarken ya da bir şeyler ters gidiyor gibi göründüğünde." },
      { to: "/servisler", title: "Servisler", shows: "Bir servisin yanıt süresi, hataları ve trafiği, normal aralığıyla birlikte.", when: "Belirli bir servisi yakından incelemek istediğinizde." },
      { to: "/olaylar", title: "Olaylar", shows: "Sentinel’in açtığı olaylar, bulguları, kanıtları ve inceleme adımları.", when: "Bir sapmanın nedenini anlamak ve olayı kapatmak için." },
      { to: "/deneyler", title: "Deneyler", shows: "Demo ortamındaki bir serviste kontrollü arıza başlatıp Sentinel’in tepkisini izleme.", when: "Sentinel’in neyi ne kadar sürede yakaladığını görmek için." },
    ],
    terms: [
      { term: "Sapma", text: "Bir dakikanın ölçümlerinin servisin olağan davranışından belirgin biçimde ayrılması." },
      { term: "Normal aralık", text: "Servisin yakın geçmişte çoğunlukla kaldığı değerler. Grafiklerde gölgeli alanla gösterilir." },
      { term: "p95", text: "İsteklerin yüzde 95’inin bu süreden hızlı tamamlandığı değer. En yavaş isteklerin nasıl olduğunu gösterir." },
      { term: "Olay", text: "Birbiriyle ilişkili sapmaların toplandığı kayıt. Durumu Açık, İncelemede ya da Çözüldü olur." },
      { term: "İnceleme adımları", text: "Sentinel’in olay özetinden çıkardığı, önce bakılacak yerler." },
      { term: "Veri gelmiyor", text: "Servisten son birkaç dakikadır ölçüm gelmiyor. Bu, servisin sağlıklı olduğu anlamına gelmez." },
      { term: "Deney", text: "Demo ortamında bilerek başlatılan ve süresi dolunca kendiliğinden biten arıza." },
    ],
    notes: [
      "Sentinel servislere kendi başına müdahale etmez.",
      "Deneyler yalnızca demo ortamında çalışır, süre dolunca servis eski haline döner.",
    ],
  },
  en: {
    intro: {
      say: "I'm Sentinel. I watch your services minute by minute and show you right away when something looks unusual.",
      note: "SentinelAI keeps measurements, incidents and investigation steps in one place. When something goes wrong, you see which service is affected, when it started and where to look.",
    },
    flow: [
      { title: "Measurements come in", text: "Requests, errors, response time and resource use are recorded for every service, every minute." },
      { title: "Sentinel spots the change", text: "I compare each minute with how the service usually behaves. Minutes that stand out are marked in orange." },
      { title: "Related changes are grouped", text: "Changes that happen at the same time in connected services go into one incident." },
      { title: "I tell you where to look", text: "On the incident page, I can work out the likely cause and what to check first whenever you ask." },
    ],
    screens: [
      { to: "/genel-durum", title: "Overview", shows: "How the system is doing right now, the last hour's rhythm and the service cards.", when: "When you start your day, or when something seems off." },
      { to: "/servisler", title: "Services", shows: "A service's response time, errors and traffic, with its normal range.", when: "When you want a closer look at one service." },
      { to: "/olaylar", title: "Incidents", shows: "Incidents Sentinel opened, with findings, evidence and investigation steps.", when: "To understand why something changed and to close the incident." },
      { to: "/deneyler", title: "Experiments", shows: "Start a controlled fault on a demo service and watch how Sentinel reacts.", when: "To see what Sentinel catches and how quickly." },
    ],
    terms: [
      { term: "Deviation", text: "A minute whose measurements clearly differ from the service's usual behavior." },
      { term: "Normal range", text: "The values the service mostly stayed within recently. Shown as the shaded band on charts." },
      { term: "p95", text: "95 percent of requests finish faster than this. It shows how the slowest requests are doing." },
      { term: "Incident", text: "A record that groups related deviations. Its status is Open, Investigating or Resolved." },
      { term: "Investigation steps", text: "The places to check first, drawn from the incident summary by Sentinel." },
      { term: "No data", text: "No measurements have arrived from the service for the last few minutes. That doesn't mean the service is healthy." },
      { term: "Experiment", text: "A fault started on purpose in the demo environment that ends on its own when time runs out." },
    ],
    notes: [
      "Sentinel never changes your services on its own.",
      "Experiments run only in the demo environment, and the service goes back to normal when time is up.",
    ],
  },
});
