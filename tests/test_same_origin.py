import pickle

import pytest

from yarl import URL, Mode
from yarl._parse import DEFAULT_PORTS, origin_identity

SAME_ORIGIN_CASES = [
    ("http://api", "http://api", True),
    ("http://api:80", "http://api", True),
    ("http://api", "http://api:80", True),
    ("http://api:80", "http://api:80", True),
    ("https://api:443", "https://api", True),
    ("https://api", "https://api:443", True),
    ("ws://api:80", "ws://api", True),
    ("ws://api", "ws://api:80", True),
    ("wss://api:443", "wss://api", True),
    ("wss://api", "wss://api:443", True),
    ("ftp://files:21", "ftp://files", True),
    ("http://api.example.", "http://api.example", True),
    ("http://api.example.:80", "http://api.example", True),
    ("http://[::1]:80", "http://[::1]", True),
    ("http://[::1]", "http://[::1]:80", True),
    ("http://api:8080", "http://api:8080", True),
    ("http://api:8080", "http://api:9090", False),
    ("http://api:8080", "http://api", False),
    ("http://api:80", "http://api:8080", False),
    ("http://api", "https://api", False),
    ("http://api", "ws://api", False),
    ("https://api", "wss://api", False),
    ("ws://api", "wss://api", False),
    ("ftp://files:21", "ftp://files:22", False),
    ("http://a.example", "http://b.example", False),
    ("http://a.example:80", "http://b.example:80", False),
]


@pytest.mark.parametrize(("first", "second", "expected"), SAME_ORIGIN_CASES)
def test_is_same_origin(first: str, second: str, expected: bool) -> None:
    assert URL(first).is_same_origin(URL(second)) is expected


@pytest.mark.parametrize(("first", "second", "expected"), SAME_ORIGIN_CASES)
def test_is_same_origin_is_symmetric(first: str, second: str, expected: bool) -> None:
    assert URL(second).is_same_origin(URL(first)) is expected


def test_is_same_origin_is_reflexive() -> None:
    url = URL("http://api.example:8080/path")
    assert url.is_same_origin(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://user:pass@api:80/path?query=1#fragment",
        "http://api:80/other/path",
        "http://api:80?query",
        "http://api:80#fragment",
        "http://user@api:80",
    ],
)
def test_same_origin_ignores_userinfo_path_query_fragment(url: str) -> None:
    assert URL(url).is_same_origin(URL("http://api"))


def test_is_same_origin_across_modes() -> None:
    whatwg = URL("http://api:80")
    rfc = URL("http://api", mode=Mode.RFC)
    assert whatwg.is_same_origin(rfc)
    assert URL("http://api:80", mode="rfc").is_same_origin(
        URL("http://api", mode="rfc")
    )


def test_ipvfuture_origin_identity_in_rfc_mode() -> None:
    url = URL("http://[v1.x]:8080/path", mode=Mode.RFC)
    assert url.is_same_origin(URL("http://[v1.x]:8080", mode=Mode.RFC))
    assert str(url.origin()) == "http://[v1.x]:8080"


def test_is_same_origin_rejects_non_url() -> None:
    with pytest.raises(TypeError, match="yarl.URL"):
        URL("http://api").is_same_origin("http://api")  # type: ignore[arg-type]


@pytest.mark.parametrize(("first", "second", "expected"), SAME_ORIGIN_CASES)
def test_origin_shares_the_identity(first: str, second: str, expected: bool) -> None:
    first_origin = URL(first).origin()
    second_origin = URL(second).origin()
    assert (first_origin == second_origin) is expected
    assert (hash(first_origin) == hash(second_origin)) is expected
    assert first_origin.is_same_origin(second_origin) is expected


def test_origin_normalizes_explicit_default_port() -> None:
    assert str(URL("http://api:80").origin()) == "http://api"
    assert URL("http://api:80").origin() == URL("http://api")
    default_port_url = URL("http://api:80")
    assert default_port_url.origin() == URL("http://api").origin()
    assert default_port_url.origin() is default_port_url._origin


def test_origin_is_a_stable_connection_pool_key() -> None:
    urls = [
        URL("http://api:80"),
        URL("http://api"),
        URL("http://api:8080"),
        URL("https://api:443"),
        URL("https://api"),
        URL("ws://api:80"),
    ]
    buckets: dict[URL, int] = {}
    for url in urls:
        origin = url.origin()
        buckets[origin] = buckets.get(origin, 0) + 1

    assert len(buckets) == 4
    assert buckets[URL("http://api")] == 2
    assert buckets[URL("http://api:8080")] == 1
    assert buckets[URL("https://api")] == 2
    assert buckets[URL("ws://api")] == 1


def test_origin_identity_is_cached() -> None:
    url = URL("http://identity-cache-check.example:8080")
    assert "_origin_identity" not in url._cache
    identity = url._origin_identity
    assert url._cache["_origin_identity"] is identity
    assert url._origin_identity is identity
    assert identity == ("http", "identity-cache-check.example", 8080)
    assert url.is_same_origin(URL("http://identity-cache-check.example:8080"))


def test_origin_identity_helper_table_covers_ws_wss() -> None:
    assert DEFAULT_PORTS["http"] == 80
    assert DEFAULT_PORTS["https"] == 443
    assert DEFAULT_PORTS["ws"] == DEFAULT_PORTS["http"]
    assert DEFAULT_PORTS["wss"] == DEFAULT_PORTS["https"]
    assert origin_identity("ws", "api", 80) == ("ws", "api", None)
    assert origin_identity("wss", "api", 443) == ("wss", "api", None)
    assert origin_identity("http", "api", None) == ("http", "api", None)
    assert origin_identity("custom", "host", 1234) == ("custom", "host", 1234)
    assert origin_identity("custom", "host", None) == ("custom", "host", None)
    assert origin_identity("http", None, None) == ("http", None, None)


def test_pickle_roundtrip_keeps_same_origin() -> None:
    url = URL("http://api:8080")
    assert url.is_same_origin(URL("http://api:8080"))
    restored = pickle.loads(pickle.dumps(url))
    assert restored == url
    assert restored.is_same_origin(URL("http://api:8080"))


def test_pickle_carries_warmed_origin_identity() -> None:
    url = URL("http://api.example:80")
    assert url.is_same_origin(URL("http://api.example"))
    state = url.__getstate__()
    assert len(state) == 5
    assert state[3] is None
    assert state[4] == ("http", "api.example", None)

    restored = pickle.loads(pickle.dumps(url))
    assert restored._cache["_origin_identity"] == ("http", "api.example", None)
    assert restored.is_same_origin(URL("http://api.example"))


def test_pickle_carries_identity_with_join_path() -> None:
    url = URL("http:example.com/")
    assert url._cache["_join_path"] == "example.com/"
    assert url.is_same_origin(URL("http://example.com"))
    state = url.__getstate__()
    assert len(state) == 5
    assert state[3] == "example.com/"
    assert state[4] == ("http", "example.com", None)

    restored = pickle.loads(pickle.dumps(url))
    assert restored._cache["_join_path"] == "example.com/"
    assert restored._cache["_origin_identity"] == ("http", "example.com", None)
    assert str(URL("http://h/foo/bar").join(restored)) == "http://h/foo/example.com/"


def test_pickle_without_warmed_identity_keeps_plain_state() -> None:
    url = URL("http://example.com/path?q=1#frag")
    assert len(url.__getstate__()) == 3
    restored = pickle.loads(pickle.dumps(url))
    assert restored._cache == {}
    assert restored.is_same_origin(URL("http://example.com/path"))


def test_with_operations_keep_origin_identity() -> None:
    url = URL("http://api:8080/path")
    assert url.with_path("/other").is_same_origin(URL("http://api:8080"))
    assert url.with_query("a=1").is_same_origin(URL("http://api:8080"))
    assert url.with_fragment("f").is_same_origin(URL("http://api:8080"))
    assert url.with_user("user").is_same_origin(URL("http://api:8080"))
    assert url.with_port(80).is_same_origin(URL("http://api:80"))
    assert URL("http://api:8080").with_port(80).is_same_origin(URL("http://api"))
