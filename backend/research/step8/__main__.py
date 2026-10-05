"""Explicit, non-overwriting entry points for the Step 8 workflows."""

import argparse
from pathlib import Path

import numpy as np

from research.step8.contracts import GateError, read_json, validate_manifest, write_new


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "diagnostic",
            "readiness",
            "qualify",
            "packet",
            "audit",
            "import",
            "features",
            "experiment",
            "calibrate",
            "freeze",
            "evaluate",
            "measurement",
            "cached-measurement",
            "prepare-reviewers",
            "reviewer-status",
            "assign-reviewers",
            "release-reviewers",
        ],
    )
    for key in (
        "output",
        "manifest",
        "waveforms",
        "registry",
        "r1",
        "r2",
        "adjudications",
        "mechanisms",
        "candidate",
        "calibration",
        "frozen",
        "input",
    ):
        parser.add_argument("--" + key)
    args = parser.parse_args()

    def read(key):
        value = getattr(args, key)
        if not value:
            parser.error("--" + key + " is required for " + args.action)
        return read_json(value)

    def output():
        if not args.output:
            parser.error("--output is required")
        if Path(args.output).exists():
            raise FileExistsError("Output already exists; refusing to repeat or overwrite this run.")
        return args.output

    try:
        if args.action == "prepare-reviewers":
            from research.step8.onboarding import prepare_onboarding

            result = prepare_onboarding(read("manifest"), output())
        elif args.action == "reviewer-status":
            from research.step8.onboarding import reviewer_status

            result = reviewer_status(read("registry"), read("manifest"))
            write_new(output(), result)
        elif args.action == "assign-reviewers":
            from research.step8.onboarding import assign_reviewers

            result = assign_reviewers(read("registry"), read("manifest"))
            write_new(output(), result)
        elif args.action == "release-reviewers":
            from research.step8.onboarding import release_reviewers

            if not args.input:
                parser.error("--input must specify the original packet directory")
            result = release_reviewers(args.input, read("manifest"), read("registry"), output())
        elif args.action == "diagnostic":
            from research.step8.prepare import prepare_diagnostic

            result = prepare_diagnostic(output())
        elif args.action == "readiness":
            from research.step8.prepare import readiness

            result = readiness(output())
        elif args.action == "qualify":
            result = validate_manifest(read("manifest"))
        elif args.action == "packet":
            from research.step8.review import build_packet

            if not args.waveforms:
                parser.error("--waveforms is required")
            with np.load(args.waveforms, allow_pickle=False) as archive:
                result = build_packet(read("manifest"), dict(archive), output(), "new_patient")
        elif args.action == "audit":
            from research.step8.review import audit_bundle

            result = audit_bundle(args.input)
        elif args.action == "import":
            from research.step8.review import merge_reviews

            result = merge_reviews(
                read("manifest"),
                read("r1"),
                read("r2"),
                read("registry"),
                read("adjudications") if args.adjudications else None,
            )
            write_new(output(), result)
        elif args.action == "features":
            from research.step8.features import extract_manifest_features

            if not args.waveforms:
                parser.error("--waveforms is required")
            with np.load(args.waveforms, allow_pickle=False) as archive:
                result = {
                    "status": "features_prepared_no_fitting",
                    "rows": extract_manifest_features(read("manifest"), dict(archive)),
                }
            write_new(output(), result)
        elif args.action == "cached-measurement":
            from research.step8.utility import cached_measurement_report

            result = cached_measurement_report(output())
        elif args.action == "experiment":
            from research.step8.experiment import run_experiment

            path = output()
            result = run_experiment(
                read("manifest"), read("mechanisms"), Path(path).with_suffix(".started.json")
            )
            write_new(output(), result)
        elif args.action == "calibrate":
            from research.step8.evaluation import calibrate

            result = calibrate(read("candidate"), read("manifest"))
            write_new(output(), result)
        elif args.action == "freeze":
            from research.step8.evaluation import freeze

            result = freeze(read("candidate"), read("calibration"), read("manifest"), output())
        elif args.action == "evaluate":
            from research.step8.evaluation import evaluate_frozen

            result = evaluate_frozen(read("frozen"), read("manifest"), output())
        else:
            from research.step8.utility import measurement_report

            result = measurement_report(**read("input"))
            write_new(output(), result)
        print({"status": result.get("status", "prepared"), "output": args.output})
    except (GateError, FileExistsError) as exc:
        raise SystemExit("Gate blocked: " + str(exc)) from exc


if __name__ == "__main__":
    main()
