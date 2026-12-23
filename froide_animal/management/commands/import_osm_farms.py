import gzip
import json
import sys

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from django_amenities.models import Amenity


class Command(BaseCommand):
    help = "Import normalized OSM farm records (JSON lines) into django-amenities"

    def add_arguments(self, parser):
        parser.add_argument(
            "filename",
            nargs="?",
            default="-",
            help="JSON lines file, or - for stdin",
        )
        parser.add_argument("--batch-size", type=int, default=1000)
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Delete existing Amenity records before importing",
        )

    def handle(self, *args, **options):
        filename = options["filename"]
        batch_size = options["batch_size"]

        if options["replace"]:
            deleted, _ = Amenity.objects.all().delete()
            self.stdout.write(f"Deleted {deleted} existing amenity records")

        if filename == "-":
            stream = sys.stdin
        elif filename.endswith(".gz"):
            stream = gzip.open(filename, "rt", encoding="utf-8")
        else:
            stream = open(filename, encoding="utf-8")

        batch = []
        total = 0

        def flush():
            nonlocal batch, total
            if not batch:
                return
            Amenity.objects.bulk_create(batch, batch_size=batch_size)
            total += len(batch)
            if total % (batch_size * 10) == 0:
                self.stdout.write(f"Imported {total} records")
            batch = []

        try:
            for line in stream:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise CommandError(f"Invalid JSON line: {exc}") from exc

                lat = data.get("lat")
                lng = data.get("lng")
                if lat is None or lng is None:
                    continue

                last_update = data.get("last_update")
                if last_update:
                    last_update = parse_datetime(last_update)
                if last_update is None:
                    last_update = timezone.now()
                elif timezone.is_naive(last_update):
                    last_update = timezone.make_aware(last_update, timezone.utc)

                batch.append(
                    Amenity(
                        osm_id=int(data["osm_id"]),
                        name=(data.get("name") or "")[:1000],
                        last_update=last_update,
                        geo=Point(float(lng), float(lat), srid=4326),
                        topics=data.get("topics") or ["animal"],
                        country=(data.get("country") or "DE")[:2],
                        street=(data.get("street") or "")[:255],
                        housenumber=(data.get("housenumber") or "")[:10],
                        postcode=(data.get("postcode") or "")[:20],
                        city=(data.get("city") or "")[:255],
                        category=(data.get("category") or "")[:255],
                        version=int(data.get("version") or 0),
                        tags=data.get("tags") or {},
                    )
                )
                if len(batch) >= batch_size:
                    flush()
            flush()
        finally:
            if stream is not sys.stdin:
                stream.close()

        self.stdout.write(self.style.SUCCESS(f"Imported {total} amenities"))
