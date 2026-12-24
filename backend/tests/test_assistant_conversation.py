import json

import httpx
import pytest

from app.config import settings


@pytest.fixture
def chat(client, monkeypatch):
    record = client.post("/api/ecg/demo").json()
    url = f"/api/ecg/{record['id']}/assistant"
    monkeypatch.setattr(settings, "ai_provider", "gemini")
    monkeypatch.setattr(settings, "ai_model", "fixture-model")
    monkeypatch.setattr(settings, "gemini_api_key", "fixture-key")

    def ask(question, answer_kind, answer, **selection):
        captured = {}

        async def reply(self, url, **request):
            captured["messages"] = request["json"]["messages"]
            payload = {
                "answer": answer,
                "answer_kind": answer_kind,
                "referenced_regions": [{"start": 4.0, "end": 12.0, "label": "Selected region"}],
                "referenced_beats": [2.024],
            }
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": json.dumps(payload)}}]},
            )

        monkeypatch.setattr(httpx.AsyncClient, "post", reply)
        response = client.post(url, json={"message": question, **selection})
        assert response.status_code == 200
        body = response.json()
        assert body["provider"] == "gemini"
        assert body["answer_kind"] == answer_kind
        return body, captured["messages"]

    return ask


def test_assistant_answers_by_intent_and_tracks_scope_across_turns(chat):
    first, _ = chat(
        "How many beats were detected in this segment?",
        "recording",
        "Here is the detected beat count for the selected segment.",
        segment={"start": 4.0, "end": 12.0},
    )
    first_region = first["evidence_provenance"]["scope"]
    assert first_region == {"kind": "segment", "start": 4.0, "end": 12.0}
    assert first["referenced_regions"] == [{"start": 4.0, "end": 12.0, "label": "Selected region"}]
    assert first["referenced_beats"] == []

    education, _ = chat(
        "What does RR interval mean?",
        "education",
        "It is the time between consecutive R peaks.",
        segment={"start": 20.0, "end": 28.0},
    )
    assert education["answer"] == "It is the time between consecutive R peaks."
    assert education["referenced_regions"] == []

    follow_up, messages = chat(
        "What was mean RR in that earlier segment?",
        "recording",
        "Here is the mean RR for the earlier segment.",
    )
    current = json.loads(messages[-1]["content"])
    prior = [json.loads(turn["content"]) for turn in messages[1:-1] if turn["role"] == "user"]
    assert prior[0]["prior_answer_scope"] == first_region
    assert prior[1]["prior_answer_scope"] is None
    assert messages[-2]["content"] == education["answer"]
    assert current["question"] == "What was mean RR in that earlier segment?"
    assert current["ecg_context"]["selected_segment"]["start"] == 4.0
    assert follow_up["evidence_provenance"]["scope"] == first_region

    changed, _ = chat(
        "What about this segment?",
        "recording",
        "Here are the measurements for the active selection.",
        segment={"start": 20.0, "end": 28.0},
    )
    assert changed["evidence_provenance"]["scope"]["start"] == 20.0
    assert changed["referenced_regions"] == []


def test_typed_time_range_selects_its_own_measurements(chat):
    reply, messages = chat(
        "What is the mean heart rate from 4 to 12 seconds?",
        "recording",
        "Here is the heart rate for that range.",
        segment={"start": 20.0, "end": 28.0},
    )
    assert reply["evidence_provenance"]["scope"] == {"kind": "segment", "start": 4.0, "end": 12.0}
    segment = json.loads(messages[-1]["content"])["ecg_context"]["selected_segment"]
    assert segment["rhythm"]["mean_hr"] is not None


def test_typed_comparison_supplies_both_ranges(chat):
    reply, messages = chat(
        "Compare the heart rate between 4 and 8 seconds with 24–28 seconds.",
        "recording",
        "Here is the comparison.",
    )
    comparison = json.loads(messages[-1]["content"])["ecg_context"]["comparison"]
    assert [(r["start"], r["end"]) for r in comparison.values()] == [(4.0, 8.0), (24.0, 28.0)]
    assert reply["evidence_provenance"]["scope"]["kind"] == "segment_comparison"
    follow_up, messages = chat(
        "Which of those two segments was faster?",
        "recording",
        "The second segment had the higher measured rate.",
    )
    follow_up_context = json.loads(messages[-1]["content"])["ecg_context"]
    assert follow_up_context["comparison"] == comparison
    assert follow_up["evidence_provenance"]["scope"] == reply["evidence_provenance"]["scope"]


def test_negative_typed_timestamp_is_not_reinterpreted_as_positive(client):
    record = client.post("/api/ecg/demo").json()
    response = client.post(
        f"/api/ecg/{record['id']}/assistant",
        json={"message": "What is the mean heart rate from -4 to 12 seconds?"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("question", "kind", "answer"),
    [
        ("Can you compare it?", "clarification", "Which two segments or beats should I compare?"),
        ("Thanks, that helps!", "conversation", "You're welcome."),
        ("What is 2 plus 2?", "conversation", "It's 4."),
    ],
)
def test_non_measurement_reply_does_not_show_ecg_links(chat, question, kind, answer):
    reply, _ = chat(question, kind, answer, segment={"start": 4.0, "end": 12.0})
    assert reply["answer"] == answer
    assert reply["referenced_regions"] == []
    assert reply["referenced_beats"] == []


@pytest.mark.parametrize(
    ("statuses", "provider_name", "answer"),
    [
        ([503, 200], "gemini", "323"),
        ([429], "error", "The AI service is limiting requests right now. Try again later."),
        ([503, 503], "error", "The AI service could not answer right now. Try again or use the demo explainer."),
    ],
)
def test_gemini_recovers_from_one_outage_without_retrying_quota(
    client, monkeypatch, statuses, provider_name, answer
):
    record = client.post("/api/ecg/demo").json()
    monkeypatch.setattr(settings, "ai_provider", "gemini")
    monkeypatch.setattr(settings, "ai_model", "fixture-model")
    monkeypatch.setattr(settings, "gemini_api_key", "fixture-key")
    calls = []

    async def post(self, url, **request):
        status = statuses[len(calls)]
        calls.append(request["json"])
        return httpx.Response(
            status,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "323"}}]} if status == 200 else {"error": "private"},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    response = client.post(f"/api/ecg/{record['id']}/assistant", json={"message": "What is 17 times 19?"})
    assert response.status_code == 200
    assert response.json()["provider"] == provider_name
    assert response.json()["answer"] == answer
    assert len(calls) == len(statuses)
    assert all(call == calls[0] for call in calls)


def test_urgent_symptom_guidance_survives_invalid_selection(client, monkeypatch):
    record = client.post("/api/ecg/demo").json()

    def unexpected(*args, **kwargs):
        pytest.fail("Urgent request attempted ECG processing or provider access")

    monkeypatch.setattr("app.main.build_context", unexpected)
    monkeypatch.setattr("app.main.provider", unexpected)
    response = client.post(
        f"/api/ecg/{record['id']}/assistant",
        json={"message": "I have severe chest pain. Check Beat 99999."},
    )
    assert response.status_code == 200
    assert response.json()["provider"] == "safety"
