
from django.core.management.base import BaseCommand
from phia.models import State, District, Block, GramPanchayat, Village

class Command(BaseCommand):
    help = 'Seed hierarchical location data'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting location data seeding...'))
        
        # Create states
        andhra_pradesh = State.objects.get_or_create(
            name='Andhra Pradesh',
            code='andhra_pradesh'
        )[0]
        
        telangana = State.objects.get_or_create(
            name='Telangana',
            code='telangana'
        )[0]
        
        # Create districts for Andhra Pradesh
        srikakulam = District.objects.get_or_create(
            name='Srikakulam',
            code='srikakulam',
            state=andhra_pradesh
        )[0]
        
        vizag = District.objects.get_or_create(
            name='Vizag',
            code='vizag',
            state=andhra_pradesh
        )[0]
        
        # Create districts for Telangana
        hyderabad = District.objects.get_or_create(
            name='Hyderabad',
            code='hyderabad',
            state=telangana
        )[0]
        
        khammam = District.objects.get_or_create(
            name='Khammam',
            code='khammam',
            state=telangana
        )[0]
        
        # Create blocks for Srikakulam
        narasanapeta = Block.objects.get_or_create(
            name='Narasanapeta',
            code='narasanapeta',
            district=srikakulam
        )[0]
        
        polaki = Block.objects.get_or_create(
            name='Polaki',
            code='polaki',
            district=srikakulam
        )[0]
        
        # Create blocks for Vizag
        bheemunipatnam = Block.objects.get_or_create(
            name='Bheemunipatnam',
            code='bheemunipatnam',
            district=vizag
        )[0]
        
        anakapalli = Block.objects.get_or_create(
            name='Anakapalli',
            code='anakapalli',
            district=vizag
        )[0]
        
        # Create blocks for Hyderabad
        nampally = Block.objects.get_or_create(
            name='Nampally',
            code='nampally',
            district=hyderabad
        )[0]
        
        ameerpet = Block.objects.get_or_create(
            name='Ameerpet',
            code='ameerpet',
            district=hyderabad
        )[0]
        
        # Create blocks for Khammam
        kothagudem = Block.objects.get_or_create(
            name='Kothagudem',
            code='kothagudem',
            district=khammam
        )[0]
        
        bhadrachalam = Block.objects.get_or_create(
            name='Bhadrachalam',
            code='bhadrachalam',
            district=khammam
        )[0]
        
        # Create gram panchayats for Narasanapeta
        narasanapeta_gp1 = GramPanchayat.objects.get_or_create(
            name='Narasanapeta GP 1',
            code='narasanapeta_gp1',
            block=narasanapeta
        )[0]
        
        narasanapeta_gp2 = GramPanchayat.objects.get_or_create(
            name='Narasanapeta GP 2',
            code='narasanapeta_gp2',
            block=narasanapeta
        )[0]
        
        # Create gram panchayats for Polaki
        polaki_gp1 = GramPanchayat.objects.get_or_create(
            name='Polaki GP 1',
            code='polaki_gp1',
            block=polaki
        )[0]
        
        polaki_gp2 = GramPanchayat.objects.get_or_create(
            name='Polaki GP 2',
            code='polaki_gp2',
            block=polaki
        )[0]
        
        # Create villages for Narasanapeta GP 1
        Village.objects.get_or_create(
            name='Narasanapeta Village 1',
            code='narasanapeta_village_1',
            gram_panchayat=narasanapeta_gp1
        )
        
        Village.objects.get_or_create(
            name='Narasanapeta Village 2',
            code='narasanapeta_village_2',
            gram_panchayat=narasanapeta_gp1
        )
        
        # Create villages for Narasanapeta GP 2
        Village.objects.get_or_create(
            name='Narasanapeta Village 3',
            code='narasanapeta_village_3',
            gram_panchayat=narasanapeta_gp2
        )
        
        Village.objects.get_or_create(
            name='Narasanapeta Village 4',
            code='narasanapeta_village_4',
            gram_panchayat=narasanapeta_gp2
        )
        
        # Continue creating similar data for other locations...
        # You can extend this script to create more locations as needed
        
        self.stdout.write(self.style.SUCCESS('Location data seeding completed!'))
        self.stdout.write(f'Created {State.objects.count()} states')
        self.stdout.write(f'Created {District.objects.count()} districts')
        self.stdout.write(f'Created {Block.objects.count()} blocks')
        self.stdout.write(f'Created {GramPanchayat.objects.count()} gram panchayats')
        self.stdout.write(f'Created {Village.objects.count()} villages')