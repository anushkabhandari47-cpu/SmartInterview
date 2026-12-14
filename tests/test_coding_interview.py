import pytest
import textwrap
import re
import shutil
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pymupdf
from fastapi.testclient import TestClient

from main import app
from database import init_db, SessionLocal
from app.models.user import User
from app.models.coding import CodingInterviewSession, CodingQuestion, CodingSubmission
from app.models.interview import InterviewSession
from app.core.security import hash_password, create_access_token
from app.services.code_execution_service import CodeExecutionService
from app.services.daa_coding_scenarios import SCENARIO_CODING_QUESTIONS
from app.services.coding_seed_data import (
    DAA_REFERENCE_SOLUTIONS,
    DAA_SCENARIO_CODING_QUESTIONS,
    DAA_SCENARIO_METADATA,
    seed_coding_questions_if_empty,
)

client = TestClient(app)


def _java_sandbox_available():
    return bool(shutil.which("javac") and shutil.which("java"))


@pytest.fixture(scope="module")
def setup_coding_env():
    init_db()
    db = SessionLocal()
    # Ensure test candidate exists
    user = db.query(User).filter(User.email == "coding_candidate@example.com").first()
    if not user:
        user = User(
            name="Code Candidate",
            email="coding_candidate@example.com",
            role="candidate"
        )
        user.hashed_password = hash_password("Secret123!")
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_access_token(user.id)
    db.close()
    return {"token": token, "headers": {"Authorization": f"Bearer {token}"}}


def test_get_coding_questions(setup_coding_env):
    headers = setup_coding_env["headers"]
    response = client.get("/coding/questions", headers=headers)
    assert response.status_code == 200
    questions = response.json()
    assert len(questions) == 37
    assert {
        "majority-element-divide-and-conquer",
        "fixed-point-binary-search",
        "koko-minimum-eating-speed",
        "fractional-knapsack-greedy",
        "kruskal-minimum-spanning-tree",
        "dijkstra-single-source-shortest-path",
    }.issubset({q["slug"] for q in questions})
    assert {q["unit_number"] for q in questions} == {1, 2, 3}
    assert all(not {"source_reference", "source_pdf_filename", "source_page_reference"}.intersection(q) for q in questions)
    majority = next(q for q in questions if q["slug"] == "majority-element-divide-and-conquer")
    assert "divide and conquer" in majority["search_text"].lower()
    assert "O(n log n)" in majority["search_text"]
    combined = client.get(
        "/coding/questions",
        headers=headers,
        params={"unit_number": 1, "topic": "Divide and Conquer", "difficulty": "Medium", "search": "quick sort"},
    )
    assert [question["slug"] for question in combined.json()] == ["quick-sort-in-place"]


def test_concurrent_coding_question_seed_requests_are_idempotent(setup_coding_env):
    headers = setup_coding_env["headers"]
    with ThreadPoolExecutor(max_workers=2) as workers:
        questions, stats = list(workers.map(
            lambda path: client.get(path, headers=headers),
            ("/coding/questions", "/coding/stats"),
        ))

    assert questions.status_code == 200
    assert stats.status_code == 200
    assert len(questions.json()) == 37


def test_get_coding_question_detail(setup_coding_env):
    headers = setup_coding_env["headers"]
    list_res = client.get("/coding/questions", headers=headers)
    question_id = list_res.json()[0]["id"]

    res = client.get(f"/coding/questions/{question_id}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "scenario_description" in data
    assert "task_description" in data
    assert not {"source_reference", "source_pdf_filename", "source_page_reference"}.intersection(data)
    assert data["expected_complexity"]
    assert "starter_code" in data
    assert "class Solution" in data["starter_code"]["java"]
    assert data["entry_point"] in data["starter_code"]["java"]
    assert "test_cases" in data
    assert len(data["test_cases"]) > 0


@pytest.mark.skipif(not _java_sandbox_available(), reason="A local Java JDK is unavailable")
def test_java_judge_compiles_and_evaluates_actual_cases():
    test_cases = [
        {"name": f"sum {left} and {right}", "input": [left, right], "expected": left + right}
        for left, right in [(1, 2), (0, 0), (-4, 9), (100, 200), (-8, -5)]
    ]
    correct = "public class Solution { public static int add(int a, int b) { return a + b; } }"
    passed = CodeExecutionService.run_tests(correct, "java", "add", test_cases)
    assert passed["error"] is None
    assert len(passed["results"]) == 5
    assert all(result["passed"] for result in passed["results"])
    empty_array = CodeExecutionService.run_tests(
        "public class Solution { public static int count(int[] values) { return values.length; } }",
        "java",
        "count",
        [{"name": "empty array", "input": [[]], "expected": 0}],
    )
    assert empty_array["error"] is None
    assert empty_array["results"][0]["passed"] is True

    borderline = (
        "public class Solution { public static int add(int a, int b) { "
        "return a == 100 && b == 200 ? -1 : a + b; } }"
    )
    evaluation = CodeExecutionService.evaluate_submission(
        code=borderline,
        language="java",
        entry_point="add",
        sample_tests=test_cases[:3],
        hidden_tests=test_cases[3:],
        scenario_title="Java judge regression",
        task_description="Add two integers.",
    )
    assert evaluation["passed_tests"] == 4
    assert evaluation["total_tests"] == 5
    assert evaluation["score"] == 80.0

    incorrect = "public class Solution { public static int add(int a, int b) { return a - b; } }"
    failed = CodeExecutionService.run_tests(incorrect, "java", "add", test_cases)
    assert failed["error"] is None
    assert sum(result["passed"] for result in failed["results"]) < 4

    compile_error = CodeExecutionService.run_tests(
        "class Solution { public static int add(int a, int b) { return a + ; } }",
        "java",
        "add",
        test_cases[:1],
    )
    assert compile_error["results"] == []
    assert "compilation failed" in compile_error["error"].lower()

    runtime_error = CodeExecutionService.run_tests(
        "class Solution { public static int fail(int value) { throw new IllegalStateException(\"test failure\"); } }",
        "java",
        "fail",
        [{"input": [1], "expected": 1}],
    )
    assert runtime_error["error"] is None
    assert runtime_error["results"][0]["passed"] is False
    assert "IllegalStateException" in runtime_error["results"][0]["error"]

    early_exit = CodeExecutionService.run_tests(
        "public class Solution { static { System.exit(0); } public static int add(int a, int b) { return a + b; } }",
        "java",
        "add",
        test_cases[:1],
    )
    assert early_exit["results"] == []
    assert "exited before returning" in early_exit["error"].lower()


@pytest.mark.skipif(not _java_sandbox_available(), reason="A local Java JDK is unavailable")
def test_java_judge_enforces_execution_timeout():
    infinite_loop = "class Solution { public static int spin(int value) { while (true) {} } }"
    result = CodeExecutionService.run_tests(
        infinite_loop,
        "java",
        "spin",
        [{"input": [1], "expected": 1}],
    )
    assert result["results"] == []
    assert "timed out" in result["error"].lower()


@pytest.mark.skipif(not _java_sandbox_available(), reason="A local Java JDK is unavailable")
def test_java_coding_api_runs_real_tests_and_unlocks_at_four_of_five(setup_coding_env):
    headers = setup_coding_env["headers"]
    cases = [
        {"name": "small sum", "input": [1, 2], "expected": 3},
        {"name": "zero sum", "input": [0, 0], "expected": 0},
        {"name": "positive sum", "input": [2, 3], "expected": 5},
    ]
    hidden = [
        {"name": "large sum", "input": [100, 200], "expected": 300},
        {"name": "edge sum", "input": [-7, 9], "expected": 2},
    ]
    db = SessionLocal()
    question = CodingQuestion(
        slug=f"java-endpoint-{uuid.uuid4().hex}",
        title="Java addition verification",
        scenario_title="Isolated Java runner test",
        scenario_description="Temporary test fixture.",
        task_description="Implement add(int a, int b).",
        difficulty="Easy",
        category="Test",
        tags=[],
        constraints=[],
        examples=[],
        starter_code={"java": "class Solution { public static int add(int a, int b) { return a + b; } }"},
        test_cases=cases,
        hidden_test_cases=hidden,
        hints=[],
        entry_point="add",
        is_active=True,
    )
    db.add(question)
    db.commit()
    question_id = question.id
    db.close()

    session_id = None
    try:
        session_response = client.post(f"/coding/questions/{question_id}/sessions", headers=headers)
        assert session_response.status_code == 200, session_response.text
        session_id = session_response.json()["id"]

        correct_code = "public class Solution { public static int add(int a, int b) { return a + b; } }"
        run_response = client.post(
            f"/coding/questions/{question_id}/run",
            headers=headers,
            json={"language": "java", "code": correct_code, "session_id": session_id},
        )
        assert run_response.status_code == 200, run_response.text
        assert run_response.json()["error"] is None
        assert all(result["passed"] for result in run_response.json()["results"])

        two_wrong = (
            "public class Solution { public static int add(int a, int b) { "
            "return a == 100 || a == 1 ? -1 : a + b; } }"
        )
        partial = client.post(
            f"/coding/questions/{question_id}/submit",
            headers=headers,
            json={"language": "java", "code": two_wrong, "session_id": session_id},
        )
        assert partial.status_code == 200, partial.text
        assert partial.json()["passed_tests"] == 3
        assert partial.json()["total_tests"] == 5
        assert partial.json()["session_status"] == "in_progress"

        one_wrong = (
            "public class Solution { public static int add(int a, int b) { "
            "return a == 100 ? -1 : a + b; } }"
        )
        completed = client.post(
            f"/coding/questions/{question_id}/submit",
            headers=headers,
            json={"language": "java", "code": one_wrong, "session_id": session_id},
        )
        assert completed.status_code == 200, completed.text
        assert completed.json()["passed_tests"] == 4
        assert completed.json()["total_tests"] == 5
        assert completed.json()["score"] == 80.0
        assert completed.json()["session_status"] == "completed"
    finally:
        cleanup = SessionLocal()
        try:
            if session_id is not None:
                cleanup.query(CodingInterviewSession).filter_by(id=session_id).delete(synchronize_session=False)
            cleanup.query(CodingSubmission).filter_by(question_id=question_id).delete(synchronize_session=False)
            cleanup.query(CodingQuestion).filter_by(id=question_id).delete(synchronize_session=False)
            cleanup.commit()
        finally:
            cleanup.close()


def test_run_code_tests_success_and_failure(setup_coding_env):
    headers = setup_coding_env["headers"]
    # Get the source-backed divide-and-conquer challenge.
    list_res = client.get("/coding/questions", headers=headers)
    majority = next(q for q in list_res.json() if q["slug"] == "majority-element-divide-and-conquer")

    # Correct solution
    correct_code = """
def majority_element(nums):
    def solve(left, right):
        if left == right:
            return nums[left]
        middle = (left + right) // 2
        left_candidate = solve(left, middle)
        right_candidate = solve(middle + 1, right)
        if left_candidate == right_candidate:
            return left_candidate
        left_count = sum(nums[index] == left_candidate for index in range(left, right + 1))
        right_count = sum(nums[index] == right_candidate for index in range(left, right + 1))
        length = right - left + 1
        if left_count > length // 2:
            return left_candidate
        if right_count > length // 2:
            return right_candidate
        return -1
    return solve(0, len(nums) - 1)
"""
    res = client.post(
        f"/coding/questions/{majority['id']}/run",
        headers=headers,
        json={"language": "python", "code": correct_code}
    )
    assert res.status_code == 200
    result_data = res.json()
    assert result_data["error"] is None
    assert len(result_data["results"]) == 3
    assert all(r["passed"] for r in result_data["results"])

    # Incorrect solution
    incorrect_code = """
def majority_element(nums):
    return -1
"""
    fail_res = client.post(
        f"/coding/questions/{majority['id']}/run",
        headers=headers,
        json={"language": "python", "code": incorrect_code}
    )
    assert fail_res.status_code == 200
    fail_data = fail_res.json()
    assert any(not r["passed"] for r in fail_data["results"])

    javascript_solution = """
function majority_element(nums) {
    function solve(left, right) {
        if (left === right) return nums[left];
        const middle = Math.floor((left + right) / 2);
        const leftCandidate = solve(left, middle);
        const rightCandidate = solve(middle + 1, right);
        if (leftCandidate === rightCandidate) return leftCandidate;
        let leftCount = 0;
        let rightCount = 0;
        for (let index = left; index <= right; index += 1) {
            if (nums[index] === leftCandidate) leftCount += 1;
            if (nums[index] === rightCandidate) rightCount += 1;
        }
        const length = right - left + 1;
        if (leftCount > Math.floor(length / 2)) return leftCandidate;
        if (rightCount > Math.floor(length / 2)) return rightCandidate;
        return -1;
    }
    return solve(0, nums.length - 1);
}
"""
    js_res = client.post(
        f"/coding/questions/{majority['id']}/run",
        headers=headers,
        json={"language": "javascript", "code": javascript_solution},
    )
    assert js_res.status_code == 422
    assert "Python or Java" in js_res.json()["detail"]


def test_submit_coding_solution_and_stats(setup_coding_env):
    headers = setup_coding_env["headers"]
    list_res = client.get("/coding/questions", headers=headers)
    majority = next(q for q in list_res.json() if q["slug"] == "majority-element-divide-and-conquer")

    correct_code = """
def majority_element(nums):
    def solve(left, right):
        if left == right:
            return nums[left]
        middle = (left + right) // 2
        left_candidate = solve(left, middle)
        right_candidate = solve(middle + 1, right)
        if left_candidate == right_candidate:
            return left_candidate
        left_count = sum(nums[index] == left_candidate for index in range(left, right + 1))
        right_count = sum(nums[index] == right_candidate for index in range(left, right + 1))
        length = right - left + 1
        if left_count > length // 2:
            return left_candidate
        if right_count > length // 2:
            return right_candidate
        return -1
    return solve(0, len(nums) - 1)
"""
    sub_res = client.post(
        f"/coding/questions/{majority['id']}/submit",
        headers=headers,
        json={"language": "python", "code": correct_code}
    )
    assert sub_res.status_code == 200
    sub_data = sub_res.json()
    assert sub_data["status"] == "passed"
    assert sub_data["score"] == 100.0
    assert sub_data["passed_tests"] == sub_data["total_tests"]
    assert "6 test cases passed" in sub_data["feedback"]
    assert "complexity is not inferred automatically" in sub_data["feedback"]
    assert "rubric" in sub_data

    # Check submissions history
    hist_res = client.get("/coding/submissions", headers=headers)
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert len(hist) >= 1
    assert hist[0]["question_id"] == majority["id"]
    assert hist[0]["score"] == 100.0

    # Check stats
    stats_res = client.get("/coding/stats", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["solved_count"] >= 1
    assert stats["total_submissions"] >= 1


def test_coding_session_reopens_saves_runs_and_completes(setup_coding_env):
    headers = setup_coding_env["headers"]
    questions = client.get("/coding/questions", headers=headers).json()
    majority = next(q for q in questions if q["slug"] == "majority-element-divide-and-conquer")

    started = client.post(f"/coding/questions/{majority['id']}/sessions", headers=headers)
    assert started.status_code == 200
    session = started.json()
    assert session["status"] == "in_progress"
    activity_response = client.post(
        f"/coding/sessions/{session['id']}/activity",
        headers=headers,
        json={
            "event_id": "paste-event-1",
            "event_type": "paste",
            "occurred_at": "2026-10-13T12:00:00Z",
            "clipboard_text": "must not be stored",
        },
    )
    assert activity_response.status_code == 404
    db = SessionLocal()
    try:
        stored_session = db.query(CodingInterviewSession).filter_by(id=session["id"]).one()
        assert stored_session.activity_events == []
    finally:
        db.close()
    reopened = client.post(f"/coding/questions/{majority['id']}/sessions", headers=headers)
    assert reopened.json()["id"] == session["id"]
    active_card = next(
        question
        for question in client.get("/coding/questions", headers=headers).json()
        if question["id"] == majority["id"]
    )
    assert active_card["session_in_progress"] is True

    correct_code = textwrap.dedent(
        """\
        def majority_element(nums):
            def solve(left, right):
                if left == right:
                    return nums[left]
                middle = (left + right) // 2
                left_candidate = solve(left, middle)
                right_candidate = solve(middle + 1, right)
                if left_candidate == right_candidate:
                    return left_candidate
                length = right - left + 1
                left_count = sum(nums[i] == left_candidate for i in range(left, right + 1))
                right_count = sum(nums[i] == right_candidate for i in range(left, right + 1))
                if left_count > length // 2:
                    return left_candidate
                if right_count > length // 2:
                    return right_candidate
                return -1
            return solve(0, len(nums) - 1)
        """
    )
    saved = client.patch(
        f"/coding/sessions/{session['id']}",
        headers=headers,
        json={"language": "python", "code": correct_code},
    )
    assert saved.status_code == 200
    assert saved.json()["code"] == correct_code
    resumed = client.post(f"/coding/questions/{majority['id']}/sessions", headers=headers)
    assert resumed.json()["id"] == session["id"]
    assert resumed.json()["code"] == correct_code

    run = client.post(
        f"/coding/questions/{majority['id']}/run",
        headers=headers,
        json={"language": "python", "code": correct_code, "session_id": session["id"]},
    )
    assert run.status_code == 200
    assert run.json()["session_run_count"] == 1
    assert run.json()["session_status"] == "in_progress"
    run_history = client.get("/interviews", headers=headers)
    coding_entry = next(item for item in run_history.json() if item["session_type"] == "coding" and item["id"] == session["id"])
    assert coding_entry["question_id"] == majority["id"]
    assert coding_entry["status"] == "in_progress"
    assert coding_entry["started_at"] and coding_entry["last_activity_at"]
    assert len([item for item in client.get("/interviews", headers=headers).json() if item["session_type"] == "coding" and item["id"] == session["id"]]) == 1

    submission = client.post(
        f"/coding/questions/{majority['id']}/submit",
        headers=headers,
        json={"language": "python", "code": correct_code, "session_id": session["id"]},
    )
    assert submission.status_code == 200
    assert submission.json()["session_status"] == "completed"
    completed = client.get(f"/coding/sessions/{session['id']}", headers=headers).json()
    assert completed["status"] == "completed"
    assert completed["last_submission_id"] == submission.json()["submission_id"]
    assert completed["run_count"] == 1
    completed_history = next(
        item for item in client.get("/interviews", headers=headers).json()
        if item["session_type"] == "coding" and item["id"] == session["id"]
    )
    assert completed_history["status"] == "completed"
    assert completed_history["submission_id"] == submission.json()["submission_id"]

    next_session = client.post(f"/coding/questions/{majority['id']}/sessions", headers=headers).json()
    assert next_session["id"] != session["id"]
    active_card = next(
        question
        for question in client.get("/coding/questions", headers=headers).json()
        if question["id"] == majority["id"]
    )
    assert active_card["session_in_progress"] is True

    abandoned = client.post(f"/coding/sessions/{next_session['id']}/abandon", headers=headers)
    assert abandoned.status_code == 200
    assert abandoned.json()["status"] == "abandoned"
    history = client.get("/interviews", headers=headers).json()
    abandoned_entry = next(item for item in history if item["session_type"] == "coding" and item["id"] == next_session["id"])
    assert abandoned_entry["status"] == "abandoned"
    assert client.post(
        f"/coding/questions/{majority['id']}/run",
        headers=headers,
        json={"language": "python", "code": correct_code, "session_id": next_session["id"]},
    ).status_code == 409


def test_coding_progression_requires_at_least_four_fifths(setup_coding_env, monkeypatch):
    headers = setup_coding_env["headers"]
    question = client.get("/coding/questions", headers=headers).json()[0]
    session = client.post(f"/coding/questions/{question['id']}/sessions", headers=headers).json()

    def partial_evaluation(passed_tests):
        return {
            "status": "partially_passed",
            "score": passed_tests * 20.0,
            "passed_tests": passed_tests,
            "total_tests": 5,
            "execution_time_ms": 1.0,
            "test_results": [],
            "feedback": "Test evaluation completed.",
            "rubric": {},
        }

    monkeypatch.setattr(
        CodeExecutionService,
        "evaluate_submission",
        classmethod(lambda cls, **kwargs: partial_evaluation(3)),
    )
    failed_to_qualify = client.post(
        f"/coding/questions/{question['id']}/submit",
        headers=headers,
        json={"language": "python", "code": "def example(): return 1", "session_id": session["id"]},
    )
    assert failed_to_qualify.status_code == 200
    assert failed_to_qualify.json()["session_status"] == "in_progress"

    monkeypatch.setattr(
        CodeExecutionService,
        "evaluate_submission",
        classmethod(lambda cls, **kwargs: partial_evaluation(4)),
    )
    qualified = client.post(
        f"/coding/questions/{question['id']}/submit",
        headers=headers,
        json={"language": "python", "code": "def example(): return 1", "session_id": session["id"]},
    )
    assert qualified.status_code == 200
    assert qualified.json()["session_status"] == "completed"


def test_all_daa_reference_solutions_pass_public_and_hidden_cases():
    solutions = {
        "majority-element-divide-and-conquer": textwrap.dedent(
            """\
            def majority_element(nums):
                def solve(left, right):
                    if left == right:
                        return nums[left]
                    middle = (left + right) // 2
                    left_candidate = solve(left, middle)
                    right_candidate = solve(middle + 1, right)
                    if left_candidate == right_candidate:
                        return left_candidate
                    length = right - left + 1
                    left_count = sum(nums[i] == left_candidate for i in range(left, right + 1))
                    right_count = sum(nums[i] == right_candidate for i in range(left, right + 1))
                    if left_count > length // 2:
                        return left_candidate
                    if right_count > length // 2:
                        return right_candidate
                    return -1
                return solve(0, len(nums) - 1)
            """
        ),
        "fixed-point-binary-search": textwrap.dedent(
            """\
            def find_fixed_point(values):
                low, high = 0, len(values) - 1
                while low <= high:
                    middle = (low + high) // 2
                    if values[middle] == middle:
                        return middle
                    if values[middle] < middle:
                        low = middle + 1
                    else:
                        high = middle - 1
                return -1
            """
        ),
        "koko-minimum-eating-speed": textwrap.dedent(
            """\
            def min_processing_speed(piles, hours):
                low, high = 1, max(piles)
                while low < high:
                    speed = (low + high) // 2
                    required = sum((pile + speed - 1) // speed for pile in piles)
                    if required <= hours:
                        high = speed
                    else:
                        low = speed + 1
                return low
            """
        ),
        "fractional-knapsack-greedy": textwrap.dedent(
            """\
            def fractional_knapsack(items, capacity):
                ordered = sorted(items, key=lambda item: item['profit'] / item['weight'], reverse=True)
                total = 0.0
                for item in ordered:
                    taken = min(capacity, item['weight'])
                    total += item['profit'] * taken / item['weight']
                    capacity -= taken
                    if capacity == 0:
                        break
                return total
            """
        ),
        "kruskal-minimum-spanning-tree": textwrap.dedent(
            """\
            def minimum_spanning_tree_cost(vertex_count, edges):
                parent = list(range(vertex_count))
                rank = [0] * vertex_count
                def find(vertex):
                    if parent[vertex] != vertex:
                        parent[vertex] = find(parent[vertex])
                    return parent[vertex]
                total = selected = 0
                for first, second, cost in sorted(edges, key=lambda edge: edge[2]):
                    first_root, second_root = find(first), find(second)
                    if first_root == second_root:
                        continue
                    if rank[first_root] < rank[second_root]:
                        first_root, second_root = second_root, first_root
                    parent[second_root] = first_root
                    if rank[first_root] == rank[second_root]:
                        rank[first_root] += 1
                    total += cost
                    selected += 1
                    if selected == vertex_count - 1:
                        return total
                return total if vertex_count == 1 else -1
            """
        ),
        "dijkstra-single-source-shortest-path": textwrap.dedent(
            """\
            def dijkstra_distances(vertex_count, edges, source):
                infinity = float('inf')
                costs = [[infinity] * vertex_count for _ in range(vertex_count)]
                for first, second, weight in edges:
                    costs[first][second] = min(costs[first][second], weight)
                    costs[second][first] = min(costs[second][first], weight)
                distances = costs[source][:]
                distances[source] = 0
                visited = [False] * vertex_count
                for _ in range(vertex_count):
                    current = min(
                        (vertex for vertex in range(vertex_count) if not visited[vertex]),
                        key=lambda vertex: distances[vertex],
                        default=-1,
                    )
                    if current == -1 or distances[current] == infinity:
                        break
                    visited[current] = True
                    for neighbor in range(vertex_count):
                        candidate = distances[current] + costs[current][neighbor]
                        if not visited[neighbor] and candidate < distances[neighbor]:
                            distances[neighbor] = candidate
                return [-1 if distance == infinity else distance for distance in distances]
            """
        ),
    }
    assert set(solutions).issubset({scenario["slug"] for scenario in SCENARIO_CODING_QUESTIONS})

    for scenario in SCENARIO_CODING_QUESTIONS:
        if scenario["slug"] not in solutions:
            continue
        result = CodeExecutionService.evaluate_submission(
            code=solutions[scenario["slug"]],
            language="python",
            entry_point=scenario["entry_point"],
            sample_tests=scenario["test_cases"],
            hidden_tests=scenario["hidden_test_cases"],
            scenario_title=scenario["scenario_title"],
            task_description=scenario["task_description"],
        )
        assert result["status"] == "passed", f"{scenario['slug']}: {result['feedback']}"
        assert result["passed_tests"] == result["total_tests"]
        assert result["rubric"]["complexity"] == "Not assessed automatically"


def test_full_daa_bank_sources_and_declared_language_references(setup_coding_env):
    assert len(DAA_SCENARIO_CODING_QUESTIONS) == 37
    assert len({scenario["scenario_id"] for scenario in DAA_SCENARIO_CODING_QUESTIONS}) == 37
    assert {unit: sum(DAA_SCENARIO_METADATA[item["slug"]]["unit_number"] == unit for item in DAA_SCENARIO_CODING_QUESTIONS) for unit in (1, 2, 3)} == {1: 10, 2: 12, 3: 15}

    for scenario in DAA_SCENARIO_CODING_QUESTIONS:
        metadata = DAA_SCENARIO_METADATA[scenario["slug"]]
        assert metadata["source_reference"].startswith("knowledge_base/DAA/")
        source_parts = metadata["source_reference"].split(",", 1)
        source_file = Path(source_parts[0])
        assert source_file.is_file(), scenario["slug"]
        page_match = re.search(r"pp?\.\s*(\d+)(?:-(\d+))?", source_parts[1])
        assert page_match, scenario["slug"]
        start_page = int(page_match.group(1))
        end_page = int(page_match.group(2) or start_page)
        assert end_page <= pymupdf.open(source_file).page_count, scenario["slug"]
        assert scenario["test_cases"] and scenario["hidden_test_cases"]
        references = DAA_REFERENCE_SOLUTIONS[scenario["slug"]]
        assert set(references) == set(scenario["starter_code"])
        for language, solution in references.items():
            if language != "python":
                continue
            result = CodeExecutionService.evaluate_submission(
                code=solution,
                language=language,
                entry_point=scenario["entry_point"],
                sample_tests=scenario["test_cases"],
                hidden_tests=scenario["hidden_test_cases"],
                scenario_title=scenario["scenario_title"],
                task_description=scenario["task_description"],
            )
            assert result["status"] == "passed", f"{scenario['slug']} ({language}): {result['feedback']}"
            assert result["passed_tests"] == result["total_tests"]


def test_coding_history_is_user_scoped_and_seeding_is_idempotent(setup_coding_env):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "coding_candidate@example.com").first()
        question = db.query(CodingQuestion).filter(CodingQuestion.slug == "fixed-point-binary-search").first()
        question_id = question.id
        seed_coding_questions_if_empty(db)
        seed_coding_questions_if_empty(db)
        active_count = db.query(CodingQuestion).filter(CodingQuestion.is_active == True).count()
        assert active_count == 37
        db.add(InterviewSession(user_id=user.id, title="History regression mock", status="completed", total_questions=1))
        db.commit()
        other = db.query(User).filter(User.email == "coding_history_other@example.com").first()
        if not other:
            other = User(name="Other Candidate", email="coding_history_other@example.com", role="candidate")
            other.hashed_password = hash_password("Secret123!")
            db.add(other)
            db.commit()
            db.refresh(other)
        other_token = create_access_token(other.id)
        other_headers = {"Authorization": f"Bearer {other_token}"}
    finally:
        db.close()

    started = client.post(f"/coding/questions/{question_id}/sessions", headers=setup_coding_env["headers"])
    assert started.status_code == 200
    session_id = started.json()["id"]
    assert client.get(f"/coding/sessions/{session_id}", headers=other_headers).status_code == 404
    history = client.get("/interviews", headers=setup_coding_env["headers"]).json()
    types = {item["session_type"] for item in history}
    assert {"mock", "coding"}.issubset(types)
    assert sum(item["session_type"] == "coding" and item["id"] == session_id for item in history) == 1


def test_sandbox_enforces_time_and_output_limits():
    timed_out = CodeExecutionService._execute_isolated(
        "while True:\n    pass\n",
        "python",
    )
    assert "timed out" in timed_out["error"].lower()

    output_limited = CodeExecutionService._execute_isolated(
        "print('x' * 1000000)\n",
        "python",
    )
    assert output_limited["error"]
    assert len(output_limited["error"]) <= 2000
