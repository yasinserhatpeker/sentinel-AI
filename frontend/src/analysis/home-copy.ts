/** Static Ana sayfa copy; plain Turkish in Sentinel's voice, no question or slogan headings. */
export const HOME_INTRO = {
  say: "Ben Sentinel. Servislerinizi dakika dakika izlerim, olağan dışı bir şey olduğunda size hemen gösteririm.",
  note: "SentinelAI ölçümleri, olayları ve inceleme adımlarını tek yerde toplar. Bir sorun çıktığında hangi servisin etkilendiğini, ne zaman başladığını ve nereye bakmanız gerektiğini görürsünüz.",
};

export const HOME_FLOW = [
  { title: "Ölçümler toplanır", text: "Her servisin istekleri, hataları, yanıt süresi ve kaynak kullanımı her dakika kaydedilir." },
  { title: "Sentinel sapmayı bulur", text: "Her dakikayı servisin alışılmış davranışıyla karşılaştırırım. Farklı çıkan dakikalar turuncu işaretlenir." },
  { title: "İlgili sapmalar birleşir", text: "Aynı anda, birbirine bağlı servislerde görülen sapmaları tek olayda toplarım." },
  { title: "Nereye bakacağınızı söylerim", text: "Olay sayfasında, istediğinizde olası nedeni ve önce nereye bakmanız gerektiğini çıkarırım." },
];

export const HOME_SCREENS = [
  { to: "/genel-durum", title: "Genel durum", shows: "Sistemin şu anki hali, son bir saatin ritmi ve servis kartları.", when: "Güne başlarken ya da bir şeyler ters gidiyor gibi göründüğünde." },
  { to: "/servisler", title: "Servisler", shows: "Bir servisin yanıt süresi, hataları ve trafiği, normal aralığıyla birlikte.", when: "Belirli bir servisi yakından incelemek istediğinizde." },
  { to: "/olaylar", title: "Olaylar", shows: "Sentinel’in açtığı olaylar, bulguları, kanıtları ve inceleme adımları.", when: "Bir sapmanın nedenini anlamak ve olayı kapatmak için." },
  { to: "/deneyler", title: "Deneyler", shows: "Yerel bir serviste kontrollü arıza başlatıp Sentinel’in tepkisini izleme.", when: "Sentinel’in neyi ne kadar sürede yakaladığını görmek için." },
];

export const HOME_TERMS = [
  { term: "Sapma", text: "Bir dakikanın ölçümlerinin servisin olağan davranışından belirgin biçimde ayrılması." },
  { term: "Normal aralık", text: "Servisin yakın geçmişte çoğunlukla kaldığı değerler. Grafiklerde gölgeli alanla gösterilir." },
  { term: "p95", text: "İsteklerin yüzde 95’inin bu süreden hızlı tamamlandığı değer. En yavaş isteklerin nasıl olduğunu gösterir." },
  { term: "Olay", text: "Birbiriyle ilişkili sapmaların toplandığı kayıt. Durumu Açık, İncelemede ya da Çözüldü olur." },
  { term: "İnceleme adımları", text: "Sentinel’in olay özetinden çıkardığı, önce bakılacak yerler." },
  { term: "Veri gelmiyor", text: "Servisten son birkaç dakikadır ölçüm gelmiyor. Bu, servisin sağlıklı olduğu anlamına gelmez." },
  { term: "Deney", text: "Yerel ortamda bilerek başlatılan ve süresi dolunca kendiliğinden biten arıza." },
];

export const HOME_NOTES = [
  "Sentinel servislere kendi başına müdahale etmez.",
  "Deneyler yalnızca yerel ortamda çalışır, süre dolunca servis eski haline döner.",
];
