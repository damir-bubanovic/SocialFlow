from abc import ABC, abstractmethod
from pathlib import Path

from socialflow.modules.wordpress.models.wordpress_media import (
    WordPressMedia,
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

from socialflow.modules.wordpress.api.wordpress_media_client import (
    WordPressMediaClient,
)


class WordPressPostClient(
    WordPressPostReadClient,
    WordPressPostWriteClient,
    WordPressPostLifecycleClient,
    WordPressMediaClient,
):
    """Transport contract for WordPress posts and media."""
