"""
Every platform gets one adapter implementing this same interface, so the
workload runner and report generator never need to know which database
they're talking to. This is what makes the benchmark 'the same logical
queries, run the same way, everywhere' — the methodology requirement.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class LoadStats:
    node_count: int
    relationship_count: int
    wall_clock_seconds: float

    @property
    def nodes_per_second(self):
        return self.node_count / self.wall_clock_seconds if self.wall_clock_seconds else 0

    @property
    def relationships_per_second(self):
        return self.relationship_count / self.wall_clock_seconds if self.wall_clock_seconds else 0


@dataclass
class WorkloadResult:
    name: str
    latencies_ms: List[float] = field(default_factory=list)
    errors: int = 0


class GraphAdapter(ABC):
    """One adapter per platform. Every method should raise on failure rather
    than silently returning empty results — the harness treats exceptions as
    a failed iteration and counts it, per the 'record every caveat honestly'
    methodology rule."""

    name: str = "unnamed"

    @abstractmethod
    def connect(self):
        ...

    @abstractmethod
    def close(self):
        ...

    @abstractmethod
    def clear(self):
        """Wipe all data — called before a fresh load."""
        ...

    @abstractmethod
    def load_graph(self, nodes: List[Tuple[int, str]], edges: List[Tuple[int, int]], batch_size: int = 2000) -> LoadStats:
        """nodes: list of (id, country). edges: list of (src_id, dst_id)."""
        ...

    @abstractmethod
    def query_1hop(self, start_id: int) -> list:
        ...

    @abstractmethod
    def query_2hop(self, start_id: int) -> list:
        ...

    @abstractmethod
    def query_3hop(self, start_id: int) -> list:
        ...

    @abstractmethod
    def point_lookup(self, node_id: int) -> dict:
        ...

    @abstractmethod
    def filtered_lookup(self, country: str, limit: int = 100) -> list:
        """Requires an index/filter on the `country` property — state in the
        README whether each platform actually used an index for this."""
        ...

    @abstractmethod
    def aggregation(self) -> list:
        """Group-by count of users per country."""
        ...

    @abstractmethod
    def write_touch(self, node_id: int):
        """A small write used in the mixed read/write concurrency workload —
        increments a visit counter on one node."""
        ...

    @abstractmethod
    def footprint(self) -> dict:
        """Whatever the platform exposes about storage/memory use. Return
        {'available': False} if the platform doesn't expose this."""
        ...
