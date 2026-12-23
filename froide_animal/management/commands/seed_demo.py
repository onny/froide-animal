from django.conf import settings
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand
from django.utils import timezone

from django_amenities.models import Amenity
from froide.georegion.models import GeoRegion
from froide.publicbody.models import Category, Jurisdiction, PublicBody


SAMPLE_FARMS = [
    ("Hof Dicke", "Hofweg 1", "75365", "Calw", 8.7400, 48.7140, "farm", 900000001),
    ("Biohof Sonnenfeld", "Feldstraße 12", "75365", "Calw", 8.7600, 48.7200, "farmyard", 900000002),
    ("Milchhof Bergblick", "Talweg 5", "72250", "Freudenstadt", 8.4100, 48.4700, "cowshed", 900000003),
    ("Schweinestall Lindenhof", "Dorfstraße 8", "72070", "Tübingen", 9.0500, 48.5200, "sty", 900000004),
    ("Pferdehof Wiesengrund", "Am Anger 3", "70173", "Stuttgart", 9.1800, 48.7800, "stable", 900000005),
    ("Hof am Stadtrand", "Berliner Straße 1", "10115", "Berlin", 13.4050, 52.5200, "farm", 900000006),
    ("Elbhofladen", "Elbchaussee 1", "22765", "Hamburg", 9.9355, 53.5500, "farmyard", 900000007),
    ("Isarhof", "Isarstraße 1", "80331", "München", 11.5754, 48.1372, "farm", 900000008),
    ("Rheinhof", "Rheinuferstraße 1", "50667", "Köln", 6.9603, 50.9375, "cowshed", 900000009),
    ("Mainhof", "Mainufer 1", "60311", "Frankfurt am Main", 8.6821, 50.1109, "farm", 900000010),
    ("Leipzig Lindenhof", "Lindenstraße 1", "04109", "Leipzig", 12.3731, 51.3397, "barn", 900000011),
    ("Hannover Weidehof", "Weideweg 1", "30159", "Hannover", 9.7320, 52.3759, "stable", 900000012),
    ("Wartburghof", "Wartburgweg 1", "99817", "Eisenach", 10.3157, 50.9746, "farm", 900000013),
    ("Elbtalhof", "Elbtalstraße 1", "01067", "Dresden", 13.7373, 51.0504, "farmyard", 900000014),
    ("Frankenhof", "Frankenstraße 1", "90402", "Nürnberg", 11.0767, 49.4521, "farm", 900000015),
    ("Weserhof", "Weserstraße 1", "28195", "Bremen", 8.8017, 53.0793, "farm", 900000016),
    ("Ruhrhof", "Ruhrstraße 1", "44135", "Dortmund", 7.4653, 51.5136, "farm", 900000017),
]


class Command(BaseCommand):
    help = "Create demo animals, public body and region for Froide Animal"

    def handle(self, *args, **options):
        site, _ = Site.objects.get_or_create(
            id=settings.SITE_ID,
            defaults={"domain": settings.SITE_URL, "name": "Froide Animal"},
        )

        region = GeoRegion.objects.filter(slug="demo-calw").first()
        if region is None:
            polygon = Polygon(
                (
                    (8.4, 48.5),
                    (9.0, 48.5),
                    (9.0, 48.9),
                    (8.4, 48.9),
                    (8.4, 48.5),
                ),
                srid=4326,
            )
            region = GeoRegion.add_root(
                name="Demo-Region Calw",
                slug="demo-calw",
                kind="municipality",
                kind_detail="Stadt",
                level=1,
                geom=MultiPolygon(polygon, srid=4326),
                population=100000,
            )

        national = GeoRegion.objects.filter(slug="demo-deutschland").first()
        if national is None:
            polygon = Polygon(
                (
                    (5.5, 47.0),
                    (15.5, 47.0),
                    (15.5, 55.5),
                    (5.5, 55.5),
                    (5.5, 47.0),
                ),
                srid=4326,
            )
            national = GeoRegion.add_root(
                name="Demo-Region Deutschland",
                slug="demo-deutschland",
                kind="municipality",
                kind_detail="Staat",
                level=1,
                geom=MultiPolygon(polygon, srid=4326),
                population=84000000,
            )

        category = Category.objects.filter(slug="veterinarwesen").first()
        if category is None:
            category = Category.add_root(
                name="Veterinärwesen",
                slug="veterinarwesen",
                is_topic=True,
            )
        jurisdiction, _ = Jurisdiction.objects.get_or_create(
            slug="demo-kommunal",
            defaults={"name": "Kommunalverwaltung", "region": region},
        )

        publicbody, _ = PublicBody.objects.get_or_create(
            slug="veterinardienst-demo",
            defaults={
                "name": "Veterinärdienst Landratsamt Demo",
                "email": "veterinaeramt@example.org",
                "confirmed": True,
                "site": site,
                "jurisdiction": jurisdiction,
            },
        )
        publicbody.regions.add(region, national)
        publicbody.categories.add(category)

        for name, street, postcode, city, lng, lat, category_name, osm_id in SAMPLE_FARMS:
            Amenity.objects.update_or_create(
                osm_id=osm_id,
                defaults={
                    "name": name,
                    "geo": Point(lng, lat, srid=4326),
                    "topics": ["animal"],
                    "country": "DE",
                    "street": street,
                    "postcode": postcode,
                    "city": city,
                    "category": category_name,
                    "tags": {"name": name},
                    "last_update": timezone.now(),
                    "version": 1,
                },
            )

        self.stdout.write("Demo data created")
