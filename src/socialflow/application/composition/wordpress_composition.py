"""Composition of WordPress taxonomy and remote services."""

from dataclasses import dataclass

from socialflow.application.credentials.revision_tracking_credential_store import RevisionTrackingCredentialStore
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.create_tag import CreateTag
from socialflow.modules.posts.services.list_remote_categories import ListRemoteCategories
from socialflow.modules.posts.services.list_remote_media import ListRemoteMedia
from socialflow.modules.posts.services.list_remote_posts import ListRemotePosts
from socialflow.modules.posts.services.list_remote_tags import ListRemoteTags
from socialflow.modules.posts.services.list_tags import ListTags
from socialflow.modules.posts.services.list_trashed_remote_posts import ListTrashedRemotePosts
from socialflow.modules.posts.services.null_tag_provider import NullTagProvider
from socialflow.modules.posts.services.restore_remote_post import RestoreRemotePost
from socialflow.modules.posts.services.routing_tag_provider import RoutingTagProvider
from socialflow.modules.posts.services.trash_remote_post import TrashRemotePost
from socialflow.modules.posts.services.update_remote_post import UpdateRemotePost
from socialflow.modules.wordpress.adapters.wordpress_category_provider import WordPressCategoryProvider
from socialflow.modules.wordpress.adapters.wordpress_media_provider import WordPressMediaProvider
from socialflow.modules.wordpress.adapters.wordpress_post_provider import WordPressPostProvider
from socialflow.modules.wordpress.adapters.wordpress_post_restorer import WordPressPostRestorer
from socialflow.modules.wordpress.adapters.wordpress_post_retriever import WordPressPostRetriever
from socialflow.modules.wordpress.adapters.wordpress_post_trasher import WordPressPostTrasher
from socialflow.modules.wordpress.adapters.wordpress_post_updater import WordPressPostUpdater
from socialflow.modules.wordpress.adapters.wordpress_tag_creation_service import WordPressTagCreationService
from socialflow.modules.wordpress.adapters.wordpress_tag_provider import WordPressTagProvider
from socialflow.modules.wordpress.api.urllib_wordpress_category_client import UrllibWordPressCategoryClient
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import UrllibWordPressPostClient
from socialflow.modules.wordpress.api.urllib_wordpress_tag_client import UrllibWordPressTagClient
from socialflow.modules.wordpress.mappers.wordpress_post_parser import WordPressPostParser


@dataclass(frozen=True, slots=True)
class WordPressTaxonomyComposition:
    """Constructed WordPress dependencies."""

    wordpress_tag_client: UrllibWordPressTagClient
    wordpress_tag_creation_service: WordPressTagCreationService
    list_tags: ListTags
    create_tag: CreateTag
    list_remote_tags: ListRemoteTags
    wordpress_category_provider: WordPressCategoryProvider
    list_remote_categories: ListRemoteCategories


def build_wordpress_taxonomy_composition(
    credential_store: RevisionTrackingCredentialStore,
) -> WordPressTaxonomyComposition:
    """Construct shared WordPress services."""
    # Tag services.
    wordpress_tag_client = UrllibWordPressTagClient()

    wordpress_tag_creation_service = WordPressTagCreationService(
        tag_client=wordpress_tag_client,
        credential_store=credential_store,
    )

    wordpress_tag_provider = WordPressTagProvider(
        tag_client=wordpress_tag_client,
        credential_store=credential_store,
    )

    tag_provider = RoutingTagProvider(
        providers={
            PublishingDestination.WORDPRESS: wordpress_tag_provider,
        },
        fallback=NullTagProvider(),
    )

    list_tags = ListTags(tag_provider)
    create_tag = CreateTag(tag_provider)
    list_remote_tags = ListRemoteTags(wordpress_tag_provider)

    wordpress_category_client = UrllibWordPressCategoryClient()
    wordpress_category_provider = WordPressCategoryProvider(
        category_client=wordpress_category_client,
        credential_store=credential_store,
    )
    list_remote_categories = ListRemoteCategories(
        wordpress_category_provider
    )

    return WordPressTaxonomyComposition(
        wordpress_tag_client=wordpress_tag_client,
        wordpress_tag_creation_service=wordpress_tag_creation_service,
        list_tags=list_tags,
        create_tag=create_tag,
        list_remote_tags=list_remote_tags,
        wordpress_category_provider=wordpress_category_provider,
        list_remote_categories=list_remote_categories,
    )


@dataclass(frozen=True, slots=True)
class WordPressRemoteComposition:
    """Constructed WordPress dependencies."""

    wordpress_post_client: UrllibWordPressPostClient
    list_remote_posts: ListRemotePosts
    list_trashed_remote_posts: ListTrashedRemotePosts
    list_remote_media: ListRemoteMedia
    update_remote_post: UpdateRemotePost
    trash_remote_post: TrashRemotePost
    restore_remote_post: RestoreRemotePost


def build_wordpress_remote_composition(
    credential_store: RevisionTrackingCredentialStore,
) -> WordPressRemoteComposition:
    """Construct shared WordPress services."""
    wordpress_post_client = UrllibWordPressPostClient()

    wordpress_post_retriever = WordPressPostRetriever(
        client=wordpress_post_client,
        parser=WordPressPostParser(),
    )

    wordpress_post_provider = WordPressPostProvider(
        retriever=wordpress_post_retriever,
        credential_store=credential_store,
    )

    list_remote_posts = ListRemotePosts(
        provider=wordpress_post_provider,
    )

    list_trashed_remote_posts = ListTrashedRemotePosts(
        provider=wordpress_post_provider,
    )
    wordpress_media_provider = WordPressMediaProvider(
        client=wordpress_post_client,
        credential_store=credential_store,
    )

    list_remote_media = ListRemoteMedia(
        provider=wordpress_media_provider,
    )
    wordpress_post_updater = WordPressPostUpdater(
        client=wordpress_post_client,
        credential_store=credential_store,
    )

    update_remote_post = UpdateRemotePost(
        updater=wordpress_post_updater,
    )

    wordpress_post_trasher = WordPressPostTrasher(
        client=wordpress_post_client,
        credential_store=credential_store,
    )

    trash_remote_post = TrashRemotePost(
        trasher=wordpress_post_trasher,
    )

    wordpress_post_restorer = WordPressPostRestorer(
        client=wordpress_post_client,
        credential_store=credential_store,
    )

    restore_remote_post = RestoreRemotePost(
        restorer=wordpress_post_restorer,
    )

    return WordPressRemoteComposition(
        wordpress_post_client=wordpress_post_client,
        list_remote_posts=list_remote_posts,
        list_trashed_remote_posts=list_trashed_remote_posts,
        list_remote_media=list_remote_media,
        update_remote_post=update_remote_post,
        trash_remote_post=trash_remote_post,
        restore_remote_post=restore_remote_post,
    )
