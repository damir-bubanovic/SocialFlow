import inspect
from abc import ABC
from pathlib import Path

import pytest

from socialflow.modules.wordpress.api.wordpress_media_client import (
    WordPressMediaClient,
)
from socialflow.modules.wordpress.api.wordpress_post_client import (
    WordPressPostClient,
)
from socialflow.modules.wordpress.api.wordpress_post_lifecycle_client import (
    WordPressPostLifecycleClient,
)
from socialflow.modules.wordpress.api.wordpress_post_read_client import (
    WordPressPostReadClient,
)
from socialflow.modules.wordpress.api.wordpress_post_write_client import (
    WordPressPostWriteClient,
)
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import (
    UrllibWordPressPostClient,
)
from socialflow.modules.wordpress.models.wordpress_media import (
    WordPressMedia,
)


CAPABILITIES = (
    (
        WordPressPostReadClient,
        ("list_recent_posts", "list_trashed_posts"),
    ),
    (
        WordPressPostWriteClient,
        ("create_post", "update_post"),
    ),
    (
        WordPressPostLifecycleClient,
        ("trash_post", "restore_post"),
    ),
    (
        WordPressMediaClient,
        ("list_media", "upload_media", "delete_media"),
    ),
)

ALL_METHODS = tuple(
    name
    for _, names in CAPABILITIES
    for name in names
)

REQUIRED_PARAMETERS = (
    "self",
    "site_url",
    "username",
    "application_password",
)

METHOD_CONTRACTS = (
    (
        WordPressPostReadClient,
        "list_recent_posts",
        (("limit", int, 5),),
        list[dict],
    ),
    (
        WordPressPostReadClient,
        "list_trashed_posts",
        (("limit", int, 50),),
        list[dict],
    ),
    (
        WordPressPostWriteClient,
        "create_post",
        (
            ("content", str, inspect.Parameter.empty),
            ("tags", tuple[int, ...], ()),
            ("title", str, ""),
            ("categories", tuple[int, ...], ()),
        ),
        int,
    ),
    (
        WordPressPostWriteClient,
        "update_post",
        (
            ("post_id", int, inspect.Parameter.empty),
            ("content", str, inspect.Parameter.empty),
            ("tags", tuple[int, ...] | None, None),
            ("featured_media_id", int | None, None),
            ("status", str | None, None),
            ("excerpt", str | None, None),
            ("title", str | None, None),
            ("categories", tuple[int, ...] | None, None),
        ),
        int,
    ),
    (
        WordPressPostLifecycleClient,
        "trash_post",
        (("post_id", int, inspect.Parameter.empty),),
        int,
    ),
    (
        WordPressPostLifecycleClient,
        "restore_post",
        (("post_id", int, inspect.Parameter.empty),),
        int,
    ),
    (
        WordPressMediaClient,
        "list_media",
        (("limit", int, 50),),
        list[dict],
    ),
    (
        WordPressMediaClient,
        "upload_media",
        (("image_path", Path, inspect.Parameter.empty),),
        WordPressMedia,
    ),
    (
        WordPressMediaClient,
        "delete_media",
        (("media_id", int, inspect.Parameter.empty),),
        None,
    ),
)


@pytest.fixture(
    params=CAPABILITIES,
    ids=[
        "post-read",
        "post-write",
        "post-lifecycle",
        "media",
    ],
)
def capability(request):
    return request.param


def make_implementation(contract, names):
    def operation(self, *args, **kwargs):
        return args, kwargs

    return type(
        "SyntheticWordPressClient",
        (contract,),
        {
            name: operation
            for name in names
        },
    )


def test_capability_is_abstract(capability):
    contract, names = capability

    assert issubclass(contract, ABC)
    assert inspect.isabstract(contract)
    assert contract.__abstractmethods__ == set(names)


def test_capability_cannot_be_instantiated(capability):
    contract, _ = capability

    with pytest.raises(TypeError):
        contract()


def test_capability_owns_only_its_operations(capability):
    contract, names = capability

    public_methods = {
        name
        for name, value in inspect.getmembers(
            contract,
            inspect.isfunction,
        )
        if not name.startswith("_")
    }

    assert public_methods == set(names)

    for name in ALL_METHODS:
        assert hasattr(contract, name) == (name in names)


def test_capability_can_be_implemented_independently(capability):
    contract, names = capability

    implementation = make_implementation(
        contract,
        names,
    )

    assert not inspect.isabstract(implementation)

    client = implementation()

    assert isinstance(client, contract)
    assert not isinstance(client, WordPressPostClient)

    for other_contract, _ in CAPABILITIES:
        assert isinstance(
            client,
            other_contract,
        ) == (other_contract is contract)


def test_capability_rejects_incomplete_implementations(capability):
    contract, names = capability

    for missing in names:
        implementation = make_implementation(
            contract,
            (
                name
                for name in names
                if name != missing
            ),
        )

        assert inspect.isabstract(implementation)
        assert implementation.__abstractmethods__ == {
            missing
        }

        with pytest.raises(TypeError):
            implementation()


def test_capability_operations_are_disjoint():
    assert len(ALL_METHODS) == 9
    assert len(set(ALL_METHODS)) == 9


def test_aggregate_retains_all_abstract_operations():
    assert issubclass(WordPressPostClient, ABC)
    assert inspect.isabstract(WordPressPostClient)

    assert WordPressPostClient.__abstractmethods__ == (
        set(ALL_METHODS)
    )


def test_aggregate_cannot_be_instantiated():
    with pytest.raises(TypeError):
        WordPressPostClient()


def test_aggregate_inherits_capability(capability):
    contract, names = capability

    assert issubclass(
        WordPressPostClient,
        contract,
    )

    for name in names:
        assert getattr(
            WordPressPostClient,
            name,
        ) is getattr(contract, name)


def test_complete_aggregate_implementation_is_concrete():
    implementation = make_implementation(
        WordPressPostClient,
        ALL_METHODS,
    )

    assert not inspect.isabstract(implementation)
    assert implementation.__abstractmethods__ == frozenset()

    client = implementation()

    assert isinstance(client, WordPressPostClient)

    for contract, _ in CAPABILITIES:
        assert isinstance(client, contract)


@pytest.mark.parametrize("missing", ALL_METHODS)
def test_aggregate_rejects_each_missing_operation(missing):
    implementation = make_implementation(
        WordPressPostClient,
        (
            name
            for name in ALL_METHODS
            if name != missing
        ),
    )

    assert inspect.isabstract(implementation)
    assert implementation.__abstractmethods__ == {
        missing
    }

    with pytest.raises(TypeError):
        implementation()


def test_existing_urllib_client_remains_concrete():
    assert issubclass(
        UrllibWordPressPostClient,
        WordPressPostClient,
    )

    assert not inspect.isabstract(
        UrllibWordPressPostClient
    )

    assert (
        UrllibWordPressPostClient.__abstractmethods__
        == frozenset()
    )

    client = UrllibWordPressPostClient()

    assert isinstance(client, WordPressPostClient)


def test_existing_urllib_client_supports_capability(capability):
    contract, names = capability

    client = UrllibWordPressPostClient()

    assert isinstance(client, contract)

    for name in names:
        assert callable(getattr(client, name))

        assert not getattr(
            getattr(client, name),
            "__isabstractmethod__",
            False,
        )


@pytest.mark.parametrize(
    "contract, name, extra_parameters, return_type",
    METHOD_CONTRACTS,
    ids=ALL_METHODS,
)
def test_original_method_signature_is_preserved(
    contract,
    name,
    extra_parameters,
    return_type,
):
    method = getattr(contract, name)
    signature = inspect.signature(method)

    assert tuple(signature.parameters) == (
        REQUIRED_PARAMETERS
        + tuple(
            parameter[0]
            for parameter in extra_parameters
        )
    )

    assert signature.return_annotation == return_type

    for parameter in signature.parameters.values():
        assert (
            parameter.kind
            is inspect.Parameter.POSITIONAL_OR_KEYWORD
        )

    self_parameter = signature.parameters["self"]

    assert self_parameter.annotation is inspect.Parameter.empty
    assert self_parameter.default is inspect.Parameter.empty

    for name in REQUIRED_PARAMETERS[1:]:
        parameter = signature.parameters[name]

        assert parameter.annotation is str
        assert parameter.default is inspect.Parameter.empty

    for name, annotation, default in extra_parameters:
        parameter = signature.parameters[name]

        assert parameter.annotation == annotation
        assert parameter.default == default


@pytest.mark.parametrize("name", ALL_METHODS)
def test_aggregate_and_concrete_signatures_match(name):
    abstract = getattr(WordPressPostClient, name)
    concrete = getattr(UrllibWordPressPostClient, name)

    assert inspect.signature(abstract) == (
        inspect.signature(concrete)
    )


@pytest.mark.parametrize("name", ALL_METHODS)
def test_aggregate_method_remains_abstract_and_documented(name):
    method = getattr(WordPressPostClient, name)

    assert method.__isabstractmethod__
    assert inspect.getdoc(method)


def test_capability_only_client_does_not_require_media_operations():
    implementation = make_implementation(
        WordPressPostReadClient,
        ("list_recent_posts", "list_trashed_posts"),
    )

    client = implementation()

    assert not hasattr(client, "upload_media")
    assert not hasattr(client, "delete_media")
    assert not hasattr(client, "create_post")
    assert not hasattr(client, "update_post")


def test_media_only_client_does_not_require_post_operations():
    implementation = make_implementation(
        WordPressMediaClient,
        ("list_media", "upload_media", "delete_media"),
    )

    client = implementation()

    assert not hasattr(client, "list_recent_posts")
    assert not hasattr(client, "list_trashed_posts")
    assert not hasattr(client, "create_post")
    assert not hasattr(client, "update_post")
    assert not hasattr(client, "trash_post")
    assert not hasattr(client, "restore_post")
