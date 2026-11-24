from studio.locks import LockTable


def test_acquire_release_and_expiry():
    t = [0.0]
    locks = LockTable(ttl=10, clock=lambda: t[0])
    assert locks.acquire("S/layer:3", "agent")
    assert not locks.acquire("S/layer:3", "person")
    assert locks.acquire("S/layer:3", "agent")            # re-entrant, refreshes
    assert locks.busy(["S/layer:3", "S/layer:4"], "person") == ["S/layer:3"]
    t[0] = 11
    assert locks.acquire("S/layer:3", "person")           # expired
    locks.release("S/layer:3", "agent")                    # not the holder: no effect
    assert locks.holder_of("S/layer:3") == "person"
    locks.release("S/layer:3", "person")
    assert locks.holder_of("S/layer:3") is None
