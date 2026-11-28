from ntoscout.lexer import lex
from ntoscout.pp import analyze, evaluate


def test_os_macros_per_platform():
    assert evaluate("defined(__linux__)", "linux")[0] is True
    assert evaluate("defined(__linux__)", "qnx")[0] is False
    assert evaluate("defined(__QNX__) && __QNX__ >= 800", "qnx")[0] is True
    assert evaluate("__QNX__ < 800", "qnx")[0] is False
    assert evaluate("defined(__unix__)", "qnx")[0] is True


def test_unknown_feature_macros_stay_unknown():
    assert evaluate("defined(HAVE_EPOLL)", "qnx")[0] is None
    assert evaluate("defined(HAVE_EPOLL) || defined(__QNX__)", "qnx")[0] is True
    assert evaluate("defined(HAVE_EPOLL) && defined(__linux__)", "qnx")[0] is False
    assert evaluate("defined(HAVE_EPOLL) && defined(__linux__)", "linux")[0] is None


def test_linuxish_project_macros():
    assert evaluate("defined(AZIOT_LINUX)", "linux")[0] is True
    assert evaluate("defined(AZIOT_LINUX)", "qnx")[0] is False
    assert evaluate("defined(NO_LINUX_FEATURES)", "qnx")[0] is None


def test_has_include_and_function_macros_are_unknown():
    assert evaluate("__has_include(<sys/epoll.h>)", "qnx")[0] is None
    assert evaluate("SOME_VERSION_CHECK(2, 3)", "qnx")[0] is None


def test_active_lines_and_groups():
    src = "\n".join([
        "#if defined(__linux__)",   # 1
        "int a;",                    # 2
        "#elif defined(__APPLE__)", # 3
        "int b;",                    # 4
        "#else",                     # 5
        "int c;",                    # 6
        "#endif",                    # 7
        "int d;",                    # 8
    ])
    lx = lex(src)
    groups, active = analyze(lx.directives, lx.n_lines)
    assert active["linux"][2] is True and active["qnx"][2] is False
    assert active["qnx"][6] is True and active["linux"][6] is False
    assert active["qnx"][8] is True and active["linux"][8] is True
    g = groups[0]
    assert g.taken("linux") == 0 and g.taken("qnx") == 2


def test_nested_dead_region():
    src = "#ifdef _WIN32\n#ifdef __QNX__\nx\n#endif\n#endif\ny\n"
    lx = lex(src)
    _, active = analyze(lx.directives, lx.n_lines)
    assert active["qnx"][3] is False and active["qnx"][6] is True
