import { defineCopy } from "../i18n";

/** Sign-in refusals and settings errors, in plain words. */
export const ssoMessages = defineCopy({
  tr: {
    sso_unavailable: "Bu proje için kurumsal giriş açık değil. Proje adını kontrol edin ya da proje sahibine sorun.",
    sso_state_invalid: "Giriş zaman aşımına uğradı ya da yarım kaldı. Lütfen yeniden deneyin.",
    sso_token_invalid: "Kurumsal hesabınız doğrulanamadı. Lütfen yeniden deneyin.",
    sso_email_missing: "Kurumsal hesabınız doğrulanmış bir e-posta adresi göndermedi. Şirketinizin BT ekibine danışın.",
    sso_link_required: "Bu e-posta adresiyle zaten bir hesabınız var. Parolanızla giriş yapıp Ayarlar'dan kurumsal hesabınızı bağlayın.",
    sso_group_not_allowed: "Kurumsal hesabınız bu projeye erişim verilen bir grupta değil. Proje sahibine sorun.",
    sso_already_linked: "Bu kurumsal hesap başka bir kullanıcıya bağlı.",
    sso_account_disabled: "Bu hesap kapatılmış.",
    sso_provider_error: "Kimlik sağlayıcıya ulaşılamadı ya da giriş iptal edildi. Lütfen yeniden deneyin.",
    sso_rate_limited: "Çok fazla deneme yapıldı. Bir dakika sonra yeniden deneyin.",
    sso_issuer_invalid: "Sağlayıcı adresi doğrulanamadı. HTTPS ile başlayan ve herkese açık bir adres olmalı.",
    sso_client_invalid: "İstemci kimliğini ve gizli anahtarı kontrol edin.",
    sso_role_invalid: "Geçerli bir rol seçin.",
    sso_group_claim_invalid: "Grup alanı adı yalnızca harf, rakam ve _ : . / - içerebilir.",
    sso_group_roles_invalid: "Grup eşlemelerini kontrol edin. \"Yalnızca eşlenen gruplar\" için en az bir eşleme gerekir.",
    sso_plan_required: "Kurumsal giriş Enterprise planında kullanılabilir.",
    session_expired: "Oturumunuzun süresi doldu. Lütfen yeniden giriş yapın.",
    other: "Kurumsal giriş tamamlanamadı. Lütfen yeniden deneyin.",
  },
  en: {
    sso_unavailable: "Company sign-in isn't on for this project. Check the project name or ask the project owner.",
    sso_state_invalid: "The sign-in timed out or didn't finish. Please try again.",
    sso_token_invalid: "Your company account couldn't be verified. Please try again.",
    sso_email_missing: "Your company account didn't send a verified email address. Ask your IT team.",
    sso_link_required: "You already have an account with this email. Sign in with your password and link your company account in Settings.",
    sso_group_not_allowed: "Your company account isn't in a group that has access to this project. Ask the project owner.",
    sso_already_linked: "This company account is linked to another user.",
    sso_account_disabled: "This account is closed.",
    sso_provider_error: "The identity provider couldn't be reached, or the sign-in was cancelled. Please try again.",
    sso_rate_limited: "Too many attempts. Try again in a minute.",
    sso_issuer_invalid: "The provider address couldn't be verified. It must start with HTTPS and be publicly reachable.",
    sso_client_invalid: "Check the client ID and secret.",
    sso_role_invalid: "Choose a valid role.",
    sso_group_claim_invalid: "The group field name may hold only letters, digits and _ : . / -.",
    sso_group_roles_invalid: "Check the group mappings. \"Only mapped groups\" needs at least one mapping.",
    sso_plan_required: "Company sign-in is available on the Enterprise plan.",
    session_expired: "Your session has expired. Please sign in again.",
    other: "Company sign-in couldn't be completed. Please try again.",
  },
});

export function ssoMessage(code: string | null | undefined): string {
  const copy = ssoMessages() as Record<string, string>;
  return (code && copy[code]) || copy.other!;
}
