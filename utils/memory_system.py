"""Memory categorization, prioritisation and pruning.

Implements the README's "Memory categorization and priority system" and
"Custom memory pruning rules" items, layered on top of the existing stores
(profiles, chat history, analytics) without replacing any of them.

A memory is a small, categorised fact about a subject (a user, the assistant,
or the world). Each memory is scored from its declared importance, recency,
access frequency and category weight, which yields a priority tier. A
configurable :class:`PrunePolicy` then keeps the store bounded by expiring,
decaying and capacity rules.

Everything here is dependency-free and persisted through
:mod:`utils.persistence`, so it is cheap to import and easy to unit test.
"""

from __future__ import annotations

import math
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

# ---------------------------------------------------------------------------
# Categories & priorities
# ---------------------------------------------------------------------------
CATEGORY_PROFILE = "profile"
CATEGORY_PREFERENCE = "preference"
CATEGORY_FACT = "fact"
CATEGORY_EVENT = "event"
CATEGORY_RELATIONSHIP = "relationship"
CATEGORY_LORE = "lore"
CATEGORY_EMOTION = "emotion"

CATEGORIES = [
    CATEGORY_PROFILE, CATEGORY_PREFERENCE, CATEGORY_FACT, CATEGORY_EVENT,
    CATEGORY_RELATIONSHIP, CATEGORY_LORE, CATEGORY_EMOTION,
]

#: How much each category contributes to a memory's base score.
CATEGORY_WEIGHTS: Dict[str, float] = {
    CATEGORY_PROFILE: 1.0,
    CATEGORY_PREFERENCE: 0.9,
    CATEGORY_RELATIONSHIP: 0.8,
    CATEGORY_FACT: 0.7,
    CATEGORY_LORE: 0.7,
    CATEGORY_EMOTION: 0.5,
    CATEGORY_EVENT: 0.4,
}

PRIORITY_CRITICAL = "critical"
PRIORITY_HIGH = "high"
PRIORITY_NORMAL = "normal"
PRIORITY_LOW = "low"

_DEFAULT_HALF_LIFE_DAYS = 14.0


def _priority_for(score: float, pinned: bool) -> str:
    if pinned or score >= 0.85:
        return PRIORITY_CRITICAL
    if score >= 0.65:
        return PRIORITY_HIGH
    if score >= 0.4:
        return PRIORITY_NORMAL
    return PRIORITY_LOW


@dataclass
class MemoryItem:
    id: str
    content: str
    category: str = CATEGORY_EVENT
    subject: str = ""
    importance: float = 0.5
    tags: List[str] = field(default_factory=list)
    source: str = ""
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 0
    pinned: bool = False
    expires_at: Optional[float] = None

    # -- scoring -----------------------------------------------------------
    def recency_score(self, now: Optional[float] = None, half_life_days: float = _DEFAULT_HALF_LIFE_DAYS) -> float:
        now = now if now is not None else time.time()
        age_days = max(0.0, (now - self.created_at) / 86400.0)
        if half_life_days <= 0:
            return 1.0
        return math.pow(0.5, age_days / half_life_days)

    def frequency_score(self, max_access: int = 10) -> float:
        if max_access <= 0:
            return 0.0
        return min(1.0, math.log(1 + max(0, self.access_count)) / math.log(1 + max_access))

    def score(self, now: Optional[float] = None, max_access: int = 10) -> float:
        category_weight = CATEGORY_WEIGHTS.get(self.category, 0.4)
        base = (
            0.50 * max(0.0, min(1.0, self.importance))
            + 0.25 * self.recency_score(now)
            + 0.15 * self.frequency_score(max_access)
            + 0.10 * category_weight
        )
        if self.pinned:
            base = min(1.0, base + 0.2)
        return round(base, 4)

    def priority(self, now: Optional[float] = None, max_access: int = 10) -> str:
        return _priority_for(self.score(now, max_access), self.pinned)

    def is_expired(self, now: Optional[float] = None) -> bool:
        if self.expires_at is None:
            return False
        return self.expires_at <= (now if now is not None else time.time())

    def touch(self) -> None:
        self.access_count += 1
        self.last_accessed = time.time()

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "content": self.content, "category": self.category,
            "subject": self.subject, "importance": self.importance, "tags": self.tags,
            "source": self.source, "created_at": self.created_at,
            "last_accessed": self.last_accessed, "access_count": self.access_count,
            "pinned": self.pinned, "expires_at": self.expires_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryItem":
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex),
            content=str(data.get("content", "")),
            category=str(data.get("category", CATEGORY_EVENT)),
            subject=str(data.get("subject", "")),
            importance=float(data.get("importance", 0.5)),
            tags=list(data.get("tags", [])),
            source=str(data.get("source", "")),
            created_at=float(data.get("created_at", time.time())),
            last_accessed=float(data.get("last_accessed", time.time())),
            access_count=int(data.get("access_count", 0)),
            pinned=bool(data.get("pinned", False)),
            expires_at=(float(data["expires_at"]) if data.get("expires_at") is not None else None),
        )


@dataclass
class PrunePolicy:
    """Rules that bound the memory store."""

    max_items_total: int = 5000
    max_items_per_subject: int = 400
    max_items_per_category: Dict[str, int] = field(default_factory=lambda: {
        CATEGORY_EVENT: 2000,
        CATEGORY_EMOTION: 800,
        CATEGORY_FACT: 1500,
    })
    #: Per-category maximum age in days (absent = never expires by age).
    max_age_days: Dict[str, float] = field(default_factory=lambda: {
        CATEGORY_EVENT: 45.0,
        CATEGORY_EMOTION: 90.0,
        CATEGORY_FACT: 365.0,
    })
    min_importance: float = 0.15
    keep_pinned: bool = True

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PrunePolicy":
        data = data or {}
        return cls(
            max_items_total=int(data.get("max_items_total", 5000)),
            max_items_per_subject=int(data.get("max_items_per_subject", 400)),
            max_items_per_category=dict(data.get("max_items_per_category", {})),
            max_age_days={k: float(v) for k, v in data.get("max_age_days", {}).items()},
            min_importance=float(data.get("min_importance", 0.15)),
            keep_pinned=bool(data.get("keep_pinned", True)),
        )


def _tokenize(text: str) -> set:
    return {tok.strip(".,!?;:\"'()[]{}").lower() for tok in (text or "").split() if len(tok) > 2}


class MemorySystem:
    def __init__(self, store: Optional[JsonStore] = None, policy: Optional[PrunePolicy] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("memories.json"))
        self._lock = threading.RLock()
        self.policy = policy or PrunePolicy()

    # -- internal helpers --------------------------------------------------
    def _items(self) -> Dict[str, MemoryItem]:
        data = self._store.data
        if not isinstance(data, dict):
            return {}
        return {key: MemoryItem.from_dict(value) for key, value in data.items()}

    def _persist(self, items: Dict[str, MemoryItem]) -> None:
        snapshot = {key: item.to_dict() for key, item in items.items()}
        self._store.mutate(lambda data: (data.clear(), data.update(snapshot)))

    # -- write -------------------------------------------------------------
    def add_memory(
        self,
        subject: str,
        content: str,
        category: str = CATEGORY_EVENT,
        importance: float = 0.5,
        tags: Optional[List[str]] = None,
        source: str = "",
        pinned: bool = False,
        ttl_days: Optional[float] = None,
    ) -> Optional[MemoryItem]:
        content = (content or "").strip()
        if not content:
            return None
        category = category if category in CATEGORIES else CATEGORY_EVENT
        item = MemoryItem(
            id=uuid.uuid4().hex,
            content=content,
            category=category,
            subject=subject or "world",
            importance=max(0.0, min(1.0, importance)),
            tags=list(tags or []),
            source=source,
            pinned=pinned,
            expires_at=(time.time() + ttl_days * 86400.0) if ttl_days else None,
        )
        with self._lock:
            items = self._items()
            items[item.id] = item
            self._persist(items)
            needs_prune = len(items) > self.policy.max_items_total
        if needs_prune:
            self.prune()
        return item

    def forget(self, memory_id: str) -> bool:
        with self._lock:
            items = self._items()
            if memory_id in items:
                del items[memory_id]
                self._persist(items)
                return True
            return False

    def pin(self, memory_id: str, pinned: bool = True) -> bool:
        with self._lock:
            items = self._items()
            item = items.get(memory_id)
            if item is None:
                return False
            item.pinned = pinned
            self._persist(items)
            return True

    # -- read --------------------------------------------------------------
    def get(self, memory_id: str) -> Optional[MemoryItem]:
        item = self._items().get(memory_id)
        return item

    def by_subject(self, subject: str, category: Optional[str] = None) -> List[MemoryItem]:
        items = [item for item in self._items().values() if item.subject == subject]
        if category:
            items = [item for item in items if item.category == category]
        return items

    def counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for item in self._items().values():
            counts[item.category] = counts.get(item.category, 0) + 1
        counts["_total"] = sum(counts.values())
        return counts

    def recall(self, query: str, subject: Optional[str] = None, category: Optional[str] = None, limit: int = 5) -> List[MemoryItem]:
        """Return the most relevant memories for ``query`` (best first)."""

        now = time.time()
        max_access = max([item.access_count for item in self._items().values()] + [1])
        query_tokens = _tokenize(query)

        scored: List[tuple] = []
        for item in self._items().values():
            if subject and item.subject != subject:
                continue
            if category and item.category != category:
                continue
            if item.is_expired(now):
                continue
            if query_tokens:
                item_tokens = _tokenize(item.content) | {t.lower() for t in item.tags}
                overlap = len(query_tokens & item_tokens) / max(1, len(query_tokens))
                if overlap == 0:
                    continue
                relevance = overlap * (0.5 + item.score(now, max_access))
            else:
                relevance = item.score(now, max_access)
            scored.append((relevance, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        top = [item for _relevance, item in scored[:limit]]
        # Mark recalled memories as accessed (improves future frequency scores).
        if top:
            with self._lock:
                items = self._items()
                for item in top:
                    stored = items.get(item.id)
                    if stored:
                        stored.touch()
                self._persist(items)
        return top

    # -- pruning -----------------------------------------------------------
    def prune(self, policy: Optional[PrunePolicy] = None, now: Optional[float] = None) -> Dict[str, int]:
        """Apply the prune policy and return counts of removed memories."""

        policy = policy or self.policy
        now = now if now is not None else time.time()
        removed = {"expired": 0, "aged": 0, "low_importance": 0, "over_capacity": 0}

        with self._lock:
            items = self._items()
            max_access = max([item.access_count for item in items.values()] + [1])

            def removable(item: MemoryItem) -> bool:
                return not (policy.keep_pinned and item.pinned)

            # 1) Expiry and age.
            for item in list(items.values()):
                if not removable(item):
                    continue
                if item.is_expired(now):
                    del items[item.id]
                    removed["expired"] += 1
                    continue
                max_age = policy.max_age_days.get(item.category)
                if max_age is not None and (now - item.created_at) > max_age * 86400.0:
                    del items[item.id]
                    removed["aged"] += 1

            # 2) Low importance.
            for item in list(items.values()):
                if not removable(item):
                    continue
                if item.importance < policy.min_importance:
                    del items[item.id]
                    removed["low_importance"] += 1

            # 3) Capacity limits (per category, per subject, then total) by
            #    dropping the lowest-scoring memories first.
            def enforce_group(get_key, limit):
                groups: Dict[Any, List[MemoryItem]] = {}
                for item in items.values():
                    key = get_key(item)
                    if key is None:
                        continue
                    groups.setdefault(key, []).append(item)
                for group in groups.values():
                    if len(group) <= limit:
                        continue
                    group.sort(key=lambda it: it.score(now, max_access))
                    for victim in group[: len(group) - limit]:
                        if removable(victim):
                            items.pop(victim.id, None)
                            removed["over_capacity"] += 1

            for category, cap in policy.max_items_per_category.items():
                enforce_group(lambda it, c=category: it.category if it.category == c else None, cap)
            enforce_group(lambda it: it.subject, policy.max_items_per_subject)

            if len(items) > policy.max_items_total:
                ordered = sorted(items.values(), key=lambda it: it.score(now, max_access))
                for victim in ordered[: len(items) - policy.max_items_total]:
                    if removable(victim):
                        items.pop(victim.id, None)
                        removed["over_capacity"] += 1

            self._persist(items)

        return removed

    # -- stats -------------------------------------------------------------
    def stats(self) -> Dict[str, Any]:
        items = self._items()
        now = time.time()
        max_access = max([item.access_count for item in items.values()] + [1])
        by_priority: Dict[str, int] = {}
        for item in items.values():
            tier = item.priority(now, max_access)
            by_priority[tier] = by_priority.get(tier, 0) + 1
        return {
            "total": len(items),
            "by_category": {c: sum(1 for i in items.values() if i.category == c) for c in CATEGORIES},
            "by_priority": by_priority,
            "pinned": sum(1 for i in items.values() if i.pinned),
        }


_singleton: Optional[MemorySystem] = None
_lock = threading.Lock()


def get_memory_system() -> MemorySystem:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = MemorySystem()
    return _singleton
