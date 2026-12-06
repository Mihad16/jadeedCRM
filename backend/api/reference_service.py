"""
Centralized, concurrency-safe Automatic Reference Number Generation service.

Uses UAE business timezone (Asia/Dubai) for YYYYMMDD date keys and a database-locked
ReferenceSequence counter so concurrent creations never collide and deleted/cancelled
numbers are never reused.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone

DUBAI_TZ = ZoneInfo("Asia/Dubai")


def get_uae_date_key(tx_date: date | datetime | None = None) -> str:
    """Returns YYYYMMDD in UAE business timezone (Asia/Dubai)."""
    if tx_date is None:
        dt = timezone.now().astimezone(DUBAI_TZ).date()
    elif isinstance(tx_date, datetime):
        if timezone.is_naive(tx_date):
            dt = tx_date.date()
        else:
            dt = tx_date.astimezone(DUBAI_TZ).date()
    else:
        dt = tx_date
    return dt.strftime("%Y%m%d")


def generate_reference_number(
    prefix: str,
    model_class,
    field_name: str,
    tx_date: date | datetime | None = None,
    width: int = 4,
) -> str:
    """
    Atomically generates a unique reference number formatted as:
      <PREFIX>-<YYYYMMDD>-<0001>
    using Asia/Dubai date and a row-locked ReferenceSequence counter.
    """
    from .models import ReferenceSequence

    clean_prefix = prefix.strip().upper()
    date_key = get_uae_date_key(tx_date)
    full_prefix = f"{clean_prefix}-{date_key}-"

    with transaction.atomic():
        try:
            with transaction.atomic():
                seq, _ = ReferenceSequence.objects.select_for_update().get_or_create(
                    prefix=clean_prefix,
                    date_key=date_key,
                    defaults={"last_number": 0},
                )
        except IntegrityError:
            seq = ReferenceSequence.objects.select_for_update().get(
                prefix=clean_prefix,
                date_key=date_key,
            )

        # Seed from existing records if sequence was newly initialized
        if seq.last_number == 0:
            max_existing = 0
            existing_codes = model_class.objects.filter(
                **{f"{field_name}__startswith": full_prefix}
            ).values_list(field_name, flat=True)
            for code in existing_codes:
                tail = (code or "")[len(full_prefix):]
                if tail.isdigit():
                    num = int(tail)
                    if num > max_existing:
                        max_existing = num
            seq.last_number = max_existing

        seq.last_number += 1
        candidate = f"{full_prefix}{seq.last_number:0{width}d}"
        while model_class.objects.filter(**{field_name: candidate}).exists():
            seq.last_number += 1
            candidate = f"{full_prefix}{seq.last_number:0{width}d}"

        seq.save(update_fields=["last_number", "updated_at"])
        return candidate
