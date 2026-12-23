import logging
from difflib import SequenceMatcher

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django_amenities.models import Amenity

from ..geocode import geocode, reverse_geocode
from ..utils import is_address_bad, normalize_name
from .base import BaseVenueProvider

logger = logging.getLogger("froide")


FILTERS = [
    {
        "name": "Bauernhof",
        "icon": "fa-tractor",
        "active": False,
        "categories": ["farm", "farmyard", "farmland"],
    },
    {
        "name": "Tierhaltung",
        "icon": "fa-paw",
        "active": False,
        "categories": ["cowshed", "stable", "sty", "livestock", "barn"],
    },
    {
        "name": "Tierheim/Tierpension",
        "icon": "fa-home",
        "active": False,
        "categories": ["animal_shelter", "animal_boarding"],
    },
]


def get_filter_mapping():
    for fil in FILTERS:
        for cat in fil["categories"]:
            yield cat, cat


class AmenityVenueProvider(BaseVenueProvider):
    name = "amenity"
    FILTERS = FILTERS
    ORDER_ZOOM_LEVEL = 15

    def get_queryset(self):
        return Amenity.objects.filter(topics__contains=["animal"])

    def get_places(
        self,
        location=None,
        coordinates=None,
        q=None,
        categories=None,
        radius=None,
        zoom=None,
    ):
        location_search = False
        if location is not None:
            location_search = True
            point, formatted_address = geocode(location)
        elif coordinates is not None:
            point = Point(coordinates[1], coordinates[0])

        if point is None:
            return []

        if radius is None:
            radius = 1000
        radius = max(min(10000, radius), 100)

        results = (
            self.get_queryset()
            .filter(geo__dwithin=(point, radius))
            .filter(geo__distance_lte=(point, D(m=radius)))
        )
        order_distance = zoom is None or zoom >= self.ORDER_ZOOM_LEVEL
        if not location_search and order_distance:
            results = results.annotate(distance=Distance("geo", point)).order_by(
                "distance"
            )
        else:
            results = results.order_by("?")

        if q is not None:
            results = results.filter(name__icontains=q.lower())

        results = results[:100]

        return [self.extract_result(r) for r in results]

    def extract_result(self, r):
        name = r.name
        if not name:
            address = r.address
            if address:
                name = address.replace("\n", ", ")
            elif r.geo:
                lng, lat = r.geo.coords
                name = f"{lat:.5f}, {lng:.5f}"
            else:
                name = "Tierhaltungsbetrieb"
        return {
            "ident": "%s:%s" % (self.name, r.ident),
            "lat": r.geo.coords[1],
            "lng": r.geo.coords[0],
            "name": name,
            "address": r.address,
            "city": r.city,
            "category": r.category,
        }

    def get_object(self, ident):
        if ident.startswith("amenity:"):
            ident = ident.replace("amenity:", "")
        pk = ident.split("_")[0]
        try:
            return Amenity.objects.get(pk=pk)
        except Amenity.DoesNotExist:
            return None

    def get_place(self, ident):
        amenity = self.get_object(ident)
        if amenity is None:
            return None
        self.fix_address(amenity)
        return self.extract_result(amenity)

    def fix_address(self, amenity):
        address = amenity.address
        if not is_address_bad(address):
            return
        loc = amenity.geo.coords
        result = reverse_geocode([loc[1], loc[0]])
        if result is None:
            return
        fixed = False
        fix_list = (
            ("street", "text"),
            ("postcode", "postcode"),
            ("housenumber", "address"),
            ("city", "place"),
        )
        for k, v in fix_list:
            try:
                if not getattr(amenity, k) and result.get(v):
                    fixed = True
                    setattr(amenity, k, result[v])
            except KeyError:
                pass
        if fixed:
            amenity.save()

    def match_place(self, latlng, name):
        radius_thresholds = ((30, 0.8), (20, 0.7), (10, 0.6))

        point = Point(latlng[1], latlng[0])
        for radius, threshold in radius_thresholds:
            print("Trying with", radius, threshold)
            results = (
                Amenity.objects.filter(geo__dwithin=(point, radius))
                .filter(geo__distance_lte=(point, D(m=radius)))
                .annotate(distance=Distance("geo", point))
                .order_by("distance")
            )[:5]
            name = normalize_name(name)
            matches = list(rank_match_results(results, name, radius, threshold))
            if matches:
                # Sort by ratio, highest first
                matches.sort(key=lambda x: x[0], reverse=True)
                return self.extract_result(matches[0][1])
        return None


def rank_match_results(results, name, radius, threshold):
    for r in results:
        if r.distance.m > radius:
            continue
        r_name = normalize_name(r.name)
        ratio = SequenceMatcher(None, name, r_name).ratio()
        print("Checking: ", r.name, " | ", name, ratio)
        if ratio >= threshold:
            yield ratio, r
