from time import perf_counter

passed = set()
started = {}


def pytest_runtest_logstart(nodeid, location):
    started[nodeid] = perf_counter()


def pytest_runtest_logreport(report):
    if report.when == "call" and report.passed:
        passed.add(report.nodeid.split("::")[-1])
    if report.when == "teardown":
        print(
            f"  {perf_counter()-started[report.nodeid]:.3f}s including setup/teardown"
        )


def pytest_sessionfinish(session, exitstatus):
    missing = {f"test_A{i}" for i in range(1, 8)} - passed
    if missing:
        print("Missing or unsuccessful:", sorted(missing))
        session.exitstatus = 1
