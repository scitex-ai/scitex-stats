"""Tests for `scitex_stats.auto._decision_tree`.

Module was at 43% — the data dict was importable but none of the
rendering helpers were called by the existing test suite.
"""

from __future__ import annotations

import subprocess
import sys

import pytest

from scitex_stats.auto._decision_tree import (
    DECISION_TREE,
    DecisionNode,
    get_decision_tree,
    get_leaf_node_test_ids,
    render_flowchart_mermaid,
)


def test_decision_tree_dict_shape_case_1():
    # Arrange
    # Act
    out = get_decision_tree()
    # Assert
    assert isinstance(out, dict) and out
    sample = next(iter(out.values()))


def test_decision_tree_dict_shape_id_label_emphasis_children():
    # Arrange
    out = get_decision_tree()
    # Act
    sample = next(iter(out.values()))
    # Assert
    for k in ("id", "label", "shape", "emphasis", "children", "test_id"):
        assert k in sample


def test_decision_tree_module_dict_consistent_with_helper():
    # Arrange
    # Act
    helper = get_decision_tree()
    # Assert
    assert set(helper.keys()) == set(DECISION_TREE.keys())


def test_decision_node_dataclass_fields_round_trip_decisionnode():
    # Arrange
    # Act
    sample_id = next(iter(DECISION_TREE))
    node = DECISION_TREE[sample_id]
    # Assert
    assert isinstance(node, DecisionNode)


def test_decision_node_dataclass_fields_round_trip_children_edge_label_child_id_str():
    # Arrange
    # Act
    sample_id = next(iter(DECISION_TREE))
    node = DECISION_TREE[sample_id]
    # Assert
    for edge_label, child_id in node.children:
        assert isinstance(edge_label, str) and isinstance(child_id, str)


def test_get_leaf_node_test_ids_only_returns_test_carrying_nodes_leaves_dict():
    # Arrange
    # Act
    leaves = get_leaf_node_test_ids()
    # Assert
    assert isinstance(leaves, dict) and leaves


def test_get_leaf_node_test_ids_only_returns_test_carrying_nodes_node_id_test_id_items_leaves():
    # Arrange
    # Act
    leaves = get_leaf_node_test_ids()
    # Assert
    for node_id, test_id in leaves.items():
        assert test_id is not None and DECISION_TREE[node_id].test_id == test_id


def test_render_flowchart_mermaid_emits_non_empty_markup_str_strip():
    # Arrange
    # Act
    out = render_flowchart_mermaid()
    # Assert
    assert isinstance(out, str) and out.strip()


def test_render_flowchart_mermaid_emits_non_empty_markup_graph_lower():
    # Arrange
    # Act
    out = render_flowchart_mermaid()
    # Assert
    assert "flowchart" in out.lower() or "graph" in out.lower()


@pytest.fixture(scope="module")
def svg_renderings(tmp_path_factory):
    # Django tests configure a host in the pytest process at collection time.
    # Exercise the standalone entry point in a fresh Python process.
    script = r"""
import subprocess
import sys

from figrecipe._diagram import GraphDiagram, get_available_backends
from scitex_stats.auto._decision_tree import render_flowchart_svg

backends = get_available_backends()
if not any(backends[name]["available"] for name in ("mermaid-cli", "graphviz")):
    print("FigRecipe needs a local Mermaid CLI or Graphviz backend", file=sys.stderr)
    sys.exit(77)

# An installed Mermaid CLI can still be missing its Chromium runtime.
probe = GraphDiagram(type="decision", title="Renderer check")
probe.add_node("a", "Start")
probe.add_node("b", "End")
probe.add_edge("a", "b")
try:
    probe.render(sys.argv[1], format="svg")
except subprocess.CalledProcessError as error:
    print(error.stderr.decode(errors="replace"), file=sys.stderr)
    sys.exit(77)

print(render_flowchart_svg(), render_flowchart_svg(sys.argv[2]), sep="\0", end="")
"""
    directory = tmp_path_factory.mktemp("decision-tree-svg")
    target = directory / "tree.svg"
    result = subprocess.run(
        [sys.executable, "-c", script, str(directory / "probe.svg"), str(target)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode == 77:
        pytest.skip(result.stderr.strip())
    assert result.returncode == 0, result.stderr
    without_path, with_path = result.stdout.split("\0")
    return without_path, with_path, target


def test_render_flowchart_svg_returns_svg_string_str_strip(svg_renderings):
    # Arrange
    # Act
    out, _, _ = svg_renderings
    # Assert
    assert isinstance(out, str) and out.strip()


def test_render_flowchart_svg_returns_svg_string_lower(svg_renderings):
    # Arrange
    # Act
    out, _, _ = svg_renderings
    # Assert
    assert "<svg" in out.lower()


def test_render_flowchart_svg_writes_to_output_path_is_file_target(svg_renderings):
    # Arrange
    # Act
    _, _, target = svg_renderings
    # Assert
    assert target.is_file()


def test_render_flowchart_svg_writes_to_output_path_on_disk(svg_renderings):
    # Arrange
    _, out, target = svg_renderings
    # Act
    on_disk = target.read_text(encoding="utf-8")
    # Assert
    assert out == on_disk


def test_render_flowchart_svg_writes_to_output_path_lower_on_disk(svg_renderings):
    # Arrange
    _, _, target = svg_renderings
    # Act
    on_disk = target.read_text(encoding="utf-8")
    # Assert
    assert "<svg" in on_disk.lower()
