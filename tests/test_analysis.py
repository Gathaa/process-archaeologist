from process_archaeologist import analysis


def test_edges_count_direct_steps_and_measure_the_median_wait(conn, make_log):
    log = make_log(
        {
            "c1": [("A", None, 0), ("B", None, 2), ("C", None, 3)],
            "c2": [("A", None, 0), ("B", None, 6)],
        }
    )
    assert analysis.edges(conn, log) == [
        {"source": "A", "target": "B", "count": 2, "median_wait_hours": 4.0},
        {"source": "B", "target": "C", "count": 1, "median_wait_hours": 1.0},
    ]


def test_events_at_the_same_time_keep_file_order(conn, make_log):
    log = make_log({"c1": [("B", None, 0), ("A", None, 0)]})
    assert [(e["source"], e["target"]) for e in analysis.edges(conn, log)] == [("B", "A")]


def test_variants_are_ranked_and_the_total_survives_the_limit(conn, make_log):
    log = make_log(
        {
            "c1": [("A", None, 0), ("B", None, 1)],
            "c2": [("A", None, 0), ("B", None, 1)],
            "c3": [("A", None, 0)],
            "c4": [("B", None, 0)],
        }
    )
    [top] = analysis.variants(conn, log, limit=1)
    assert top == {"path": ["A", "B"], "cases": 2, "share": 0.5, "total_variants": 3}


def test_logs_do_not_leak_into_each_other(conn, make_log):
    first = make_log({"c1": [("A", None, 0)]})
    make_log({"c1": [("Z", None, 0)]})
    assert [a["activity"] for a in analysis.activities(conn, first)] == ["A"]
    assert analysis.summary(conn, first)["events"] == 1
