import json

import pytest

from backend import resume_tailoring


RESUME = "Python Developer\nSkills: Python\nExperience: Built a small Python API."
JOB = "We require Python to build APIs."


def response_for(draft):
    class Response:
        status_code = 200

        @staticmethod
        def json():
            return {
                "choices": [
                    {"message": {"content": json.dumps(draft)}}
                ]
            }

    return Response()


def valid_draft():
    return {
        "fit_summary": "The resume shows Python API work relevant to the posting.",
        "keyword_review": [
            {
                "phrase": "Python",
                "priority": "required",
                "category": "technical",
                "job_evidence": "We require Python to build APIs.",
                "resume_evidence": "Python",
            }
        ],
        "skills_gaps": [],
        "experience_rewrites": [
            {
                "source_evidence": "Built a small Python API.",
                "rewritten_bullet": "Built a Python API.",
            }
        ],
        "ats_notes": [],
        "latex_source": (
            "\\documentclass{article}\n"
            "\\begin{document}\n"
            "\\section*{Skills}\nPython\n"
            "\\end{document}\n"
        ),
    }


def test_generate_accepts_supported_draft_and_checks_layout(monkeypatch):
    request = {}

    def mock_post(*args, **kwargs):
        request.update(kwargs["json"])
        return response_for(valid_draft())

    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        mock_post,
    )

    draft, checks = resume_tailoring.generate(
        api_key="test-key",
        model="test-model",
        resume_text=RESUME,
        job_title="Python Developer",
        company="Example",
        job_text=JOB,
    )

    assert draft.keyword_review[0].resume_evidence == "Python"
    assert request["response_format"] == {"type": "json_object"}
    assert checks == {
        "complete_latex_document": True,
        "no_tables_graphics_or_columns": True,
        "safe_latex_commands_and_packages": True,
        "standard_section_heading_present": True,
    }


def test_generate_uses_strict_schema_for_supported_groq_model(monkeypatch):
    request = {}

    def mock_post(*args, **kwargs):
        request.update(kwargs["json"])
        return response_for(valid_draft())

    monkeypatch.setattr(resume_tailoring.httpx, "post", mock_post)

    resume_tailoring.generate(
        api_key="test-key",
        model="openai/gpt-oss-20b",
        resume_text=RESUME,
        job_title="Python Developer",
        company="Example",
        job_text=JOB,
    )

    response_format = request["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    schema = response_format["json_schema"]["schema"]
    assert schema["required"] == list(schema["properties"])
    assert schema["additionalProperties"] is False
    assert (
        schema["properties"]["keyword_review"]["items"]["properties"][
            "resume_evidence"
        ]["type"]
        == ["string", "null"]
    )


def test_generate_reports_completion_token_limit(monkeypatch):
    class TruncatedResponse:
        status_code = 200

        @staticmethod
        def json():
            return {"choices": [{"finish_reason": "length"}]}

    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        lambda *args, **kwargs: TruncatedResponse(),
    )

    with pytest.raises(
        resume_tailoring.TailoringProviderError,
        match="stopped at the response limit",
    ):
        resume_tailoring.generate(
            api_key="test-key",
            model="openai/gpt-oss-20b",
            resume_text=RESUME,
            job_title="Python Developer",
            company="Example",
            job_text=JOB,
        )


def test_generate_rebuilds_job_evidence_from_saved_description(monkeypatch):
    draft = valid_draft()
    draft["keyword_review"][0]["job_evidence"] = "Build Python services."
    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        lambda *args, **kwargs: response_for(draft),
    )

    generated, _ = resume_tailoring.generate(
        api_key="test-key",
        model="test-model",
        resume_text=RESUME,
        job_title="Python Developer",
        company="Example",
        job_text=JOB,
    )

    assert generated.keyword_review[0].job_evidence == "Python"


def test_generate_explains_provider_request_too_large(monkeypatch):
    class TooLargeResponse:
        status_code = 413

        @staticmethod
        def json():
            return {"error": {"code": "request_too_large", "message": "Payload too big."}}

    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        lambda *args, **kwargs: TooLargeResponse(),
    )

    with pytest.raises(
        resume_tailoring.TailoringProviderError,
        match="request as too large \\(HTTP 413\\)",
    ):
        resume_tailoring.generate(
            api_key="test-key",
            model="test-model",
            resume_text=RESUME,
            job_title="Python Developer",
            company="Example",
            job_text=JOB,
        )


def test_generate_shows_safe_provider_error_detail(monkeypatch):
    class InvalidSchemaResponse:
        status_code = 400

        @staticmethod
        def json():
            return {
                "error": {
                    "code": "invalid_schema",
                    "message": "The response schema is unsupported.",
                }
            }

    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        lambda *args, **kwargs: InvalidSchemaResponse(),
    )

    with pytest.raises(
        resume_tailoring.TailoringProviderError,
        match="invalid_schema — The response schema is unsupported",
    ):
        resume_tailoring.generate(
            api_key="test-key",
            model="openai/gpt-oss-20b",
            resume_text=RESUME,
            job_title="Python Developer",
            company="Example",
            job_text=JOB,
        )


def test_generate_rejects_new_numbers_in_latex(monkeypatch):
    draft = valid_draft()
    draft["latex_source"] = draft["latex_source"].replace(
        "\\section*{Skills}", "\\section*{Skills}\nGPA: 4.0"
    )
    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        lambda *args, **kwargs: response_for(draft),
    )

    with pytest.raises(resume_tailoring.TailoringProviderError, match="added a number"):
        resume_tailoring.generate(
            api_key="test-key",
            model="test-model",
            resume_text=RESUME,
            job_title="Python Developer",
            company="Example",
            job_text=JOB,
        )


def test_generate_rejects_unquoted_job_phrase(monkeypatch):
    draft = valid_draft()
    draft["keyword_review"][0]["phrase"] = "Kubernetes"
    monkeypatch.setattr(
        resume_tailoring.httpx,
        "post",
        lambda *args, **kwargs: response_for(draft),
    )

    with pytest.raises(
        resume_tailoring.TailoringProviderError,
        match="job phrase that is not in the saved description",
    ):
        resume_tailoring.generate(
            api_key="test-key",
            model="test-model",
            resume_text=RESUME,
            job_title="Python Developer",
            company="Example",
            job_text=JOB,
        )


def test_format_checks_reject_file_commands_and_unknown_packages():
    latex = (
        "\\documentclass{article}\n"
        "\\usepackage{shellesc}\n"
        "\\begin{document}\n"
        "\\section*{Skills}\n\\write18{whoami}\n"
        "\\end{document}\n"
    )

    checks = resume_tailoring._format_checks(latex)

    assert checks["safe_latex_commands_and_packages"] is False
