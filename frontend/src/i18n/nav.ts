import { defineCopy } from "./index";

/** Dashboard section names, shared by the side menu, the page title and the tour. */
export const navLabels = defineCopy({
  tr: { home: "Başlarken", overview: "Genel durum", service: "Servisler", incidents: "Olaylar", experiments: "Deneyler", setup: "Kurulum", team: "Ekip", history: "Değişiklik geçmişi", notifications: "Bildirimler", settings: "Ayarlar", profile: "Profil" },
  en: { home: "Get started", overview: "Overview", service: "Services", incidents: "Incidents", experiments: "Experiments", setup: "Setup", team: "Team", history: "Change history", notifications: "Notifications", settings: "Settings", profile: "Profile" },
});

export type NavKey = keyof ReturnType<typeof navLabels>;

/** One plain line under each page title (spec dashboard-ui-refresh → Page header). */
export const navLines = defineCopy({
  tr: {
    home: "SentinelAI'yi kullanmaya başlamak için kısa bir yol ve terimler.",
    overview: "Seçilen aralıkta servislerinizin durumu.",
    service: "Bir servisin ölçümleri, bağlantıları ve son olayları.",
    incidents: "Açık ve çözülen olaylar, en yenisi üstte.",
    experiments: "Demo ortamında bir servise kontrollü arıza verin ve sonucunu izleyin.",
    setup: "Servislerinizi bağlayın ve anahtarları yönetin.",
    team: "Projedeki kişiler ve rolleri.",
    history: "Bu projede kimin neyi ne zaman değiştirdiği. Kayıtlar değiştirilemez.",
    notifications: "Bu projedeki olaylarla ilgili size gelen bildirimler.",
    settings: "Bildirim kanalları, kurumsal giriş ve görünüm.",
    profile: "Adınız, diliniz ve temanız. Her projede aynıdır.",
  },
  en: {
    home: "A short path to start using SentinelAI, and the terms it uses.",
    overview: "How your services are doing in the chosen range.",
    service: "One service's measurements, connections and recent incidents.",
    incidents: "Open and resolved incidents, newest first.",
    experiments: "Inject a controlled fault into a demo service and watch what happens.",
    setup: "Connect your services and manage keys.",
    team: "People in this project and their roles.",
    history: "Who changed what in this project, and when. Entries cannot be edited.",
    notifications: "Notifications you receive about incidents in this project.",
    settings: "Notification channels, single sign-on and appearance.",
    profile: "Your name, language and theme. The same in every project.",
  },
});
