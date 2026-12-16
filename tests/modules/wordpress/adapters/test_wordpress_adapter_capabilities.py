import inspect
from typing import get_type_hints

import pytest

from socialflow.modules.wordpress.adapters.wordpress_media_provider import (
    WordPressMediaProvider,
)
from socialflow.modules.wordpress.adapters.wordpress_post_retriever import (
    WordPressPostRetriever,
)
from socialflow.modules.wordpress.adapters.wordpress_post_updater import (
    WordPressPostUpdater,
)
from socialflow.modules.wordpress.adapters.wordpress_post_trasher import (
    WordPressPostTrasher,
)
from socialflow.modules.wordpress.adapters.wordpress_post_restorer import (
    WordPressPostRestorer,
)
from socialflow.modules.wordpress.api.wordpress_media_client import (
    WordPressMediaClient,
)
from socialflow.modules.wordpress.api.wordpress_post_client import (
    WordPressPostClient,
)
from socialflow.modules.wordpress.api.wordpress_post_read_client import (
    WordPressPostReadClient,
)
from socialflow.modules.wordpress.api.wordpress_post_write_client import (
    WordPressPostWriteClient,
)
from socialflow.modules.wordpress.api.wordpress_post_lifecycle_client import (
    WordPressPostLifecycleClient,
)
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import (
    UrllibWordPressPostClient,
)


ADAPTER_CONTRACTS = (
    (
        WordPressMediaProvider,
        WordPressMediaClient,
        {"list_media"},
    ),
    (
        WordPressPostRetriever,
        WordPressPostReadClient,
        {"list_recent_posts", "list_trashed_posts"},
    ),
    (
        WordPressPostUpdater,
        WordPressPostWriteClient,
        {"update_post"},
    ),
    (
        WordPressPostTrasher,
        WordPressPostLifecycleClient,
        {"trash_post"},
    ),
    (
        WordPressPostRestorer,
        WordPressPostLifecycleClient,
        {"restore_post"},
    ),
)


@pytest.fixture(
    params=ADAPTER_CONTRACTS,
    ids=[
        "media-provider",
        "post-retriever",
        "post-updater",
        "post-trasher",
        "post-restorer",
    ],
)
def adapter_contract(request):
    return request.param


def make_capability_client(contract):
    def operation(self, *args, **kwargs):
        raise AssertionError(
            "Construction must not execute client operations."
        )

    implementation = type(
        "CapabilityOnlyClient",
        (contract,),
        {
            name: operation
            for name in contract.__abstractmethods__
        },
    )

    return implementation()


def construct_adapter(adapter, client):
    from unittest.mock import Mock

    signature = inspect.signature(adapter)

    positional = []
    keywords = {}

    for name, parameter in signature.parameters.items():
        if parameter.kind in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        ):
            continue

        if name == "client":
            value = client
        elif parameter.default is not inspect.Parameter.empty:
            continue
        else:
            value = Mock(name=name)

        if parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
            positional.append(value)
        else:
            keywords[name] = value

    return adapter(*positional, **keywords)


def test_adapter_depends_on_narrow_contract(adapter_contract):
    adapter, contract, _ = adapter_contract

    annotations = get_type_hints(adapter.__init__)

    assert annotations["client"] is contract
    assert annotations["client"] is not WordPressPostClient


def test_adapter_remains_concrete(adapter_contract):
    adapter, _, _ = adapter_contract

    assert not inspect.isabstract(adapter)


def test_contract_covers_required_operations(adapter_contract):
    _, contract, operations = adapter_contract

    assert operations <= contract.__abstractmethods__


def test_contract_excludes_unrelated_operations(adapter_contract):
    _, contract, _ = adapter_contract

    assert contract.__abstractmethods__ < (
        WordPressPostClient.__abstractmethods__
    )

    unrelated = (
        WordPressPostClient.__abstractmethods__
        - contract.__abstractmethods__
    )

    for operation in unrelated:
        assert not hasattr(contract, operation)


def test_adapter_accepts_independent_capability_client(
    adapter_contract,
):
    adapter, contract, _ = adapter_contract

    client = make_capability_client(contract)

    assert isinstance(client, contract)
    assert not isinstance(client, WordPressPostClient)

    instance = construct_adapter(adapter, client)

    assert isinstance(instance, adapter)
    assert instance._client is client


def test_adapter_accepts_aggregate_client(adapter_contract):
    adapter, contract, _ = adapter_contract

    client = make_capability_client(WordPressPostClient)

    assert isinstance(client, contract)

    instance = construct_adapter(adapter, client)

    assert instance._client is client


def test_adapter_accepts_existing_urllib_client(adapter_contract):
    adapter, contract, _ = adapter_contract

    client = UrllibWordPressPostClient()

    assert isinstance(client, contract)

    instance = construct_adapter(adapter, client)

    assert instance._client is client


def test_independent_client_requires_only_its_capability(
    adapter_contract,
):
    _, contract, _ = adapter_contract

    client = make_capability_client(contract)

    unrelated = (
        WordPressPostClient.__abstractmethods__
        - contract.__abstractmethods__
    )

    assert not inspect.isabstract(type(client))

    for operation in unrelated:
        assert not hasattr(client, operation)


def test_all_adapters_can_share_one_aggregate_client():
    client = make_capability_client(WordPressPostClient)

    instances = [
        construct_adapter(adapter, client)
        for adapter, _, _ in ADAPTER_CONTRACTS
    ]

    assert len(instances) == 5

    assert all(
        instance._client is client
        for instance in instances
    )


def test_lifecycle_adapters_can_share_independent_client():
    client = make_capability_client(
        WordPressPostLifecycleClient
    )

    trasher = construct_adapter(
        WordPressPostTrasher,
        client,
    )

    restorer = construct_adapter(
        WordPressPostRestorer,
        client,
    )

    assert trasher._client is client
    assert restorer._client is client

    assert not isinstance(client, WordPressPostClient)
