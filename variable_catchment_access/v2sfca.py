"""Variable two-step floating catchment areas over a sparse OD matrix."""

from collections import defaultdict
from dataclasses import dataclass
from math import ceil, exp, fsum, isfinite


@dataclass(frozen=True)
class Catchment:
    minutes: float
    threshold_met: bool
    value: float


def calculate(demand, supply, od, *, population_threshold, ratio_threshold,
              start=10, step=2, cap=90, beta=1.15):
    """Return provider ratios and demand access scores with catchment diagnostics.

    OD rows are (demand ID, provider ID, minutes). Missing pairs are unreachable.
    Provider radii use the base population threshold (inclusive). Demand radii
    use the sum of the unweighted provider ratios (strictly above the target).
    Weighted scores use thirds of each final radius. When the threshold cannot
    be reached, use all pairs within cap and flag that catchment.
    """
    for value in (population_threshold, ratio_threshold, start, step, cap, beta):
        if not isfinite(value):
            raise ValueError("Thresholds, times and beta must be finite")
    if population_threshold <= 0 or ratio_threshold < 0 or not 0 <= start <= cap or step <= 0 or beta < 0:
        raise ValueError("Invalid thresholds, radius increments, cap or beta")
    for sizes in (demand, supply):
        if any(not isfinite(n) or n < 0 for n in sizes.values()):
            raise ValueError("Population and supply must be finite and nonnegative")
    incoming, outgoing = defaultdict(list), defaultdict(list)
    unique = set()
    for origin, facility, minutes in od:
        if origin not in demand or facility not in supply or not isfinite(minutes) or minutes < 0:
            raise ValueError("An OD row contains an unknown ID or invalid travel time")
        pair = (origin, facility)
        if pair in unique:
            raise ValueError(f"Duplicate OD pair: {pair}")
        unique.add(pair)
        if minutes <= cap:
            incoming[facility].append((minutes, origin))
            outgoing[origin].append((minutes, facility))

    def radius(neighbours, sizes, threshold, strict=False):
        groups = defaultdict(list)
        for minutes, place in neighbours:
            index = max(0, ceil((minutes - start) / step))
            groups[min(cap, start + step * index)].append(sizes[place])
        total = 0.0
        for minutes in sorted(groups):
            total += fsum(groups[minutes])
            if total > threshold or (not strict and total == threshold):
                return minutes, True, total
        return cap, False, total

    def weight(time, limit):
        if time <= limit / 3:
            return 1.0
        return exp(-beta) if time <= 2 * limit / 3 else exp(-4 * beta)

    unweighted = {}
    providers = {}
    for facility, amount in supply.items():
        neighbours = incoming[facility]
        minutes, met, total = radius(neighbours, demand, population_threshold)
        unweighted[facility] = amount / total if total else 0.0
        weighted = fsum(demand[place] * weight(time, minutes)
                        for time, place in neighbours if time <= minutes)
        providers[facility] = Catchment(minutes, met, amount / weighted if weighted else 0.0)

    access = {}
    for origin in demand:
        neighbours = outgoing[origin]
        minutes, met, _ = radius(neighbours, unweighted, ratio_threshold, strict=True)
        score = fsum(providers[place].value * weight(time, minutes)
                     for time, place in neighbours if time <= minutes)
        access[origin] = Catchment(minutes, met, score)
    return providers, access
