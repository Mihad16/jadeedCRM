# Generated manually to safely synchronize Supplier fields with existing database schema

from decimal import Decimal
from django.db import migrations, models


SUPPLIER_FIELDS = (
    "city",
    "country",
    "credit_limit",
    "opening_balance",
    "postcode",
    "state",
    "supplier_type",
    "trn",
)


def add_missing_supplier_columns(apps, schema_editor):
    """
    Add Supplier columns only if they are not already present in the database table.
    This preserves all existing rows and relationships in databases where an earlier
    migration already created these columns while still creating them on fresh DBs.
    """
    Supplier = apps.get_model("api", "Supplier")
    table_name = Supplier._meta.db_table
    with schema_editor.connection.cursor() as cursor:
        existing_columns = {
            col.name
            for col in schema_editor.connection.introspection.get_table_description(cursor, table_name)
        }

    for field_name in SUPPLIER_FIELDS:
        field = Supplier._meta.get_field(field_name)
        if field.column not in existing_columns:
            # Ensure non-null CharField without model default can be added safely on non-empty tables
            added_temp_default = False
            if field_name == "city" and field.default is models.NOT_PROVIDED:
                field.default = ""
                added_temp_default = True
            try:
                schema_editor.add_field(Supplier, field)
            finally:
                if added_temp_default:
                    field.default = models.NOT_PROVIDED


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0016_manual_sales_invoice_entry"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name="supplier",
                    name="city",
                    field=models.CharField(
                        default="",
                        help_text="City or Area (e.g. Al Ain, Dhaid, Dubai)",
                        max_length=100,
                    ),
                    preserve_default=False,
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="country",
                    field=models.CharField(
                        blank=True,
                        default="United Arab Emirates",
                        help_text="Supplier Country",
                        max_length=100,
                    ),
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="credit_limit",
                    field=models.DecimalField(
                        decimal_places=2,
                        default=Decimal("0.00"),
                        help_text="Maximum allowed credit limit in AED",
                        max_digits=12,
                    ),
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="opening_balance",
                    field=models.DecimalField(
                        decimal_places=2,
                        default=Decimal("0.00"),
                        help_text="Opening payable balance in AED",
                        max_digits=12,
                    ),
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="postcode",
                    field=models.CharField(
                        blank=True,
                        default="",
                        help_text="Postal Code or P.O. Box",
                        max_length=50,
                    ),
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="state",
                    field=models.CharField(
                        blank=True,
                        default="",
                        help_text="Emirate or State (e.g. Dubai, Abu Dhabi, Sharjah)",
                        max_length=100,
                    ),
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="supplier_type",
                    field=models.CharField(
                        choices=[("CASH", "Cash Supplier"), ("CREDIT", "Credit Supplier")],
                        db_index=True,
                        default="CREDIT",
                        help_text="Cash Supplier (immediate settlement) or Credit Supplier (credit terms)",
                        max_length=20,
                    ),
                ),
                migrations.AddField(
                    model_name="supplier",
                    name="trn",
                    field=models.CharField(
                        blank=True,
                        default="",
                        help_text="Tax Registration Number (TRN) for UAE VAT",
                        max_length=50,
                    ),
                ),
            ],
            database_operations=[],
        ),
        migrations.RunPython(add_missing_supplier_columns, migrations.RunPython.noop),
    ]
