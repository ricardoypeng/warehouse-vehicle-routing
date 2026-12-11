"""Junction exit reservation features owned by the passage-time planners."""

from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import islice

from framework.backend.domain import Cell, CellKind


@dataclass(frozen=True)
class JunctionReservationProfile:
    """Decay exponent and maximum plan steps used to tally junction reservations."""

    alpha: float = 1.0
    horizon: int = 0


DEFAULT_JUNCTION_PROFILE = JunctionReservationProfile()


def junction_events(
    current: Cell, route: Iterable[Cell], profile: JunctionReservationProfile,
) -> Iterator[tuple[Cell, Cell, float, float]]:
    """Yield directed steps with independent ranked entrance and exit weights."""
    inbound = 0
    outbound = 0
    steps = islice(route, profile.horizon) if profile.horizon else route
    for step in steps:
        if step is current:
            continue
        entrance_weight = 0.0
        exit_weight = 0.0
        if current.kind is CellKind.JUNCTION:
            outbound += 1
            exit_weight = 1.0 / (outbound ** profile.alpha)
        if step.kind is CellKind.JUNCTION:
            inbound += 1
            entrance_weight = 1.0 / (inbound ** profile.alpha)
        if entrance_weight or exit_weight:
            yield current, step, entrance_weight, exit_weight
        current = step


class JunctionExitReservations:
    """One movement snapshot of outgoing reservation load by junction cell.

    The class only computes the passage-time feature: ranked exit demand per
    directed junction edge plus each claimant's planned departure direction. It
    does not compare vehicles or apply arbitration weights; the planning plugin
    folds the feature into a complete claim score and the kernel compares the
    submitted scores.
    """

    def __init__(
        self,
        requests: Mapping[int, Cell] | None,
        routes: Iterable[tuple[int, Cell, Sequence[Cell]]],
        *,
        profile: JunctionReservationProfile = DEFAULT_JUNCTION_PROFILE,
        cached_exits: Mapping[int, Mapping[tuple[int, int], float]] | None = None,
        recompute_ids: Collection[int] = (),
    ) -> None:
        """
        Sum ranked plan weights by directed exit before arbitration.

        Args:
            requests (Mapping[int, Cell] | None): Non-wait requests used to select
                contested junctions. None tallies all junction exits for reporting.
            routes (Iterable): Active vehicle IDs, current cells and installed or
                proposed routes.
            profile (JunctionReservationProfile): Plan horizon and decay used to
                compute the exit load.
            cached_exits (Mapping[int, Mapping[tuple[int, int], float]] | None):
                Optional per-vehicle precomputed exit weights for unchanged plans
                from the same tick and profile.
            recompute_ids (Collection[int]): Vehicle IDs whose routes changed
                after ``cached_exits`` was built and must be re-tallied.
        """
        self._loads: dict[tuple[int, int], float] = {}
        self._exits: dict[int, int] = {}
        contested = None
        if requests is not None:
            targets = Counter(cell.id for cell in requests.values() if cell.kind is CellKind.JUNCTION)
            contested = {identity for identity, count in targets.items() if count > 1}
            if not contested:
                return
        for identity, current, route in routes:
            if requests is not None and contested is not None:
                target = requests.get(identity)
                if target is not None and target.id in contested and route and route[0] is target:
                    departure = next((step for step in islice(route, 1, None) if step is not target), None)
                    if departure is not None and departure in target.neighbors:
                        self._exits[identity] = departure.id
            if cached_exits is not None and identity not in recompute_ids:
                cached = cached_exits.get(identity)
                if cached is not None:
                    for key, weight in cached.items():
                        if contested is None or key[0] in contested:
                            self._loads[key] = self._loads.get(key, 0.0) + weight
                    continue
            for source, target, _, weight in junction_events(current, route, profile):
                if weight and (contested is None or source.id in contested):
                    key = (source.id, target.id)
                    self._loads[key] = self._loads.get(key, 0.0) + weight

    def exit_loads(self, cell: Cell) -> dict[int, float]:
        """Return the reservation weight of each outgoing edge of a junction."""
        if cell.kind is not CellKind.JUNCTION:
            return {}
        return {neighbor.id: self._loads.get((cell.id, neighbor.id), 0.0) for neighbor in cell.neighbors}

    def exit_load(self, cell: Cell, identity: int) -> float:
        """Return one claimant's planned exit load for a contested junction cell."""
        departure = self._exits.get(identity)
        if departure is None:
            return 0.0
        return self._loads.get((cell.id, departure), 0.0)
