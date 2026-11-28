from ntoscout.lexer import lex


def test_comments_and_strings_are_not_calls():
    lx = lex('/* epoll_wait(1) */ // eventfd(0)\nconst char *s = "timerfd_create(";\n')
    assert not [t for t in lx.tokens if t.called and t.ident in ("epoll_wait", "eventfd", "timerfd_create")]
    assert lx.strings[0].value == "timerfd_create("


def test_member_calls_are_marked():
    lx = lex("obj.clone(); p->sysinfo(); ns::sendfile(); clone(f);")
    calls = {(t.ident, t.member) for t in lx.tokens if t.called}
    assert ("clone", True) in calls and ("sysinfo", True) in calls and ("sendfile", True) in calls
    assert ("clone", False) in calls


def test_directive_continuation_and_line_numbers():
    lx = lex("#if defined(__linux__) && \\\n    !defined(X)\nint a;\n#endif\n")
    d = lx.directives
    assert d[0].name == "if" and "!defined(X)" in d[0].text and d[0].line == 1
    assert d[1].name == "endif" and d[1].line == 4


def test_raw_string_skipped():
    lx = lex('auto s = R"x(epoll_wait(1))x"; int y = eventfd(0, 0);')
    names = [t.ident for t in lx.tokens if t.called]
    assert "epoll_wait" not in names and "eventfd" in names
