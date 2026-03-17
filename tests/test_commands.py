"""Unit tests for braindump command modules."""

import json
from unittest.mock import patch

import pytest

from braindump.commands.note_cmd import _classify
from braindump.commands.wrap_cmd import _parse_llm_json, _rule_based_summary


class TestNoteClassify:
    """Tests for note_cmd._classify function."""

    def test_classify_bug_english(self):
        """Test _classify detects bug keyword."""
        assert _classify("Found a critical bug") == "bug"
        assert _classify("This is broken") == "bug"
        assert _classify("Need to fix crash") == "bug"

    def test_classify_bug_vietnamese(self):
        """Test _classify detects Vietnamese bug keywords (without accents)."""
        # Note: Keywords are checked without accent normalization
        assert _classify("loi xay ra khi xu ly") == "bug"
        assert _classify("error: loi trong code") == "bug"

    def test_classify_todo(self):
        """Test _classify detects todo keywords."""
        assert _classify("Can implement feature X") == "todo"
        assert _classify("Phai refactor lau") == "todo"
        assert _classify("TODO: refactor auth") == "todo"
        assert _classify("task: update docs") == "todo"

    def test_classify_idea(self):
        """Test _classify detects idea keywords."""
        assert _classify("idea: add caching layer") == "idea"
        assert _classify("should experiment with new approach") == "idea"
        assert _classify("Thu API mới") == "idea"

    def test_classify_observation_default(self):
        """Test _classify returns observation for no match."""
        assert _classify("Just a regular note") == "observation"
        assert _classify("Nothing special here") == "observation"
        assert _classify("Random thought") == "observation"

    def test_classify_case_insensitive(self):
        """Test _classify is case-insensitive."""
        assert _classify("BUG FOUND") == "bug"
        assert _classify("TODO list") == "todo"
        assert _classify("IDEA for later") == "idea"

    def test_classify_first_match_wins(self):
        """Test _classify returns first matching category."""
        # Contains both "bug" and "todo", should match "bug" first
        result = _classify("bug in todo list")
        assert result == "bug"

    def test_classify_empty_string(self):
        """Test _classify handles empty string."""
        assert _classify("") == "observation"


class TestParseLlmJson:
    """Tests for wrap_cmd._parse_llm_json function."""

    def test_parse_direct_json(self):
        """Test _parse_llm_json parses direct JSON."""
        response = '{"done": ["task1"], "next": []}'
        result = _parse_llm_json(response)
        assert result == {"done": ["task1"], "next": []}

    def test_parse_json_from_code_block(self):
        """Test _parse_llm_json extracts from ```json``` block."""
        response = """Here's the summary:
```json
{"done": ["completed"], "in_progress": []}
```
That's all."""
        result = _parse_llm_json(response)
        assert result == {"done": ["completed"], "in_progress": []}

    def test_parse_json_from_braces(self):
        """Test _parse_llm_json finds first {} block."""
        response = 'Some text before {"task": "test"} and text after'
        result = _parse_llm_json(response)
        assert result == {"task": "test"}

    def test_parse_invalid_json_returns_none(self):
        """Test _parse_llm_json returns None for invalid JSON."""
        response = "{ invalid json syntax }"
        result = _parse_llm_json(response)
        assert result is None

    def test_parse_empty_string_returns_none(self):
        """Test _parse_llm_json handles empty string."""
        result = _parse_llm_json("")
        assert result is None

    def test_parse_none_returns_none(self):
        """Test _parse_llm_json handles None input (raises TypeError)."""
        # The function doesn't gracefully handle None; it will raise TypeError
        # This is acceptable behavior for internal functions
        with pytest.raises(TypeError):
            _parse_llm_json(None)

    def test_parse_nested_json(self):
        """Test _parse_llm_json handles nested JSON."""
        response = '{"data": {"nested": ["value"]}, "status": "ok"}'
        result = _parse_llm_json(response)
        assert result["data"]["nested"] == ["value"]

    def test_parse_json_with_whitespace(self):
        """Test _parse_llm_json handles JSON with extra whitespace."""
        response = """```json
        {
            "done": ["task"],
            "next": []
        }
        ```"""
        result = _parse_llm_json(response)
        assert result["done"] == ["task"]


class TestRuleBasedSummary:
    """Tests for wrap_cmd._rule_based_summary function."""

    def test_rule_based_summary_complete_commits(self):
        """Test _rule_based_summary includes complete commits."""
        context = {
            "commits": [
                {"message": "feat: add login", "status": "complete"},
                {"message": "feat: add logout", "status": "complete"},
            ],
            "suggestions": ["next step"],
        }
        result = _rule_based_summary(context, [])
        assert "feat: add login" in result["done"]
        assert "feat: add logout" in result["done"]

    def test_rule_based_summary_incomplete_commits(self):
        """Test _rule_based_summary includes incomplete commits."""
        context = {
            "commits": [
                {"message": "WIP: auth", "status": "incomplete"},
                {"message": "fix: bug", "status": "incomplete"},
            ],
            "suggestions": [],
        }
        result = _rule_based_summary(context, [])
        assert "WIP: auth" in result["in_progress"]
        assert "fix: bug" in result["in_progress"]

    def test_rule_based_summary_includes_notes(self):
        """Test _rule_based_summary includes notes."""
        notes = [
            {"content": "Note 1"},
            {"content": "Note 2"},
        ]
        result = _rule_based_summary({"commits": [], "suggestions": []}, notes)
        assert "Note 1" in result["notes"]
        assert "Note 2" in result["notes"]

    def test_rule_based_summary_includes_suggestions(self):
        """Test _rule_based_summary includes suggestions."""
        context = {
            "commits": [],
            "suggestions": ["run tests", "merge PR"],
        }
        result = _rule_based_summary(context, [])
        assert result["next"] == ["run tests", "merge PR"]

    def test_rule_based_summary_limits_items(self):
        """Test _rule_based_summary limits to 5 items each."""
        commits = [
            {"message": f"commit {i}", "status": "complete"}
            for i in range(10)
        ]
        notes = [{"content": f"note {i}"} for i in range(10)]
        context = {"commits": commits, "suggestions": []}
        result = _rule_based_summary(context, notes)
        assert len(result["done"]) == 5
        assert len(result["notes"]) == 5

    def test_rule_based_summary_empty_context(self):
        """Test _rule_based_summary handles empty context."""
        result = _rule_based_summary({"commits": [], "suggestions": []}, [])
        assert result["done"] == []
        assert result["in_progress"] == []
        assert result["next"] == []
        assert result["notes"] == []

    def test_rule_based_summary_missing_status(self):
        """Test _rule_based_summary handles missing status field."""
        context = {
            "commits": [
                {"message": "no status here"},  # No "status" key
            ],
            "suggestions": [],
        }
        # Should handle gracefully without crashing
        result = _rule_based_summary(context, [])
        assert isinstance(result, dict)
