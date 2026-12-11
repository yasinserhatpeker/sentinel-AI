# Yerel operatör erişimi

SentinelAI arayüzündeki izleme ve olay inceleme ekranları için `sentinel-operator` Django grubunu kullanın. Süper kullanıcı geliştirici rolünü korur. Grup üyeliği kendiliğinden verilmez.

Model değerlendirmesi ve ayrıntılı telemetri kalitesi son kullanıcı arayüzünde gösterilmez. Geliştiriciler bu kontrolleri yetkili API ve yönetim komutlarıyla arka planda yürütür; operatör hesabı kalite ve model API'lerine erişemez.

## Operatör hesabı oluşturma

Geliştirme ortamında `docker compose exec api python manage.py shell` açın ve aşağıdaki kodu çalıştırın. Parola terminalde gizli olarak alınır; komut satırı geçmişine yazılmaz.

```python
from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password

username = input("Kullanıcı adı: ").strip()
email = input("E-posta: ").strip()
password = getpass("Parola: ")
validate_password(password)
user = get_user_model().objects.create_user(username=username, email=email, password=password)
group, _ = Group.objects.get_or_create(name="sentinel-operator")
user.groups.add(group)
```

Hesap yerel ortamdaki servis durumunu, ölçümleri ve olayları görebilir. Olayı incelemeye alma veya çözülmüş olarak işaretleme ve kanıta dayalı yapay zekâ analizi isteme yetkisi vardır. Model eğitimi, model etkinleştirme, fault deneyleri, demo trafik üretimi ve telemetri gönderimi için yetkisi yoktur.

Olaylar ekranındaki **Tüm servisler** seçimi, API'ye açıkça `service=*` gönderir. Bu kapsam yalnızca `environment=local` için geçerlidir; zaman aralığı en fazla 30 gündür. Servis seçildiğinde liste yalnızca o servisle ilişkili olaylara daralır. Bu rol tenant ayrımı sağlamaz; başka ortam veya çok kiracılı kullanım için ayrıca yetki tasarımı gerekir.

Erişimi kaldırmak için kullanıcıyı gruptan çıkarın veya hesabı pasifleştirin. API her istekte güncel üyeliği kontrol eder; mevcut access token da erişim sağlamaz. Refresh oturumu da reddedilir.

## Proje rolleri

Her proje üyeliğinin bir rolü vardır. Yetkileri sunucu tek bir tablodan uygular
(`sentinel/auth/permissions.py` → `ACTIONS`); panel yalnızca rolün yapamayacağı düğmeleri gizler.

| İşlem | Sahip | Yönetici | Operatör | İzleyici |
|---|:-:|:-:|:-:|:-:|
| Panelleri, olayları ve önerileri görme | ✓ | ✓ | ✓ | ✓ |
| Olayı üstlenme ve kapatma | ✓ | ✓ | ✓ | – |
| Anahtar oluşturma ve iptal etme | ✓ | ✓ | – | – |
| Ekibi yönetme (davet, rol, çıkarma) | ✓ | ✓¹ | – | – |
| Proje adını değiştirme | ✓ | ✓ | – | – |
| Projeyi sıfırlama | ✓ | – | – | – |
| Değişiklik geçmişini görme | ✓ | ✓ | – | – |
| Geçmişi dışa aktarma (Enterprise) | ✓ | – | – | – |
| Geçmişin saklanma süresini ayarlama | ✓ | – | – | – |

¹ Yönetici sahip rolünü veremez, bir sahibi değiştiremez ya da çıkaramaz ve kendi rolünü
değiştiremez. Her projede en az bir sahip kalır. Süper kullanıcı her işlemi yapabilir; arıza
denemeleri ve model işlemleri yalnızca ona açıktır. Yetkisiz istek `403 workspace_role_forbidden`
döner.

Grup operatörleri (`sentinel-operator`, üyeliği olmayan) demo projesinde operatör olarak kalır.

## Ekibe davet

**Ekip** sayfasında rol seçip **Davet bağlantısı oluştur**'a basın. Bağlantı bir kez gösterilir,
7 gün geçerlidir ve tek kişi kullanabilir. Veritabanında yalnızca özeti tutulur. Davet edilen
kişi bağlantıyı açar, giriş yapar ya da hesap açar ve projeye katılır. Anahtar bağlantının `#`
işaretinden sonraki kısmındadır; sunucuya ve adres geçmişine gitmez. Çıkarılan kişinin erişimi
bir sonraki isteğinde biter. E-posta ile davet, bildirimler maddesiyle gelecek.

## Değişiklik geçmişi

Projedeki her değişiklik (olay durumu, anahtar, ekip, proje adı ve sıfırlama, saklama süresi,
arıza denemesi, model eğitimi ve etkinleştirme) değişiklikle aynı işlemde kaydedilir: kim, ne,
hangi kayıt, ne zaman ve istek kimliği. Anahtar, parola ve telemetri değeri kayda girmez.
Giriş, çıkış ve başarısız giriş projeye bağlı değildir; yalnızca süper kullanıcı görür
(`GET /api/audit/v1/?scope=account`) ve başarısız girişte kullanıcı adı yalnızca anahtarlı özet
olarak tutulur.

Kayıtlar varsayılan olarak 365 gün saklanır; sahip 90 gün ile 7 yıl arasında değiştirebilir.
Daha eski kayıtları `purge_expired_audit_entries` görevi her gün siler. Dışa aktarma
`GET /api/audit/v1/export/?start&end&file_format=csv|jsonl` ile yapılır; en fazla 366 günlük
aralık. CSV'de formül gibi başlayan hücreler tırnakla korunur.

Her yanıt `X-Request-ID` başlığı taşır. Güvenli bir değerle gelen istek kimliği korunur, yoksa
yenisi üretilir; aynı kimlik `sentinel` log satırlarında `request_id=` olarak görünür.

## Geri alma

Yeni roller eklemelidir. Kodu bu sürümden öncesine döndürmeden önce `admin` ve `viewer`
üyelikleri `operator` yapılmalıdır, çünkü eski kod bu rolleri tanımaz:

```python
from sentinel.models import WorkspaceMembership
WorkspaceMembership.objects.filter(role__in=["admin", "viewer"]).update(role="operator")
```

Bu sürüm yeni tablolar (`AuditEntry`, `WorkspaceInvitation`) ve bir alan
(`Workspace.audit_retention_days`) ekler. Migration dosyaları depoya girmez; yerel Docker
ortamında `makemigrations sentinel` ve `migrate` ile üretilir.
