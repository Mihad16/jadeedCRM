# Generated manually for centralized Supplier & Customer management

from django.db import migrations


def sync_origin_suppliers_to_central(apps, schema_editor):
    OriginSupplier = apps.get_model("api", "OriginSupplier")
    Supplier = apps.get_model("api", "Supplier")

    for osup in OriginSupplier.objects.select_related("country").filter(linked_supplier__isnull=True):
        existing = Supplier.objects.filter(name__iexact=osup.name).first()
        if existing:
            osup.linked_supplier = existing
            osup.save(update_fields=["linked_supplier"])
        else:
            # Generate unique supplier_code
            code = osup.supplier_code or ""
            if code and Supplier.objects.filter(supplier_code__iexact=code).exists():
                code = ""
            if not code:
                prefix = "SUP-"
                existing_nums = []
                for c in Supplier.objects.filter(supplier_code__startswith=prefix).values_list(
                    "supplier_code", flat=True
                ):
                    tail = c[len(prefix):]
                    if tail.isdigit():
                        existing_nums.append(int(tail))
                next_num = (max(existing_nums) + 1) if existing_nums else 101
                code = f"{prefix}{next_num:04d}"

            central = Supplier.objects.create(
                supplier_code=code,
                name=osup.name,
                contact_person=osup.contact_person or "",
                phone=osup.phone or "N/A",
                email=osup.email or "",
                address=osup.address or "",
                city=osup.country.name if osup.country else "Dubai",
                country=osup.country.name if osup.country else "United Arab Emirates",
                notes=osup.notes or "",
                is_active=osup.is_active,
            )
            osup.linked_supplier = central
            osup.save(update_fields=["linked_supplier"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0023_customer_notes_customer_payment_terms_supplier_notes_and_more"),
    ]

    operations = [
        migrations.RunPython(sync_origin_suppliers_to_central, noop_reverse),
    ]
