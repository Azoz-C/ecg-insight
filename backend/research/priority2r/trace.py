"""Instrument the frozen function's AST; never edit or monkeypatch production modules.

Only explicit research configurations alter named decisions. Baseline observations
return the same numerical objects. Reference annotations and record IDs are absent.
"""

import ast
import inspect
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np
from scipy import signal
from scipy.signal._peak_finding_utils import _select_by_peak_distance

from app.processing import peaks as production
from research.priority2r.phase1 import PHASE, digest, read


@dataclass(frozen=True)
class DetectorConfig:
    endpoint_rejection: bool = True
    threshold_origin: str = "local"
    candidate_separation: bool = True
    refinement: bool = True
    competition_energy: str = "refined"

    def __post_init__(self):
        if self.threshold_origin not in {"local", "original"}:
            raise ValueError("Unknown threshold origin")
        if self.competition_energy not in {"refined", "candidate"}:
            raise ValueError("Unknown competition energy coordinate")
        for name in ("endpoint_rejection", "candidate_separation", "refinement"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be a bool")

    def to_dict(self):
        return asdict(self)


CONFIGS = {
    "baseline": DetectorConfig(),
    "endpoint_off": DetectorConfig(endpoint_rejection=False),
    "global_threshold_origin": DetectorConfig(threshold_origin="original"),
    "candidate_distance_off": DetectorConfig(candidate_separation=False),
    "refinement_off": DetectorConfig(refinement=False),
    "consistent_competition_energy": DetectorConfig(competition_energy="candidate"),
}


def separation_lineage(energy, candidates, distance):
    """Replay only the installed Cython distance selector to log its first remover.

    The actual detector uses SciPy's returned candidates. This observational replay
    is checked exactly against that installed selector on every call. It follows
    v1.18.1's argsort/reverse-priority/ceil-distance operations, including ties.
    """
    keep = np.ones(len(candidates), dtype=bool)
    suppressor = np.full(len(candidates), -1, dtype=int)
    required = int(np.ceil(distance))
    for index in np.argsort(energy[candidates])[::-1]:
        if not keep[index]:
            continue
        for direction in (-1, 1):
            other = index + direction
            while 0 <= other < len(candidates) and abs(candidates[other] - candidates[index]) < required:
                if keep[other]:
                    suppressor[other] = candidates[index]
                keep[other] = False
                other += direction
    actual = _select_by_peak_distance(candidates, energy[candidates], distance)
    np.testing.assert_array_equal(keep, actual)
    return keep, suppressor


@dataclass
class DetectorTrace:
    ecg: np.ndarray
    fs: float
    offset: int
    config: DetectorConfig
    oracle: dict | None = None
    arrays: dict = field(default_factory=dict)
    blocks: list = field(default_factory=list)
    refinements: list = field(default_factory=list)
    survivors: list = field(default_factory=list)
    raw_candidates: np.ndarray = field(default_factory=lambda: np.array([], dtype=int))
    separated_candidates: np.ndarray = field(default_factory=lambda: np.array([], dtype=int))
    suppressors: np.ndarray = field(default_factory=lambda: np.array([], dtype=int))
    final_local: np.ndarray = field(default_factory=lambda: np.array([], dtype=int))
    debug: dict = field(default_factory=dict)
    active: dict | None = None

    def stage(self, name, value):
        if self.oracle is not None and name in self.oracle:
            override = np.asarray(self.oracle[name])
            if override.shape != self.ecg.shape or not np.isfinite(override).all():
                raise ValueError(f"Invalid diagnostic oracle stage {name}")
            value = override
        self.arrays[name] = value
        return value

    def first_block(self, block):
        return -(self.offset % block) if self.config.threshold_origin == "original" else 0

    def find_peaks(self, energy, *, distance):
        used_distance = distance if self.config.candidate_separation else 1
        actual = signal.find_peaks(energy, distance=used_distance)
        self.raw_candidates = signal.find_peaks(energy)[0]
        keep, self.suppressors = separation_lineage(energy, self.raw_candidates, used_distance)
        np.testing.assert_array_equal(self.raw_candidates[keep], actual[0])
        self.separated_candidates = actual[0]
        return actual

    def block(self, state):
        start, stop, block = state["start"], state["stop"], state["block"]
        lower, upper = max(0, start - block // 2), min(len(self.ecg), stop + block // 2)
        self.blocks.append(
            {
                "anchor_local": start,
                "anchor_original": self.offset + start,
                "start_local": max(0, start),
                "end_local": stop,
                "start_original": self.offset + max(0, start),
                "end_original": self.offset + stop,
                "support_start_local": lower,
                "support_end_local": upper,
                "support_start_original": self.offset + lower,
                "support_end_original": self.offset + upper,
                "support_samples": upper - lower,
                "noise_median": state["noise"],
                "threshold": state["level"],
                "partial_assignment": stop - max(0, start) < block,
                "origin": self.config.threshold_origin,
            }
        )

    def refinement_peak(self, value, candidate):
        return value if self.config.refinement else int(candidate)

    def refinement_event(self, state):
        candidate, peak = int(state["candidate"]), int(state["peak"])
        previous_peak = int(state["peaks"][-1]) if state["peaks"] else None
        previous_candidate = self.survivors[-1] if self.survivors else None
        energy = state["energy"]
        self.active = {
            "candidate_local": candidate,
            "candidate_original": self.offset + candidate,
            "candidate_energy": float(energy[candidate]),
            "threshold": float(state["thresholds"][candidate]),
            "search_start_local": int(state["lo"]),
            "search_end_local": int(state["hi"]),
            "median_start_local": max(0, candidate - round(self.fs * 0.3)),
            "median_end_local": min(len(self.ecg), candidate + round(self.fs * 0.3)),
            "local_median": float(state["local_baseline"]),
            "peak_local": peak,
            "peak_original": self.offset + peak,
            "displacement_samples": peak - candidate,
            "peak_minus_median": float(self.ecg[peak] - state["local_baseline"]),
            "previous_peak_local": previous_peak,
            "previous_candidate_local": previous_candidate,
            "previous_refined_energy": float(energy[previous_peak]) if previous_peak is not None else None,
            "previous_candidate_energy": float(energy[previous_candidate])
            if previous_candidate is not None
            else None,
            "endpoint_condition": bool(peak < self.fs * 0.25 or peak > len(self.ecg) - self.fs * 0.25),
            "decision": None,
            "final_survivor": False,
        }
        self.refinements.append(self.active)

    def endpoint(self, condition):
        return bool(condition and self.config.endpoint_rejection)

    def previous_energy(self, original_value, energy):
        if self.config.competition_energy == "candidate":
            return energy[self.survivors[-1]]
        return original_value

    def decision(self, name):
        self.active["decision"] = name
        candidate = self.active["candidate_local"]
        if name == "append":
            self.survivors.append(candidate)
        elif name == "replace_previous":
            self.active["replaced_candidate_local"] = self.survivors[-1]
            self.survivors[-1] = candidate

    def finish(self, result):
        self.final_local, self.debug = result
        survivors = set(self.survivors)
        for event in self.refinements:
            event["final_survivor"] = event["candidate_local"] in survivors
        assert len(self.survivors) == len(self.final_local)
        self.arrays["display_filtered"] = self.ecg
        return result

    @property
    def final_original(self):
        return self.final_local + self.offset

    def candidate_rows(self):
        energy, thresholds = self.arrays.get("energy"), self.arrays.get("thresholds")
        survivors = set(self.separated_candidates.tolist())
        events = {row["candidate_local"]: row for row in self.refinements}
        rows = []
        for i, sample in enumerate(self.raw_candidates):
            sample = int(sample)
            kept = sample in survivors
            row = {
                "candidate_local": sample,
                "candidate_original": self.offset + sample,
                "energy": float(energy[sample]),
                "threshold": float(thresholds[sample]),
                "distance_kept": kept,
                "suppressed_by_local": int(self.suppressors[i]) if not kept else None,
                "above_threshold": bool(energy[sample] > thresholds[sample]),
                "threshold_evaluated": kept,
            }
            if not kept:
                row["decision"] = "candidate_distance_suppression"
            elif sample not in events:
                row["decision"] = "below_threshold"
            else:
                row.update(events[sample])
                if not row["final_survivor"] and row["decision"] in {"append", "replace_previous"}:
                    row["decision"] = "replaced_later"
            rows.append(row)
        return rows


def expr(source):
    return ast.parse(source, mode="eval").body


def statement(source):
    return ast.parse(source).body[0]


class Observe(ast.NodeTransformer):
    """Small, asserted transformations of actual function nodes, not a second detector."""

    def __init__(self):
        self.markers = []

    def visit_Assign(self, node):
        self.generic_visit(node)
        target = ast.unparse(node.targets[0])
        if target in {"qrs", "energy", "thresholds", "chosen"}:
            node.value = ast.Call(
                func=expr("_trace.stage"), args=[ast.Constant(target), node.value], keywords=[]
            )
            self.markers.append(target)
        elif target == "peak":
            node.value = ast.Call(
                func=expr("_trace.refinement_peak"), args=[node.value, expr("candidate")], keywords=[]
            )
            self.markers.append("refinement")
            return [node, statement("_trace.refinement_event(locals())")]
        elif target == "peaks[-1]":
            self.markers.append("replace")
            return [node, statement("_trace.decision('replace_previous')")]
        elif target == "thresholds[start:stop]":
            node.targets[0].slice.lower = expr("max(0, start)")
            self.markers.append("threshold_assignment")
        return node

    def visit_Call(self, node):
        self.generic_visit(node)
        name = ast.unparse(node.func)
        if name == "np.gradient":
            self.markers.append("gradient")
            return ast.Call(func=expr("_trace.stage"), args=[ast.Constant("gradient"), node], keywords=[])
        if name == "signal.find_peaks":
            node.func = expr("_trace.find_peaks")
            self.markers.append("find_peaks")
        return node

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant) and node.right.value == 2:
            self.markers.append("squared_gradient")
            return ast.Call(
                func=expr("_trace.stage"), args=[ast.Constant("squared_gradient"), node], keywords=[]
            )
        return node

    def visit_For(self, node):
        self.generic_visit(node)
        if ast.unparse(node.target) == "start":
            node.iter.args[0] = expr("_trace.first_block(block)")
            node.body.append(statement("_trace.block(locals())"))
            self.markers.append("threshold_blocks")
        return node

    def visit_If(self, node):
        original = ast.unparse(node.test)
        self.generic_visit(node)
        if original == "peak < fs * 0.25 or peak > len(ecg) - fs * 0.25":
            node.test = ast.Call(func=expr("_trace.endpoint"), args=[node.test], keywords=[])
            node.body.insert(0, statement("_trace.decision('endpoint_rejection')"))
            self.markers.append("endpoint")
        elif original == "energy[candidate] > energy[peaks[-1]]":
            node.test.comparators[0] = expr("_trace.previous_energy(energy[peaks[-1]], energy)")
            assert not node.orelse
            node.orelse = [statement("_trace.decision('competition_rejected')")]
            self.markers.append("competition")
        return node

    def visit_Expr(self, node):
        self.generic_visit(node)
        if ast.unparse(node.value) == "peaks.append(peak)":
            self.markers.append("append")
            return [node, statement("_trace.decision('append')")]
        return node

    def visit_Return(self, node):
        self.generic_visit(node)
        node.value = ast.Call(func=expr("_trace.finish"), args=[node.value], keywords=[])
        self.markers.append("return")
        return node


@lru_cache(maxsize=1)
def instrumented_code():
    assert read(PHASE / "phase1-verification.json")["status"] == "passed"
    path = inspect.getsourcefile(production.detect_r_peaks)
    assert digest(path) == read(PHASE / "source-hashes.json")["backend/app/processing/peaks.py"]
    tree = ast.parse(inspect.getsource(production.detect_r_peaks))
    transformer = Observe()
    tree = transformer.visit(tree)
    expected = [
        "qrs",
        "gradient",
        "squared_gradient",
        "energy",
        "find_peaks",
        "thresholds",
        "threshold_assignment",
        "threshold_blocks",
        "chosen",
        "refinement",
        "endpoint",
        "replace",
        "competition",
        "append",
        "return",
        "return",
    ]
    assert sorted(transformer.markers) == sorted(expected), transformer.markers
    return compile(ast.fix_missing_locations(tree), "<priority2r:instrumented-frozen-detector>", "exec")


def trace_detector(ecg, fs, *, offset=0, config=None, diagnostic_oracle=None):
    """One observed span only; runtime has no record identity or annotation input.

    diagnostic_oracle is reserved for clearly labeled synthetic-gap counterfactuals.
    Candidates must call without it. All ordinary filtering remains outside this API.
    """
    if type(offset) is not int or offset < 0:
        raise ValueError("Original span offset must be a nonnegative integer")
    values = np.asarray(ecg, dtype=float)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all():
        raise ValueError("Trace requires a nonempty finite observed span")
    if not np.isfinite(fs) or fs <= 0:
        raise ValueError("Invalid sampling rate")
    if diagnostic_oracle is not None and not set(diagnostic_oracle) <= {
        "qrs",
        "gradient",
        "squared_gradient",
        "energy",
    }:
        raise ValueError("Only QRS/feature stages may be substituted in a diagnostic oracle")
    trace = DetectorTrace(values, fs, offset, config or DetectorConfig(), diagnostic_oracle)
    namespace = {**production.__dict__, "_trace": trace}
    exec(instrumented_code(), namespace)  # noqa: S102 -- compile only SHA-pinned local production AST
    namespace["detect_r_peaks"](values, fs)
    return trace
