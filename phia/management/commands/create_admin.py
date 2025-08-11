from django.core.management.base import BaseCommand
from django.contrib.auth.models import User

class Command(BaseCommand):
    help = 'Create a superuser for PHIA admin'

    def handle(self, *args, **options):
        if not User.objects.filter(username='djangoadmin').exists():
            User.objects.create_superuser(
                username='djangoadmin',
                email='admin@phia.com',
                password='admin123',
                first_name='Django',
                last_name='Admin'
            )
            self.stdout.write(
                self.style.SUCCESS('Successfully created djangoadmin user')
            )
        else:
            self.stdout.write(
                self.style.WARNING('djangoadmin user already exists')
            )