/** Static Ana sayfa copy; plain Turkish in Sentinel's voice, no question or slogan headings. */
export const HOME_INTRO = {
  say: "Ben Sentinel. Servislerinizin ritmini dakika dakika izler, normalden ayrılan anı yakalar ve size gösteririm.",
  note: "SentinelAI ölçümleri, olayları ve önerileri tek yerde toplar. Bir sorun olduğunda hangi servisin etkilendiğini, ne zaman başladığını ve neye bakmanız gerektiğini görürsünüz.",
};

export const HOME_FLOW = [
  { title: "Ölçümler toplanır", text: "Her servisin istekleri, hataları, yanıt süresi ve kaynak kullanımı her dakika kaydedilir." },
  { title: "Sentinel sapmayı bulur", text: "Her dakikayı servisin olağan davranışıyla karşılaştırırım. Farklı çıkan dakika turuncu görünür." },
  { title: "Sinyaller birleşir", text: "Aynı zamanda ve birbirine bağlı servislerde görülen sapmalar tek olayda toplanır." },
  { title: "İsterseniz öneri", text: "Olay sayfasından istediğinizde ne yapılabileceğini öneririm. Öneri tavsiyedir, kendiliğinden bir şey yapmaz." },
];

export const HOME_SCREENS = [
  { to: "/genel-durum", title: "Genel durum", shows: "Sistemin şu anki hali, son bir saatin ritmi ve servis kartları.", when: "Güne başlarken ve bir şeyler ters gidiyor gibi göründüğünde." },
  { to: "/servisler", title: "Servisler", shows: "Bir servisin yanıt süresi, hataları ve trafiği, normal aralığıyla birlikte.", when: "Belirli bir servisi yakından incelemek istediğinizde." },
  { to: "/olaylar", title: "Olaylar", shows: "Sentinel’in açtığı olaylar, bulgusu, kanıtlar ve öneri.", when: "Bir sapmanın nedenini anlamak ve olayı kapatmak için." },
  { to: "/deneyler", title: "Deneyler", shows: "Yerel serviste kontrollü arıza başlatma ve Sentinel’in tepkisi.", when: "Sentinel’in neyi ne kadar sürede yakaladığını denemek için." },
];

export const HOME_TERMS = [
  { term: "Sapma", text: "Bir dakikanın ölçümlerinin servisin olağan davranışından belirgin biçimde ayrılması." },
  { term: "Normal aralık", text: "Servisin yakın geçmişte çoğunlukla kaldığı değerler. Grafiklerde gölgeli alanla gösterilir." },
  { term: "p95", text: "İsteklerin yüzde 95’inin bu süreden hızlı tamamlandığı değer. En yavaş isteklerin nasıl olduğunu gösterir." },
  { term: "Olay", text: "Birbiriyle ilişkili sapmaların tek kayıtta toplanmış hali. Açık, İncelemede veya Çözüldü olabilir." },
  { term: "Öneri", text: "Sentinel’in olay özetinden hazırladığı inceleme adımları. Kesin değildir, doğrulamak size kalır." },
  { term: "Veri gelmiyor", text: "Servisten son dakikalarda ölçüm ulaşmadı. Bu, servisin sağlıklı olduğu anlamına gelmez." },
  { term: "Deney", text: "Yerel ortamda bilerek başlatılan, süresi dolunca kendiliğinden biten kontrollü arıza." },
];

export const HOME_NOTES = [
  "Öneriler yalnızca tavsiyedir. Sentinel kendi başına bir işlem yapmaz, olay da kapatmaz.",
  "Öneri için olayın yalnızca kısaltılmış ve maskelenmiş özeti gönderilir. Kişisel veri gönderilmez.",
  "Deneyler yalnızca yerel ortamda çalışır ve süresi dolunca servis eski haline döner.",
];
