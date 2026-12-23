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
        publicbody.regions.add(region)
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
