from django.db import migrations

NAME_MAX_LENGTH = 120


def dedupe_property_names(apps, schema_editor):
    """Make (owner, name) unique BEFORE the unique constraint is added in 0003.

    If a landlord already has two properties with the exact same name, the later ones are
    renamed "Name (2)", "Name (3)" ... so the constraint can be created without losing data.
    On a database with no duplicates this changes nothing.
    """
    Property = apps.get_model("rentals", "Property")
    properties = list(Property.objects.order_by("id"))
    used = {(p.owner_id, p.name) for p in properties}
    seen = set()
    for prop in properties:
        key = (prop.owner_id, prop.name)
        if key not in seen:
            seen.add(key)
            continue
        number = 2
        while True:
            suffix = f" ({number})"
            candidate = prop.name[: NAME_MAX_LENGTH - len(suffix)] + suffix
            if (prop.owner_id, candidate) not in used:
                break
            number += 1
        used.add((prop.owner_id, candidate))
        seen.add((prop.owner_id, candidate))
        prop.name = candidate
        prop.save(update_fields=["name"])


class Migration(migrations.Migration):

    dependencies = [
        ("rentals", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(dedupe_property_names, migrations.RunPython.noop),
    ]
