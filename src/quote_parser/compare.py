"""Match the same product across suppliers and rank the offers by landed cost."""

from __future__ import annotations

from dataclasses import dataclass, field

from quote_parser.landed import compute_landed, landed_per_carton
from quote_parser.models import Assumptions, Offer, ProductGroup, Quote
from quote_parser.normalize import match_key, normalize


@dataclass
class Match:
    key: str
    name: str
    name_ar: str
    category: str
    matched_by: str


def _catalog_keys(entry: dict) -> list[str]:
    values = [entry.get("id", ""), entry.get("name_en", ""), entry.get("name_ar", "")]
    values.extend(entry.get("aliases", []))
    keys = []
    for value in values:
        key = match_key(str(value))
        if key:
            keys.append(key)
    return keys


def _subset(left: str, right: str) -> bool:
    left_tokens, right_tokens = set(left.split()), set(right.split())
    if not left_tokens or not right_tokens:
        return False
    smaller, larger = (left_tokens, right_tokens) if len(left_tokens) <= len(right_tokens) else (right_tokens, left_tokens)
    return smaller <= larger


def match_catalog(item_name: str, catalog: list[dict]) -> Match | None:
    key = match_key(item_name)
    if not key:
        return None
    for entry in catalog:
        for alias_key in _catalog_keys(entry):
            if key == alias_key or _subset(key, alias_key):
                return Match(
                    key=str(entry.get("id") or alias_key),
                    name=str(entry.get("name_en") or item_name),
                    name_ar=str(entry.get("name_ar") or ""),
                    category=str(entry.get("category") or "default"),
                    matched_by="catalog",
                )
    return None


def _jaccard(left: str, right: str) -> float:
    a, b = set(left.split()), set(right.split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _fuzzy_match(item_name: str, groups: list[ProductGroup]) -> ProductGroup | None:
    key = match_key(item_name)
    best: ProductGroup | None = None
    best_score = 0.0
    for group in groups:
        score = _jaccard(key, match_key(group.name))
        if score > best_score:
            best, best_score = group, score
    return best if best_score >= 0.6 else None


def build_groups(quotes: list[Quote], assumptions: Assumptions, catalog: list[dict] | None = None) -> list[ProductGroup]:
    catalog = catalog or []
    groups: list[ProductGroup] = []
    for quote in quotes:
        for item in quote.items:
            match = match_catalog(item.name, catalog)
            if match is not None:
                group = next((existing for existing in groups if existing.key == match.key), None)
                if group is None:
                    group = ProductGroup(key=match.key, name=match.name, name_ar=match.name_ar, matched_by=match.matched_by)
                    groups.append(group)
                category = match.category
            else:
                group = _fuzzy_match(item.name, groups)
                if group is None:
                    group = ProductGroup(
                        key=match_key(item.name) or normalize(item.name),
                        name=item.name,
                        name_ar=item.name,
                        matched_by="fuzzy",
                    )
                    groups.append(group)
                category = "default"

            landed = compute_landed(item, quote, assumptions, category=category)
            item.category = category
            group.offers.append(
                Offer(quote=quote, item=item, landed=landed, landed_per_carton=landed_per_carton(item, landed))
            )

    for group in groups:
        group.offers.sort(key=lambda offer: offer.landed_per_kg)
        best = group.offers[0].landed_per_kg if group.offers else 0.0
        for rank, offer in enumerate(group.offers, start=1):
            offer.rank = rank
            offer.delta_pct = round((offer.landed_per_kg - best) / best * 100, 2) if best else 0.0
    groups.sort(key=lambda group: group.name.casefold())
    return groups


@dataclass
class Summary:
    groups: list[ProductGroup] = field(default_factory=list)

    @property
    def single_source(self) -> list[ProductGroup]:
        return [group for group in self.groups if len(group.offers) == 1]

    def savings_per_order(self, order_kg: float) -> float:
        return sum(group.savings_per_kg * order_kg for group in self.groups if len(group.offers) > 1)

    def best_total(self, order_kg: float) -> float:
        return sum((group.best.landed_per_kg if group.best else 0.0) * order_kg for group in self.groups)

    def worst_total(self, order_kg: float) -> float:
        return sum((group.worst.landed_per_kg if group.worst else 0.0) * order_kg for group in self.groups)
