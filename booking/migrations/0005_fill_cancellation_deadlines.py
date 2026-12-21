def fill_cancellation_deadlines(apps, schema_editor):
    Booking = apps.get_model("booking", "Booking")
    db_alias = schema_editor.connection.alias

    bookings = Booking.objects.using(db_alias).filter(
        cancel_until__isnull=True
    ).values_list("id", "flight__departure_time")

    for booking_id, departure_time in bookings.iterator():
        Booking.objects.using(db_alias).filter(
            id=booking_id
        ).update(cancel_until=departure_time)

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('booking', '0004_booking_cancel_until'),
    ]

    operations = [
        migrations.RunPython(
            fill_cancellation_deadlines,
            migrations.RunPython.noop
        ),
    ]
