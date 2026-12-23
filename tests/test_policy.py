from demo.run import policy


def test_arms_differ_only_in_the_middleware_block():
    guarded, plain = policy(True).splitlines(), policy(False).splitlines()
    start, end = guarded.index("network_middlewares:"), guarded.index("network_policies:")
    assert plain == guarded[:start] + guarded[end:]
