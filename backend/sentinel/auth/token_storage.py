"""Keep refresh tokens out of the database.

simplejwt's blacklist app records every issued refresh token in `OutstandingToken`, including
the full signed token text. Revocation only needs its `jti` and expiry, so the text is blanked
before every save: a database copy then holds no usable session (spec
demo-services-decoupling, customer data boundary). Expired rows are removed daily.
"""

from django.db.models.signals import pre_save
from django.dispatch import receiver
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken


@receiver(pre_save, sender=OutstandingToken, dispatch_uid="sentinel-blank-outstanding-token")
def blank_token_text(sender, instance, **kwargs):
    instance.token = ""


def purge_expired_tokens(now) -> int:
    """Delete expired outstanding tokens (and their blacklist rows, by cascade)."""

    deleted, _ = OutstandingToken.objects.filter(expires_at__lt=now).delete()
    return deleted
