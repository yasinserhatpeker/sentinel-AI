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
