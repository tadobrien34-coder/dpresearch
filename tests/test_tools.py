import json, subprocess, sys
import check_links, count_sources, validate_data
from conftest import ROOT


def test_internal_links_resolve():
    internal, _ = check_links.collect(ROOT)
    assert internal, "no internal links found"
    assert check_links.check_internal(ROOT, internal) == []


def test_broken_internal_link_fails(tmp_path):
    (tmp_path / "index.html").write_text('<a href="missing.html">x</a><a href="ok/">y</a>')
    (tmp_path / "ok").mkdir(); (tmp_path / "ok/index.html").write_text("ok")
    assert check_links.main(["--root", str(tmp_path)]) == 1


def test_count_sources_primary_share(tmp_path):
    p = tmp_path / "p.md"
    p.write_text(" ".join(f"[s](https://arxiv.org/abs/{i})" for i in range(30)) + " " + " ".join(f"https://news{i}.com/a" for i in range(15)))
    assert count_sources.main([str(p), "--tier", "WEEKLY", "--desk", "ai"]) == 0  # 45 >= 40, 67% primary
    p.write_text(" ".join(f"https://news{i}.com/a" for i in range(45)))
    assert count_sources.main([str(p), "--tier", "WEEKLY", "--desk", "ai"]) == 1


def test_data_validates():
    assert validate_data.main() == 0


def test_detector_core_node_tests():
    r = subprocess.run(["node", "--test", str(ROOT / "tests/detector_core.test.mjs")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
