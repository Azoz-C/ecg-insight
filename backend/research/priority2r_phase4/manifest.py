"""Verify official INCART file and header provenance without reading outcomes."""

from __future__ import annotations

import json
import re
import stat
from collections import Counter
from datetime import UTC, datetime

import wfdb

from research.priority2r_phase4.acquire import DATA, RECORDS
from research.priority2r_phase4.setup import OUT, SOURCE_URL, sha

LEADS = ["I", "II", "III", "AVR", "AVL", "AVF", "V1", "V2", "V3", "V4", "V5", "V6"]


def header_metadata(record: str) -> dict:
    h = wfdb.rdheader(str(DATA / record))
    ids = [int(m.group(1)) for comment in h.comments if (m := re.fullmatch(r"patient\s+(\d+)", comment, re.IGNORECASE))]
    if len(ids) != 1:
        raise ValueError(f"No unique official source-patient ID for {record}")
    raw_lines = (DATA / f"{record}.hea").read_text(encoding="utf-8").splitlines()
    raw_gain_tokens = [line.split()[2] for line in raw_lines[1:13]]
    # INCART's official description defines these gains as ADC units per mV;
    # the header omits /mV, and WFDB's documented/default physical unit is mV.
    valid = (h.n_sig == 12 and h.fs == 257 and h.sig_len == 462600
             and h.sig_name == LEADS and h.units == ["mV"] * 12
             and all(g > 0 for g in h.adc_gain) and len(h.baseline) == 12)
    return {"record": record, "patient_id": ids[0], "fs": h.fs,
            "duration_seconds": h.sig_len / h.fs, "samples": h.sig_len,
            "signal_count": h.n_sig, "leads": h.sig_name, "physical_units": h.units,
            "adc_gain_per_mV": h.adc_gain, "baseline": h.baseline,
            "unit_provenance": ("official INCART description: ADC units per mV; WFDB rdheader mV default because /mV is absent in signal-line gain token"
                                if all("/" not in x for x in raw_gain_tokens)
                                else "explicit header physical units and official INCART description: ADC units per mV"),
            "raw_gain_tokens": raw_gain_tokens, "header_contract_valid": valid,
            "annotation_file_present": (DATA / f"{record}.atr").is_file()}


def main() -> None:
    seal = json.loads((OUT / "phase4-protocol-seal.json").read_text(encoding="utf-8"))
    assert sha(OUT / "phase4-validation-protocol.json") == seal["protocol_sha256"]
    download = json.loads((OUT / "phase4-incart-download.json").read_text(encoding="utf-8"))
    assert download["source"] == SOURCE_URL and download["complete"]
    assert (DATA / "RECORDS").read_text(encoding="utf-8").split() == RECORDS
    files = download["files"]
    assert all(sha(DATA / x["file"]) == x["sha256"] for x in files)
    records = [header_metadata(x) for x in RECORDS]
    patient_lines = (DATA / "files-patients-diagnoses.txt").read_text(encoding="utf-8", errors="replace").splitlines()
    official_map = {}
    for index, line in enumerate(patient_lines[:-1]):
        match = re.fullmatch(r"patient\s+(\d+)", line.strip(), re.IGNORECASE)
        if match:
            official_map.update({record: int(match.group(1)) for record in patient_lines[index + 1].split()})
    assert set(official_map) == set(RECORDS)
    assert all(official_map[x["record"]] == x["patient_id"] for x in records)
    counts = dict(sorted(Counter(x["patient_id"] for x in records).items()))
    assert len(records) == 75 and len(counts) == 32 and sorted(counts) == list(range(1, 33))
    assert len(files) == 229 and all(r["header_contract_valid"] and r["annotation_file_present"] for r in records)
    value = {"source": SOURCE_URL, "version": "1.0.0", "status": "verified_headers_before_scoring",
             "official_dataset_description": "https://physionet.org/content/incartdb/1.0.0/",
             "official_dataset_description_sha256": None,
             "files": files, "records": records,
             "record_count": 75, "lead_count_per_record": 12, "intended_record_leads": 900,
             "source_patient_count": 32, "records_by_patient": counts,
             "patient_mapping_crosscheck": "all 75 .hea patient comments agree with official files-patients-diagnoses.txt",
             "notes": ["All file SHA-256 values are from local copies of official PhysioNet v1.0.0.",
                       "Gain tokens do not explicitly append /mV; the official database description defines ADC units per mV and WFDB resolves unit=mV.",
                       "No signal samples or annotation outcomes were read to build this manifest."]}
    path = OUT / "phase4-incart-manifest.json"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    deviations = {
        "recorded_before_first_candidate_score_utc": datetime.now(UTC).isoformat(),
        "deviations": [
            {"classification": "non-outcome-bearing technical clarification",
             "description": "Protocol names aVR/aVL/aVF in conventional case; official headers spell AVR/AVL/AVF. All 12 stored channels will be evaluated by index and official header name; no lead selected or removed."},
            {"classification": "non-outcome-bearing technical clarification",
             "description": "Official signal-line gain tokens omit /mV; the versioned PhysioNet description specifies ADC units per mV and WFDB resolves mV as default physical unit. Explicit header gains and baselines will be used; no counts treated as mV."},
        ],
        "outcome_bearing_deviations": 0,
    }
    with (OUT / "phase4-protocol-deviations.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(deviations, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    for item in files:
        (DATA / item["file"]).chmod(stat.S_IREAD)
    print(f"MANIFEST 75 records 900 record-leads 32 patients; SHA256 {sha(path)}")


if __name__ == "__main__":
    main()
