import json
import os

from ntoscout.scanner import scan
from ntoscout import report as RP
from ntoscout.scaffold import scaffold

HERE = os.path.dirname(__file__)
EX = os.path.join(HERE, "..", "examples", "telemetry_gw")


def _write(tmp_path, name, body):
    p = tmp_path / name
    p.write_text(body)
    return str(tmp_path)


def rules_of(rep):
    return {f.rule for f in rep.findings}


def test_example_finds_every_planted_problem():
    rep = scan(EX)
    want = {"QNX001", "QNX002", "QNX003", "QNX004", "QNX005", "QNX006", "QNX009", "QNX030", "QNX031", "QNX032",
            "QNX040", "QNX050", "QNX060"}
    assert want <= rules_of(rep)
    assert rep.link_plan["socket"]["in_build_files"] is False
    assert "regcomp" in rep.link_plan["regex"]["symbols"]


def test_code_dead_on_qnx_is_not_an_error(tmp_path):
    root = _write(tmp_path, "a.c", "#ifdef __linux__\n#include <sys/epoll.h>\nvoid f(){ epoll_wait(0,0,0,0); }\n#elif defined(__QNX__)\nvoid f(){}\n#endif\n")
    rep = scan(root)
    assert not [f for f in rep.findings if f.severity == "error"]


def test_feature_guard_downgrades_to_warning(tmp_path):
    root = _write(tmp_path, "a.c", "#ifdef HAVE_EVENTFD\nint g(){ return eventfd(0,0); }\n#endif\n")
    rep = scan(root)
    f = [f for f in rep.findings if f.rule == "QNX002"]
    assert f and f[0].severity == "warning"


def test_project_shim_is_respected(tmp_path):
    root = _write(tmp_path, "shim.c", "int eventfd(unsigned v, int fl) {\n return -1;\n}\nint main(){ return eventfd(0,0); }\n")
    rep = scan(root)
    assert "QNX002" not in rules_of(rep)


def test_qnx_documented_functions_are_not_flagged(tmp_path):
    # pthread_setname_np, posix_spawn and inotify exist on QNX 8.0 (inotify needs -lfsnotify)
    root = _write(tmp_path, "a.c", "void f(){ pthread_setname_np(0,\"x\"); posix_spawn(0,0,0,0,0,0); inotify_init(); }\n")
    rep = scan(root)
    assert not [f for f in rep.findings if f.severity == "error"]
    assert rep.link_plan["fsnotify"]["symbols"] == ["inotify_init"]


def test_divergent_ifdef_and_error_branch(tmp_path):
    root = _write(tmp_path, "a.c", "#if defined(__linux__)\nint x=1;\n#elif defined(_WIN32)\nint x=2;\n#else\n#error unsupported\n#endif\n")
    rep = scan(root)
    assert "QNX051" in rules_of(rep)


def test_already_ported_branch_is_quiet(tmp_path):
    root = _write(tmp_path, "a.c", "#if defined(__linux__) || defined(__QNX__)\nint x=1;\n#endif\n")
    rep = scan(root)
    assert "QNX050" not in rules_of(rep)


def test_freebsd_reference_branch(tmp_path):
    root = _write(tmp_path, "a.c", "#if defined(__FreeBSD__) || defined(__APPLE__)\nint opt=1;\n#else\nint opt=2;\n#endif\n")
    rep = scan(root)
    assert "QNX053" in rules_of(rep)


def test_outputs(tmp_path):
    rep = scan(EX)
    sar = json.loads(RP.sarif(rep))
    assert sar["version"] == "2.1.0" and sar["runs"][0]["results"]
    assert json.loads(RP.as_json(rep))["counts"]["error"] >= 10
    assert "| sev |" in RP.markdown(rep)
    assert "link plan" in RP.summary(rep)


def test_scaffold(tmp_path):
    import shutil
    proj = tmp_path / "telemetry_gw"
    shutil.copytree(EX, proj)
    rep = scan(str(proj))
    files = scaffold(str(proj), rep)
    names = {os.path.relpath(f, proj) for f in files}
    assert {"qnx/Makefile", "qnx/common.mk", "qnx/nto-aarch64-le/Makefile", "qnx/qnx800.toolchain.cmake"} <= names
    mk = (proj / "qnx" / "common.mk").read_text()
    assert "-lsocket" in mk and "-lregex" in mk
    tc = (proj / "qnx" / "qnx800.toolchain.cmake").read_text()
    assert "CMAKE_SYSTEM_NAME QNX" in tc and "qcc" in tc


def test_ported_example_is_clean():
    rep = scan(os.path.join(HERE, "..", "examples", "telemetry_gw_qnx"))
    assert rep.counts() == {"error": 0, "warning": 0, "info": 0}
    assert all(v["in_build_files"] for v in rep.link_plan.values())


def test_inline_suppression(tmp_path):
    root = _write(tmp_path, "a.c", "void f(){\n  eventfd(0,0); // ntoscout:ignore QNX002\n  eventfd(0,0);\n}\n")
    rep = scan(root)
    assert [f.line for f in rep.findings if f.rule == "QNX002"] == [3]


def test_qnx7_migration_mode(tmp_path):
    root = _write(tmp_path, "a.c", "#ifdef __QNX__\n#include <sys/neutrino.h>\n#endif\n")
    assert "QNX052" not in rules_of(scan(root))
    assert "QNX052" in rules_of(scan(root, qnx7_migration=True))
