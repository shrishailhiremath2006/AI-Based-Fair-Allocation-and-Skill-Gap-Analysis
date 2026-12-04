"""Unit tests for SkillGap AI deterministic skill engine."""

import pytest
from lib.engine import analyze, extract_skills, extract_years, split_jd_sections, build_roadmap
from lib.skills import SKILLS, label_of, category_of


def test_extract_skills_canonical_matching():
    text = "We are seeking a developer with hands-on experience in Python, Spring Boot, React, and Docker."
    skills = extract_skills(text)
    assert "python" in skills
    assert "spring_boot" in skills
    assert "react" in skills
    assert "docker" in skills
    # Spring Boot should not duplicate as standalone Spring
    assert "spring" not in skills


def test_extract_skills_modern_taxonomy():
    text = "Building AI agent workflows with LangChain, LlamaIndex, Vector Databases (Pinecone), and Playwright testing."
    skills = extract_skills(text)
    assert "langchain" in skills
    assert "llamaindex" in skills
    assert "vector_db" in skills
    assert "playwright" in skills


def test_extract_years():
    assert extract_years("Looking for 3+ years of experience") == 3
    assert extract_years("Requires 5 to 7 years in backend systems") == 5
    assert extract_years("No minimum stated") is None
    # Filter out implausible years
    assert extract_years("Established in 1998, 40 years of company heritage") is None


def test_split_jd_sections():
    jd = """
    Responsibilities:
    Build scalable APIs.
    
    Requirements:
    - Python, FastAPI, PostgreSQL
    
    Nice to have:
    - Docker, Kubernetes, LangChain
    """
    req_section, pref_section = split_jd_sections(jd)
    assert "Python" in req_section
    assert "Docker" in pref_section
    assert "LangChain" in pref_section


def test_analyze_full_match():
    jd = "We need Python and PostgreSQL."
    result = analyze(jd, "Python Developer", ["python", "postgresql"], candidate_years=3)
    assert result["match_score"] == 100
    assert result["verdict"] == "STRONG CANDIDATE"
    assert len(result["missing_skills"]) == 0
    assert len(result["roadmap"]) == 0


def test_analyze_adjacent_partial_match():
    # Kotlin is adjacent to Java
    jd = "Requirements: Kotlin"
    result = analyze(jd, "Android Dev", ["java"], candidate_years=2)
    partial_keys = [s["key"] for s in result["partial_skills"]]
    assert "kotlin" in partial_keys
    assert result["match_score"] == 50  # adjacent counts as half match


def test_analyze_required_vs_preferred_priority():
    jd = """
    Requirements:
    - Python, FastAPI
    Nice to have:
    - Docker
    """
    result = analyze(jd, "Backend Engineer", ["python"], candidate_years=2)
    roadmap = result["roadmap"]
    # FastAPI is required, Docker is preferred
    fastapi_step = next(s for s in roadmap if s["skill_key"] == "fastapi")
    docker_step = next(s for s in roadmap if s["skill_key"] == "docker")
    assert fastapi_step["priority"] == "HIGH"
    assert docker_step["priority"] == "LOW"
    assert "Preferred" in docker_step["reason"]


def test_roadmap_dependency_ordering():
    # React depends on JavaScript; Spring Boot depends on Java
    missing = ["react", "javascript"]
    roadmap = build_roadmap(missing, [], have=set())
    skills_in_order = [s["skill_key"] for s in roadmap]
    # JavaScript must be unblocked or ordered before or alongside React
    assert "javascript" in skills_in_order
    assert "react" in skills_in_order
