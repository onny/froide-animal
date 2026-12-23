import gzip
import json
import sys

from django.conf import settings
from django.contrib.gis.geos import GEOSGeometry, MultiPolygon
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand, CommandError
from django.utils.dateparse import parse_datetime

from froide.georegion.models import GeoRegion
from froide.publicbody.models import (
    Category,
    Jurisdiction,
    PublicBody,
)


class Command(BaseCommand):
    help = "Import public bodies, regions and categories exported from FragDenStaat"

    def add_arguments(self, parser):
        parser.add_argument(
            "filename",
            nargs="?",
            default="-",
            help="JSON lines file, or - for stdin",
        )

    def handle(self, *args, **options):
        filename = options["filename"]
        if filename == "-":
            stream = sys.stdin
        elif filename.endswith(".gz"):
            stream = gzip.open(filename, "rt", encoding="utf-8")
        else:
            stream = open(filename, encoding="utf-8")

        site, _ = Site.objects.get_or_create(
            id=settings.SITE_ID,
            defaults={"domain": settings.SITE_URL, "name": settings.SITE_NAME},
        )
        # Prefer the canonical host name without URL scheme in Site.domain.
        if "://" in site.domain:
            site.domain = site.domain.split("://", 1)[1].rstrip("/")
        site.name = settings.SITE_NAME
        site.save()

        categories = {}
        jurisdictions = {}
        regions = {}
        count = 0

        try:
            for line in stream:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise CommandError(f"Invalid JSON line: {exc}") from exc

                pb_data = record["publicbody"]

                pb_categories = []
                for cat in record.get("categories") or []:
                    slug = (cat.get("slug") or "")[:255]
                    name = (cat.get("name") or "")[:255]
                    if not slug or not name:
                        continue
                    cache_key = (slug, name)
                    category = categories.get(cache_key)
                    if category is None:
                        category = Category.objects.filter(
                            slug=slug
                        ).first() or Category.objects.filter(name=name).first()
                        if category is None:
                            category = Category.add_root(
                                name=name,
                                slug=slug,
                                is_topic=bool(cat.get("is_topic")),
                            )
                        categories[cache_key] = category
                    pb_categories.append(category)

                jurisdiction = None
                jdata = record.get("jurisdiction")
                if jdata:
                    jslug = (jdata.get("slug") or "")[:255]
                    jname = (jdata.get("name") or "")[:255]
                    if jslug and jname:
                        jurisdiction = jurisdictions.get(jslug)
                        if jurisdiction is None:
                            jurisdiction, _ = Jurisdiction.objects.get_or_create(
                                slug=jslug,
                                defaults={
                                    "name": jname,
                                    "rank": jdata.get("rank") or 1,
                                    "description": jdata.get("description") or "",
                                },
                            )
                            jurisdictions[jslug] = jurisdiction

                pb_regions = []
                for rdata in record.get("regions") or []:
                    rslug = (rdata.get("slug") or "")[:255]
                    if not rslug:
                        continue
                    region = regions.get(rslug)
                    if region is None:
                        region = GeoRegion.objects.filter(slug=rslug).first()
                        if region is None:
                            geom_json = rdata.get("geom")
                            if not geom_json:
                                continue
                            geom = GEOSGeometry(json.dumps(geom_json), srid=4326)
                            if geom.geom_type == "Polygon":
                                geom = MultiPolygon(geom, srid=4326)
                            if geom.geom_type != "MultiPolygon":
                                continue
                            valid_on = rdata.get("valid_on")
                            if valid_on:
                                valid_on = parse_datetime(valid_on)
                            region = GeoRegion.add_root(
                                name=(rdata.get("name") or rslug)[:255],
                                slug=rslug,
                                kind=(rdata.get("kind") or "municipality")[:255],
                                kind_detail=(rdata.get("kind_detail") or "")[:255],
                                level=rdata.get("level") or 0,
                                region_identifier=(
                                    rdata.get("region_identifier") or ""
                                )[:255],
                                global_identifier=(
                                    rdata.get("global_identifier") or ""
                                )[:255],
                                area=float(rdata.get("area") or 0.0),
                                population=rdata.get("population"),
                                valid_on=valid_on,
                                geom=geom,
                                data={"fragdenstaat_id": rdata.get("id")},
                            )
                        regions[rslug] = region
                    pb_regions.append(region)

                slug = (pb_data.get("slug") or "")[:255]
                if not slug:
                    continue

                defaults = {
                    "name": (pb_data.get("name") or slug)[:255],
                    "other_names": pb_data.get("other_names") or "",
                    "description": pb_data.get("description") or "",
                    "url": (pb_data.get("url") or "")[:500] or None,
                    "email": (pb_data.get("email") or "")[:255],
                    "fax": (pb_data.get("fax") or "")[:50],
                    "contact": pb_data.get("contact") or "",
                    "address": pb_data.get("address") or "",
                    "request_note": pb_data.get("request_note") or "",
                    "source_reference": (
                        pb_data.get("resource_uri")
                        or f"https://fragdenstaat.de/api/v1/publicbody/{pb_data.get('id')}/"
                    )[:255],
                    "extra_data": {
                        "fragdenstaat_id": pb_data.get("id"),
                        "fragdenstaat_url": pb_data.get("site_url"),
                    },
                    "site": site,
                    "jurisdiction": jurisdiction,
                    "confirmed": True,
                }
                publicbody = PublicBody.non_filtered_objects.filter(slug=slug).first()
                if publicbody is None:
                    publicbody = PublicBody(slug=slug, **defaults)
                else:
                    for key, value in defaults.items():
                        setattr(publicbody, key, value)
                publicbody.save()

                if pb_categories:
                    publicbody.categories.set(pb_categories)
                if pb_regions:
                    publicbody.regions.add(*pb_regions)

                count += 1
                if count % 100 == 0:
                    self.stdout.write(f"Imported {count} public bodies")
        finally:
            if stream is not sys.stdin:
                stream.close()

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {count} public bodies, {len(regions)} regions, "
                f"{len(categories)} categories"
            )
        )
