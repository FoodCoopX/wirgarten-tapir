from ortools.sat.python import cp_model

# How much worse than the best plan an offered alternative may be.
ALTERNATIVE_TOLERANCE_PERCENT = 5


class BreadSolutionCollector(cp_model.CpSolverSolutionCallback):
    def __init__(self, max_solutions, extract_fn):
        super().__init__()
        # Zero or less would make the trim below truncate the list to [:0].
        self._max_solutions = max(1, max_solutions)
        self._extract_fn = extract_fn
        self._solutions = []

    def on_solution_callback(self):
        solution = self._extract_fn(self)
        solution["_objective"] = self.ObjectiveValue()
        self._solutions.append(solution)
        if len(self._solutions) > self._max_solutions * 3:
            self._solutions.sort(key=lambda s: s["_objective"], reverse=True)
            self._solutions = self._solutions[: self._max_solutions]

    def get_best_solutions(self):
        """Return the N best DISTINCT solutions sorted by objective (descending).

        Leaves out the poor intermediate solutions the solver finds early on,
        see _is_good_alternative.
        """
        if not self._solutions:
            return []

        self._solutions.sort(key=lambda s: s["_objective"], reverse=True)
        best = self._solutions[0]

        good = []
        seen_fingerprints = set()
        for sol in self._solutions:
            if not _is_good_alternative(sol, best):
                continue

            fp = _solution_fingerprint(sol)
            if fp in seen_fingerprints:
                continue
            seen_fingerprints.add(fp)

            good.append(sol)
            if len(good) >= self._max_solutions:
                break

        return good

    @property
    def solutions(self) -> list[dict]:
        return self._solutions


def _is_good_alternative(sol: dict, best: dict) -> bool:
    """
    Compares what matters in a plan rather than the objective: an oven session
    weighs as much there as 1000 favourites, so a few percent of it would allow
    any number of unmet favourites.
    """
    if len(sol["stove_sessions"]) > len(best["stove_sessions"]):
        return False

    baked = sum(sol["bread_quantities"].values())
    best_baked = sum(best["bread_quantities"].values())
    return baked * 100 <= best_baked * (100 + ALTERNATIVE_TOLERANCE_PERCENT) and sol[
        "members_satisfied"
    ] * 100 >= best["members_satisfied"] * (100 - ALTERNATIVE_TOLERANCE_PERCENT)


def _solution_fingerprint(sol: dict) -> str:
    """The order of the sessions, and of the layers in one, makes no difference."""
    parts = []
    for sess in sol.get("stove_sessions", []):
        layer_parts = []
        for breads_on_layer in sess:
            if not breads_on_layer:
                layer_parts.append("_")
            else:
                layer_parts.append(
                    "+".join(f"{b_id}:{qty}" for b_id, qty in sorted(breads_on_layer))
                )
        parts.append("|".join(sorted(layer_parts)))
    stove_fp = "||".join(sorted(parts))

    dist = sol.get("distribution", {})
    dist_parts = sorted(f"{k}={v}" for k, v in dist.items() if v > 0)
    dist_fp = ",".join(dist_parts)

    return f"{stove_fp}###{dist_fp}"
