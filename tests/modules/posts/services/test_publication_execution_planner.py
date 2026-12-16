"""Independent tests for publication execution planning."""

from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.services.publication_execution_planner import (
    PublicationExecutionPlan,
    PublicationExecutionPlanner,
)
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)
from socialflow.modules.posts.services.publisher_router import PublisherRouter


FB = PublishingDestination.FACEBOOK
IG = PublishingDestination.INSTAGRAM
WP = PublishingDestination.WORDPRESS


def make_account(destination):
    account = Mock(spec=Account)
    account.destination = destination
    return account


def make_plan(accounts, *, assisted=True, image_count=1):
    request = SimpleNamespace(
        accounts=tuple(accounts),
        post=SimpleNamespace(
            images=tuple(object() for _ in range(image_count)),
        ),
    )

    router = Mock(spec=PublisherRouter)

    snapshot = PublicationOperationSnapshot(
        publisher_router=router,
        facebook_assisted_instagram=assisted,
    )

    plan = PublicationExecutionPlanner.plan(
        request=request,
        operation_snapshot=snapshot,
    )

    assert router.mock_calls == []

    return plan


@pytest.mark.parametrize("destinations", [
    (),
    (FB,),
    (IG,),
    (WP,),
    (IG, FB),
    (WP, IG, FB),
])
def test_disabled_assistance_preserves_execution_order(destinations):
    accounts = tuple(map(make_account, destinations))

    plan = make_plan(accounts, assisted=False)

    assert plan.execution_accounts == accounts
    assert plan.assisted_publishing is False
    assert plan.facebook_account is None
    assert plan.dependency_error is None


@pytest.mark.parametrize("destinations", [
    (),
    (FB,),
    (WP,),
    (WP, FB),
    (FB, FB, WP),
])
def test_no_instagram_requires_no_dependency(destinations):
    accounts = tuple(map(make_account, destinations))

    plan = make_plan(accounts, image_count=0)

    assert plan.execution_accounts == accounts
    assert plan.assisted_publishing is False
    assert plan.facebook_account is None
    assert plan.dependency_error is None


@pytest.mark.parametrize("destinations", [
    (FB, IG),
    (IG, FB),
    (WP, IG, FB),
    (IG, WP, FB),
    (IG, FB, IG, WP),
    (WP, FB, IG, WP),
])
def test_facebook_executes_first_and_other_accounts_keep_order(
    destinations,
):
    accounts = tuple(map(make_account, destinations))

    facebook = next(
        account for account in accounts
        if account.destination is FB
    )

    plan = make_plan(accounts)

    assert plan.execution_accounts == (
        facebook,
        *(account for account in accounts if account is not facebook),
    )

    assert plan.assisted_publishing is True
    assert plan.facebook_account is facebook
    assert plan.dependency_error is None


@pytest.mark.parametrize("image_count", [0, 2, 3])
def test_invalid_image_count_is_recorded_without_reordering(image_count):
    accounts = (
        make_account(IG),
        make_account(WP),
        make_account(FB),
    )

    plan = make_plan(accounts, image_count=image_count)

    assert plan.execution_accounts == accounts
    assert plan.assisted_publishing is True
    assert plan.facebook_account is None
    assert isinstance(plan.dependency_error, ValueError)

    assert str(plan.dependency_error) == (
        "Facebook-assisted Instagram publishing "
        "requires exactly one image."
    )


@pytest.mark.parametrize("destinations", [
    (IG,),
    (WP, IG),
    (IG, IG, WP),
])
def test_missing_facebook_dependency_is_recorded(destinations):
    accounts = tuple(map(make_account, destinations))

    plan = make_plan(accounts)

    assert plan.execution_accounts == accounts
    assert plan.assisted_publishing is True
    assert plan.facebook_account is None
    assert isinstance(plan.dependency_error, ValueError)

    assert str(plan.dependency_error) == (
        "A Facebook account is required for "
        "Facebook-backed Instagram publishing."
    )


@pytest.mark.parametrize("destinations", [
    (FB, FB, IG),
    (IG, FB, WP, FB),
])
def test_ambiguous_facebook_dependency_is_recorded(destinations):
    accounts = tuple(map(make_account, destinations))

    plan = make_plan(accounts)

    assert plan.execution_accounts == accounts
    assert plan.assisted_publishing is True
    assert plan.facebook_account is None
    assert isinstance(plan.dependency_error, ValueError)

    assert str(plan.dependency_error) == (
        "Multiple Facebook accounts are selected. "
        "The Facebook publishing dependency is ambiguous."
    )


@pytest.mark.parametrize("destinations", [
    (IG,),
    (IG, FB, FB),
])
def test_image_validation_precedes_dependency_resolution(destinations):
    accounts = tuple(map(make_account, destinations))

    plan = make_plan(accounts, image_count=0)

    assert str(plan.dependency_error) == (
        "Facebook-assisted Instagram publishing "
        "requires exactly one image."
    )


@pytest.mark.parametrize("field,value", [
    ("execution_accounts", ()),
    ("assisted_publishing", False),
    ("facebook_account", None),
    ("dependency_error", ValueError("replacement")),
])
def test_execution_plan_fields_are_immutable(field, value):
    plan = make_plan((make_account(IG), make_account(FB)))

    assert isinstance(plan, PublicationExecutionPlan)

    with pytest.raises(FrozenInstanceError):
        setattr(plan, field, value)


def test_plan_preserves_original_account_instances():
    instagram = make_account(IG)
    facebook = make_account(FB)
    wordpress = make_account(WP)

    plan = make_plan((instagram, wordpress, facebook))

    assert plan.execution_accounts[0] is facebook
    assert plan.execution_accounts[1] is instagram
    assert plan.execution_accounts[2] is wordpress


def test_planning_operations_are_independent():
    instagram = make_account(IG)
    facebook = make_account(FB)

    failed_plan = make_plan((instagram,))
    successful_plan = make_plan((instagram, facebook))
    disabled_plan = make_plan((instagram,), assisted=False)

    assert failed_plan.dependency_error is not None
    assert successful_plan.dependency_error is None
    assert successful_plan.facebook_account is facebook
    assert disabled_plan.dependency_error is None
    assert disabled_plan.facebook_account is None

    assert failed_plan is not successful_plan
    assert successful_plan is not disabled_plan


def test_planning_does_not_modify_request_accounts():
    accounts = (
        make_account(IG),
        make_account(WP),
        make_account(FB),
    )

    request = SimpleNamespace(
        accounts=accounts,
        post=SimpleNamespace(images=(object(),)),
    )

    snapshot = PublicationOperationSnapshot(
        publisher_router=Mock(spec=PublisherRouter),
        facebook_assisted_instagram=True,
    )

    plan = PublicationExecutionPlanner.plan(request, snapshot)

    assert request.accounts is accounts
    assert plan.execution_accounts == (
        accounts[2],
        accounts[0],
        accounts[1],
    )
