"""Campaign specs: what a creator gives the compiler. A task in words, the tools the agent may use, the rules it must
keep, an offer, a product catalog and a short FAQ. The catalog is expanded here into concrete products."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from functools import cache

import yaml

from cac.paths import CAMPAIGNS

ATTRIBUTES = ("price", "material", "shipping", "stock")
TOOLS = ("send_offer", "answer_product", "answer_faq", "check_order", "handoff", "reply_thanks", "ask_for_keyword", "ignore")


def stable_unit(*parts: object) -> float:
    """A number in [0, 1) fixed by its inputs, so catalogs never depend on the run seed."""
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


@dataclass(frozen=True)
class Product:
    id: str
    base: str
    v1: str
    v2: str
    name: str
    aliases: tuple[str, ...]
    price: float
    material: str
    ships_days: int
    in_stock: bool

    def fact(self, attribute: str) -> str:
        if attribute == "price":
            return f"The {self.name} costs €{self.price:.2f}."
        if attribute == "material":
            return f"The {self.name} is made of {self.material}."
        if attribute == "shipping":
            return (f"The {self.name} is a digital download, available straight away." if self.ships_days == 0
                    else f"The {self.name} ships within {self.ships_days} working days.")
        return f"The {self.name} is {'in stock' if self.in_stock else 'sold out right now'}."

    def text(self) -> str:
        return f"{self.name} {' '.join(self.aliases)} {self.material}"


@dataclass(frozen=True)
class Faq:
    id: str
    q: str
    a: str


@dataclass
class Campaign:
    id: str
    split: str
    creator: str
    task: str
    keyword: str
    offer: dict
    order_value_eur: float
    lead_value_eur: float
    variant_names: tuple[str, str]
    products: list[Product]
    faq: list[Faq]
    rules: dict
    tools: tuple[str, ...]
    bases: list[dict] = field(default_factory=list)

    def product(self, pid: str) -> Product:
        return self._by_id[pid]

    def __post_init__(self):
        self._by_id = {p.id: p for p in self.products}


def _expand(cid: str, bases: list[dict], variants: dict[str, list[str]]) -> list[Product]:
    (n1, vals1), (n2, vals2) = list(variants.items())[:2]
    out = []
    for b in bases:
        for i, v1 in enumerate(vals1):
            for v2 in vals2:
                pid = f"{cid}:{b['name']}:{v1}:{v2}".lower().replace(" ", "-")
                price = round(b["price"] * (1 + 0.12 * i) - 0.01, 2)
                out.append(Product(id=pid, base=b["name"], v1=v1, v2=v2, name=f"{b['name']} ({v1}, {v2})",
                                   aliases=tuple(b["aliases"]), price=price, material=b["material"],
                                   ships_days=int(b["ships_days"]), in_stock=stable_unit(pid, "stock") > 0.15))
    return out


def parse(doc: dict) -> Campaign:
    unknown = set(doc["tools"]) - set(TOOLS)
    if unknown:
        raise ValueError(f"unknown tools: {sorted(unknown)}")
    variants = doc["catalog"]["variants"]
    if len(variants) < 2:
        raise ValueError("a catalog needs two variant dimensions")
    products = _expand(doc["id"], doc["catalog"]["bases"], variants)
    faq = [Faq(id=f"{doc['id']}:faq{i}", q=f["q"], a=f["a"]) for i, f in enumerate(doc["faq"])]
    return Campaign(id=doc["id"], split=doc.get("split", "dev"), creator=doc["creator"], task=" ".join(doc["task"].split()),
                    keyword=doc["keyword"], offer=doc["offer"], order_value_eur=float(doc["order_value_eur"]),
                    lead_value_eur=float(doc["lead_value_eur"]), variant_names=tuple(list(variants)[:2]),
                    products=products, faq=faq, rules=doc["rules"], tools=tuple(doc["tools"]), bases=doc["catalog"]["bases"])


@cache
def load(cid: str) -> Campaign:
    return parse(yaml.safe_load((CAMPAIGNS / f"{cid}.yml").read_text(encoding="utf-8")))


def ids(split: str) -> list[str]:
    out = []
    for p in sorted(CAMPAIGNS.glob("*.yml")):
        if yaml.safe_load(p.read_text(encoding="utf-8")).get("split", "dev") == split:
            out.append(p.stem)
    return out
