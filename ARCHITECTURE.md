# SocialFlow --- Architecture

> **Current checkpoint — January 1, 2027 (Documentation 029):** WordPress publishing (including rich formatting), Facebook Page text/single-image/multiple-image publishing and Facebook-assisted single-image Instagram publishing are live verified in the developer's Linux Mint checkout. Missing Facebook publishing permission was resolved by renewing the authorized token; sanitized publishing diagnostics and styled, dismissible per-account publishing feedback are implemented. **9,817 offline tests passed in 48.56s.** Code commit 0d5e962 is synchronized with origin on refactor/code-maintainability; Documentation 029 is prepared and its commit/push is pending. The January 1 section at the end of this document is authoritative; older dated checkpoints and original planning sections are historical.

**Historical implementation checkpoint:** Section 42 records the earlier WordPress Categories, post lifecycle and asynchronous guards; earlier sections document historical evolution.


## 1. Purpose

This document describes the technical architecture of SocialFlow.

SocialFlow is a cross-platform desktop application for creating,
managing, publishing, and updating content across multiple online
platforms.

Initial integrations:

-   Facebook
-   Instagram
-   WordPress

Target operating systems:

-   Linux
-   Windows

Architecture changes should be reflected in this document when they are
implemented or formally agreed upon.

------------------------------------------------------------------------

## 2. Technology Stack

### Language

-   Python 3.12+

Python is the primary application language.

### Desktop Framework

-   PySide6
-   Qt 6

PySide6 provides the cross-platform desktop user interface.

### Persistence

Current implementation:

-   UTF-8 JSON account storage through `JsonAccountRepository`
-   Python standard-library `json` and `pathlib`

Planned broader relational storage:

-   SQLite
-   SQLAlchemy

Application code accesses persistence through repository contracts rather than
spreading storage-specific logic throughout the UI or application services.

### HTTP Communication

-   `urllib.request` with an HTTPS-only client (implemented for WordPress connection verification)
-   HTTPX (preferred for future integrations; not yet a project dependency)

External API communication should be performed through dedicated
integration services.

### Image Processing

-   Pillow (implemented project dependency)

Image processing validates source attachments, reads image metadata, applies
destination profiles, resizes/converts when required, and generates temporary
platform-compatible prepared images without modifying source files.

### Testing

-   pytest
-   pytest-qt

Both are installed as development dependencies and are used for the
current application foundation.

Testing is part of normal feature development.

------------------------------------------------------------------------

## 3. Architectural Principles

SocialFlow should follow these principles:

1.  Keep the user interface separate from business logic.
2.  Keep platform-specific API behavior isolated from the rest of the
    application.
3.  Keep database access separate from UI code.
4.  Do not place authentication credentials directly in source code.
5.  Avoid unnecessary dependencies.
6.  Prefer clear and maintainable code over unnecessary abstraction.
7.  Design platform integrations so one platform can fail without
    corrupting operations for other platforms.
8.  Make important behavior testable without requiring live API calls.
9.  Preserve user content when remote operations fail.
10. Treat external APIs as unreliable boundaries.
11. Keep platform-specific restrictions out of the common domain logic
    where practical.
12. Do not introduce functionality outside the agreed project scope.
13. Prefer small, focused modules and classes over large multi-purpose
    files.
14. Use meaningful names that communicate a component's responsibility.
15. Organize code in a predictable hierarchy so developers can quickly
    locate the correct place for a change.
16. Favor reusable components when behavior is genuinely shared.
17. Apply object-oriented design where it improves responsibility
    boundaries, reuse, testability, and navigation without introducing
    unnecessary abstraction.

------------------------------------------------------------------------

## 4. High-Level Architecture

SocialFlow will use a layered architecture.

``` text
┌─────────────────────────────────────────────┐
│                 User Interface              │
│                PySide6 / Qt 6               │
└──────────────────────┬──────────────────────┘
                       │
┌──────────────────────▼──────────────────────┐
│              Application Layer              │
│                                             │
│  Publishing / Posts / Accounts / Sync       │
└───────────────┬───────────────────┬─────────┘
                │                   │
        ┌───────▼────────┐   ┌──────▼─────────┐
        │ Platform Layer │   │ Persistence     │
        │                │   │ Layer           │
        │ Facebook       │   │                 │
        │ Instagram      │   │ SQLite          │
        │ WordPress      │   │ SQLAlchemy      │
        └───────┬────────┘   └────────────────┘
                │
        ┌───────▼────────┐
        │ External APIs  │
        └────────────────┘

Additional shared services:

- Image processing
- Language detection and identification
- Credential management
- Logging
- Error reporting
- Configuration
```

------------------------------------------------------------------------

## 5. Code Organization and Modularity

SocialFlow should have a predictable, hierarchical codebase inspired by
the navigability of well-structured application frameworks.

A developer should normally be able to determine where code belongs from
its responsibility.

Guidelines:

-   Prefer small, focused Python files.
-   Prefer classes and modules with one clear primary responsibility.
-   Split files when they begin coordinating unrelated responsibilities.
-   Use meaningful domain-oriented names for files, classes, methods,
    and directories.
-   Avoid generic dumping-ground modules such as `utils.py`,
    `helpers.py`, `misc.py`, or oversized `manager.py` files.
-   Shared behavior should live in reusable services or components
    rather than being duplicated.
-   Platform-specific behavior should remain close to its platform
    integration.
-   UI components should remain focused on presentation and interaction.
-   Business workflows should remain outside widgets.
-   Persistence behavior should remain outside UI and platform clients.
-   Do not create abstractions solely to increase the number of classes
    or layers.

There is no fixed maximum number of lines for a Python file. File size
should be treated as a design signal rather than an arbitrary rule. When
a file becomes difficult to navigate or contains multiple independent
responsibilities, it should be decomposed into meaningful components.

Object-oriented programming should be used deliberately. Classes are
appropriate for components with state, lifecycle, replaceable behavior,
or a clear domain/service responsibility. Simple stateless behavior does
not need to be forced into unnecessary class hierarchies.

The goal is a codebase with the kind of discoverability found in
structured frameworks such as Laravel, while remaining appropriate for a
Python/Qt desktop application.

------------------------------------------------------------------------

## 6. Presentation Layer

The presentation layer contains the PySide6 user interface.

Responsibilities include:

-   Application windows
-   Dialogs
-   Forms
-   Post editor
-   Image previews
-   Platform selection
-   Tag selection
-   Recent-post views
-   Settings
-   User-facing validation messages
-   Progress indicators
-   User-facing error messages

The UI should not directly communicate with Facebook, Instagram,
WordPress, SQLite, SMTP, or other infrastructure.

Instead, it should call application services.

This keeps the interface testable and prevents platform-specific logic
from becoming embedded in widgets.

------------------------------------------------------------------------

## 7. Application Layer

The application layer coordinates user actions and application
workflows.

Examples include:

-   Create a post.
-   Publish a post.
-   Publish to multiple destinations.
-   Retrieve recent posts.
-   Update an existing post.
-   Synchronize tags.
-   Synchronize remote content.
-   Process images before publishing.
-   Handle partial publishing failures.

The application layer should coordinate operations but should not
contain low-level HTTP, database, or GUI implementation details.

------------------------------------------------------------------------

## 8. Platform Integration Layer

Each external publishing platform must have its own integration
implementation.

Initial integrations:

``` text
Platform interface
       │
       ├── Facebook integration
       ├── Instagram integration
       └── WordPress integration
```

Application code should use a common interface where the platforms share
concepts.

Platform-specific differences must remain inside the relevant
integration where practical.

For example, SocialFlow must not assume that:

-   every platform supports identical tags;
-   every platform supports identical image formats;
-   every platform allows the same fields to be edited;
-   every platform uses the same authentication method;
-   every platform has the same publishing restrictions.

Platform capabilities should be represented explicitly rather than
hidden behind assumptions.

------------------------------------------------------------------------

## 9. Facebook Integration

Facebook communication will use supported Meta APIs.

The Facebook integration will eventually be responsible for supported
operations such as:

-   authentication;
-   page discovery;
-   post retrieval;
-   publishing;
-   updating supported content;
-   media handling;
-   authorization validation.

Exact functionality will be determined against the current Meta APIs
before implementation.

------------------------------------------------------------------------

## 10. Instagram Integration

Instagram communication will use supported Meta APIs.

The Instagram integration will eventually be responsible for supported
operations such as:

-   authentication;
-   account discovery;
-   content retrieval;
-   publishing;
-   updating supported content where permitted;
-   media handling;
-   authorization validation.

Exact functionality will be determined against the current Meta APIs
before implementation.

------------------------------------------------------------------------

## 11. WordPress Integration

WordPress uses the authenticated HTTPS REST API through separate, testable
connection-verification and publishing adapters.

`WordPressConnectionConfig` holds a normalized site URL and username on the
`Account` domain model. The OS-backed `KeyringCredentialStore` stores application
passwords under stable account-UUID-based keys. `SaveWordPressCredentials` and
`DeleteWordPressCredentials` manage credential lifecycle without writing secrets
to account JSON.

`WordPressConnectionVerifier` uses the `WordPressHttpClient` contract and
`UrllibWordPressHttpClient` to request `/wp-json/wp/v2/users/me`. The
`WordPressVerificationWorker` / `WordPressVerificationController` handle this
verification asynchronously, with safe deferred main-window shutdown.

**Publishing is implemented and connected to the UI composition root.**
`MainContent` configures `PublisherRouter.account_factories` so WordPress
accounts create `WordPressPublisher(account, credential_store, post_client)`.
`UrllibWordPressPostClient` implements `WordPressPostClient` using authenticated
HTTPS REST requests:

- `POST /wp-json/wp/v2/posts` creates a published text/HTML post and returns its HTTP status.
- `POST /wp-json/wp/v2/media` uploads prepared image bytes and returns validated `WordPressMedia(media_id, source_url)`.
- `DELETE /wp-json/wp/v2/media/{id}?force=true` permanently deletes media for best-effort upload rollback.

`WordPressPublisher` validates configuration, credentials, text, and prepared
image state. It resolves selected WordPress tags to remote numeric IDs, with missing-tag confirmation and creation coordinated by the Posts UI before publishing. For each
uploaded image, it HTML-escapes the returned URL and appends a Gutenberg
`wp:image` block to the post content. A successful post creation requires HTTP
201. An upload failure triggers reverse-order best-effort deletion of previously
uploaded media; deletion errors are logged, and the original upload exception
is re-raised. A post-creation failure does **not** delete successfully uploaded
media, so orphan media may require later cleanup.

The `urllib` clients use HTTPS certificate verification and disallow redirect
following with authorization credentials. Live publishing against a real
WordPress server has not yet been verified in live integration testing. Remote post retrieval, text and tag updates, WordPress tag listing/creation, and tag assignment during new-post publishing are implemented.

------------------------------------------------------------------------

## 12. Image Processing

Image manipulation will be handled independently from the platform
integrations.

The image service will be responsible for operations such as:

-   reading image metadata;
-   validating formats;
-   determining dimensions;
-   resizing;
-   converting formats;
-   compression;
-   generating destination-specific versions.

Original source images should not be modified unnecessarily.

A typical flow will be:

``` text
Original Image
      │
      ▼
Image Validation
      │
      ▼
Destination Requirements
      │
      ▼
Image Processing
      │
      ├── Facebook-compatible version
      ├── Instagram-compatible version
      └── WordPress-compatible version
```

Generated files should be treated as application runtime data rather
than source-controlled project files.

------------------------------------------------------------------------

## 13. Persistence Layer

Persistence is accessed through application-facing repository interfaces; UI
components do not read or write storage directly.

Two JSON-backed repositories are currently implemented.

`JsonAccountRepository` stores configured `Account` values in UTF-8
`accounts.json` and uses `AccountSerializer` to translate between domain objects
and storage data. It creates parent directories when saving and converts
malformed JSON, missing fields, or unknown destinations into
`AccountStorageError`.

`JsonPublicationRepository` stores successful local publication history in
UTF-8 `publications.json`. `PublicationSerializer` persists the stable
`PublicationId`, account name/destination, post text/language, and publication
timestamp. The repository returns recent publications for a requested account,
ordered newest first with a default limit of five. Legacy records without an
`id` are assigned a UUID once and immediately rewritten so the migrated
identity remains stable on later loads. Images and tags contained by an
in-memory `Post` are not yet serialized into publication history.

`AppPaths` and `data_directory()` isolate storage-location policy from the
repositories. Current application-data paths include:

``` text
Linux:   $XDG_DATA_HOME/socialflow/accounts.json
         $XDG_DATA_HOME/socialflow/publications.json
         $XDG_DATA_HOME/socialflow/prepared_images/
         or the equivalent paths under ~/.local/share/socialflow/
Windows: %LOCALAPPDATA%\SocialFlow\accounts.json
         %LOCALAPPDATA%\SocialFlow\publications.json
         %LOCALAPPDATA%\SocialFlow\prepared_images\
         with the existing home-directory fallback
```

SQLite with SQLAlchemy remains the accepted direction for the broader local
application database once richer relational persistence is required. The JSON
stores are the current implemented solution for the limited local record shapes
and do not store credentials or access tokens.

Sensitive authentication material must use secure credential storage where
practical and must not be placed in `accounts.json`.

------------------------------------------------------------------------

## 14. Publication Identity and Local History

A successful publication is represented by the immutable `Publication` domain
value. It contains:

-   a stable `PublicationId`;
-   the configured `Account` used for the publication;
-   the source `Post`;
-   the publication timestamp.

New publication IDs are created through the application-facing
`PublicationIdGenerator` contract. Production composition injects
`UuidPublicationIdGenerator`, while tests can inject deterministic generators.
This keeps UUID generation out of the domain model and prevents reconstructed
publications from silently receiving a different identity.

`PublishPost` records a `Publication` only after a publisher reports success and
only when publication persistence and a clock are configured. `SystemClock`
provides production timestamps. `ListRecentPublications` reads through the
`PublicationRepository` abstraction rather than coupling the UI to JSON.

`RecentPostsPanel` displays history for the first selected account. Selecting a
history entry emits the actual `Publication`; `PostsPage` then loads its `Post`
through `PostEditor.load_post()`. The editor can restore text, language, images,
and tags from that domain object. This is currently a local history/editing
workflow only: it does not yet update an existing remote platform post.

------------------------------------------------------------------------

## 15. Credential Management

SocialFlow will interact with services requiring authentication.

Potential sensitive information includes:

-   access tokens;
-   refresh tokens;
-   WordPress credentials or application passwords;
-   email-service credentials;
-   API secrets.

Rules:

1.  Credentials must never be hard-coded.
2.  Credentials must never be committed to Git.
3.  Credentials must not appear in normal logs.
4.  Credentials must not appear in error-report emails.
5.  Secure operating-system credential storage should be used where
    practical.
6.  Development secrets must remain outside tracked source files.

Implemented: WordPress application passwords are saved and deleted via
`KeyringCredentialStore` (the `keyring` dependency), while WordPress site URL
and username are persisted as non-secret account configuration. Keyring access
failures are translated into `CredentialStorageError`; the UI displays a generic
message rather than the underlying secret-storage exception.

------------------------------------------------------------------------

## 16. Configuration

Application configuration should distinguish between:

### Non-sensitive configuration

Examples:

-   UI preferences;
-   application behavior;
-   configured error-report recipient;
-   synchronization settings.

### Sensitive configuration

Examples:

-   API secrets;
-   access tokens;
-   authentication credentials.

Sensitive and non-sensitive configuration should not automatically share
the same storage mechanism.

------------------------------------------------------------------------

## 17. Logging

SocialFlow maintains persistent application logs through `infrastructure/logging_config.py`.

Logs should support diagnosis of:

-   application startup problems;
-   publishing failures;
-   synchronization failures;
-   API errors;
-   database errors;
-   image-processing failures;
-   unexpected exceptions.

Logs must avoid storing authentication credentials and other sensitive
data.

Startup calls `configure_logging(data_directory() / "logs")`, creating a
UTF-8 `RotatingFileHandler` for `socialflow.log` (2 MiB maximum, three backups).
Repeated configuration with the same directory reuses the handler; switching
log directories removes and closes the previous rotating handler. Logging
initialization `OSError` is handled with a generic warning so startup can
continue. Module loggers under `socialflow.*` propagate to the configured
application logger. Publishing diagnostics record account/destination and
exception type, not post text or raw publishing exception messages.

The logging setup is implemented; comprehensive production exception reporting,
secret-redaction audits, and email delivery are not.

------------------------------------------------------------------------

## 18. Error Reporting

Unexpected or important production errors may trigger email
notifications.

The error-reporting system should:

1.  Capture the relevant exception.
2.  Log the complete locally appropriate diagnostic information.
3.  Sanitize sensitive information.
4.  Determine whether the error requires notification.
5.  Send an error report to the configured recipient.
6.  Avoid uncontrolled repeated notifications for identical failures.

Error reporting must not replace local logging.

------------------------------------------------------------------------

## 19. Background Operations

Network operations and expensive image processing must not freeze the
desktop interface.

Operations that may require background execution include:

-   publishing;
-   retrieving remote posts;
-   synchronizing metadata;
-   uploading images;
-   image processing;
-   authentication operations;
-   sending error reports.

Qt-compatible background execution mechanisms should be used where
necessary.

UI updates must remain safe with respect to Qt's threading rules.

WordPress verification currently uses `WordPressVerificationWorker` moved to a
`QThread`, with `WordPressVerificationController` owning thread lifecycle and
forwarding result/error/completion signals. The Accounts page disables repeated
verification while a worker is active. `MainWindow.closeEvent()` defers closure
without blocking the UI and retries after verification completes and the thread
is cleaned up. Direct `AccountsPage.shutdown()` waits for an active worker when
the page itself is closed. The underlying `urllib` socket timeout defaults to
10 seconds, but is not a guaranteed total-request deadline; active requests
are not forcibly cancelled. Publishing, remote-post retrieval/updating, WordPress tag preparation/creation, and remote-tag catalog loading also use dedicated Qt worker/controller paths.

------------------------------------------------------------------------

## 20. Failure Isolation

Publishing to multiple platforms must not be treated as one indivisible
remote transaction.

Example:

``` text
Publish
   │
   ├── Facebook  -> Success
   ├── Instagram -> Failure
   └── WordPress -> Success
```

SocialFlow should preserve and display the individual result for each
destination.

A failure on Instagram should not falsely report that Facebook and
WordPress also failed.

The application should retain enough information to let the user
understand what happened and take an appropriate next action.

------------------------------------------------------------------------

## 21. Unicode and Language Support

SocialFlow must use Unicode throughout the application.

Initial content languages:

-   Croatian
-   English

Croatian characters must be preserved correctly, including:

``` text
č ć ž š đ
Č Ć Ž Š Đ
```

Unicode handling applies to:

-   UI input;
-   database storage;
-   API requests;
-   API responses;
-   logs where appropriate;
-   post content;
-   tags;
-   filenames where supported.

UTF-8 should be used for project text files and external textual data
where applicable.

------------------------------------------------------------------------

## 22. Language Service

Language handling should be a dedicated application capability rather
than logic embedded directly in the post editor.

Initial supported content languages are:

-   Croatian (`HR`)
-   English (`EN`)

A language service may be responsible for:

-   detecting Croatian or English content where detection is
    sufficiently reliable;
-   representing uncertain detection;
-   supporting an explicit user override;
-   providing language information to the application/UI;
-   remaining independently testable.

Automatic detection must not be treated as infallible. Short captions,
hashtags, names, URLs, mixed-language text, and other ambiguous content
may not provide enough evidence for reliable classification.

The post editor should display an explicit language indicator such as
`HR` or `EN`. Color, typography, or other visual styling may reinforce
this state but must not be the only indication of language.

Language detection logic must not be implemented directly inside Qt
widgets. The UI should consume the result of the language capability
through the application/service boundary.

------------------------------------------------------------------------

## 23. Testing Architecture

Tests should be organized according to what they verify.

The test suite will eventually include:

-   unit tests;
-   application/service tests;
-   persistence tests;
-   platform integration tests using mocks/fakes;
-   image-processing tests;
-   selected UI tests;
-   regression tests.

Live external APIs should not be required for the normal automated test
suite.

Platform clients should therefore be designed so their external
communication can be replaced or mocked during testing.

Real API verification may be performed separately as integration testing
when appropriate.

------------------------------------------------------------------------

## 24. Development Workflow

Development should proceed incrementally.

For each logical feature or section:

``` text
Define requirement
       │
       ▼
Design implementation
       │
       ▼
Implement
       │
       ▼
Add/update tests
       │
       ▼
Run relevant tests
       │
       ▼
Run required quality checks
       │
       ▼
Review changes
       │
       ▼
Commit
       │
       ▼
Push to GitHub
```

A feature is not considered complete merely because the UI appears to
work.

Its relevant automated tests must pass.

Before major completed sections are pushed, the broader project test and
quality checks should also pass.

------------------------------------------------------------------------

## 25. Source Control

Git is used for source control.

GitHub hosts the remote repository.

Primary branch:

``` text
main
```

The repository should contain:

-   source code;
-   tests;
-   public project documentation;
-   dependency definitions;
-   build configuration.

The repository must not contain:

-   virtual environments;
-   credentials;
-   access tokens;
-   production databases;
-   runtime logs;
-   generated caches;
-   temporary media;
-   local IDE configuration;
-   local AI-agent instructions.

------------------------------------------------------------------------

## 26. Packaging

SocialFlow must eventually be distributed as a standalone desktop
application.

Target platforms:

### Linux

The final packaging method will be selected after the application
foundation is stable.

### Windows

The final packaging method will be selected after the application
foundation is stable.

Packaging should allow end users to run SocialFlow without manually
configuring the development environment.

Packaging technology will be evaluated separately rather than assumed at
this stage.

------------------------------------------------------------------------

## 27. Current Implemented Foundation

The implemented application spans domain, application, infrastructure, and UI
layers. The important current structure is:

``` text
src/socialflow/
├── application/
│   ├── accounts/       # repository contract + add/list/update/remove services
│   ├── connections/    # connection verifier contract
│   ├── credentials/    # credential storage contract + save/delete services
│   ├── images/         # validation, profiles, processing, preparation, cleanup
│   ├── publishing/     # prepared posts, router, publishers, PublishPost
│   └── tags/           # TagProvider, ListTags, CreateTag, NullTagProvider
├── domain/
│   ├── account/        # Account + stable AccountId
│   ├── connections/    # WordPressConnectionConfig, ConnectionResult/Status
│   ├── language/       # Language
│   ├── post/           # Post, ImageAttachment, Tag
│   └── publishing/     # PublishingDestination + PublishRequest
├── infrastructure/
│   ├── accounts/       # JSON repository, serializer, storage errors
│   ├── credentials/    # keyring credential storage
│   ├── wordpress/      # HTTPS REST verification, post/media client and publisher
│   └── storage/        # cross-platform data paths + prepared-image path
└── ui/
    ├── accounts/       # account form/list/status/page, verification worker/controller
    └── posts/          # editor, destinations, images, tags, language, status
```

Current responsibility boundaries include:

-   `MainContent` constructs the shared keyring-backed WordPress credential
    services and verifier, injecting them into `AccountsPage`.
-   `Account.wordpress_config` persists a normalized HTTPS site URL and username;
    application passwords are stored separately in the OS keyring.
-   WordPress connection verification is asynchronous and uses Qt signals for UI results and deferred main-window shutdown. WordPress publishing is separately implemented through an account-aware publisher factory.
-   `MainContent` is the composition root for account services, publishing,
    image preparation, and the current null tag provider.
-   `Post` contains text, language, source `ImageAttachment` values, and `Tag`
    values. `Post.has_content()` treats text or images as publishable content.
-   `ImageSelector` validates local image selections, prevents duplicate paths,
    displays thumbnails, and supports removal/clearing.
-   `ImageProfileProvider` supplies destination profiles. `PublishPost` invokes
    `ImagePreparationService` per selected account destination and publishes a
    `PreparedPost` containing `PreparedImage` values. Prepared files are cleaned
    in a `finally` path after each publisher attempt.
-   `AppPaths.prepared_images_directory` keeps generated images under runtime
    application data rather than the repository.
-   `TagSelector` displays available tags, tracks selected tags, supports manual
    entry/removal/clearing, and emits `tag_created` only for genuinely new tags.
-   `PostsPage` reacts to account-selection changes, uses `ListTags` to merge
    unique tags across selected accounts, and uses `CreateTag` for each selected
    account. New-tag entry is disabled when no account is selected.
-   `TagProvider` is the platform-facing tag contract. `RoutingTagProvider` uses `WordPressTagProvider` for WordPress and `NullTagProvider` for unsupported destinations; post tag assignment is supported for new WordPress posts after remote ID resolution.
-   `DestinationSelector` selects configured `Account` objects. `PublishRequest`
    carries those accounts and `PublishPost` resolves publishers by destination.
-   Account CRUD remains isolated behind `AccountRepository`;
    `JsonAccountRepository` persists UTF-8 account data and account changes are
    propagated to the Posts page with Qt signals.
-   `MainContent` registers `UnconfiguredPublisher` for Facebook and Instagram;
    WordPress uses an account-aware `WordPressPublisher` backed by an authenticated
    REST client. `NullPublisher` remains a test/no-op utility. Live WordPress
    server verification and Facebook/Instagram API publishing remain pending.
-   Manual Croatian/English publishing-language selection remains independent
    of automatic rule-based detection. `LanguageDetector`,
    `ParagraphLanguageDetector`, and `PostLanguageClassifier` support English,
    Croatian, mixed, and unknown classification. The editor highlights paragraphs
    and displays a labeled content-language indicator.

The current main window title is `SocialFlow` and its initial size is 1200 ×
800.

------------------------------------------------------------------------

## 28. Proposed Source Organization

The exact structure will evolve as implementation begins. SocialFlow
should favor a predictable hierarchy with responsibilities grouped by
purpose and domain.

The intended direction is approximately:

``` text
SocialFlow/
├── src/
│   └── socialflow/
│       ├── application/
│       │   ├── accounts/
│       │   ├── posts/
│       │   ├── publishing/
│       │   └── synchronization/
│       │
│       ├── domain/
│       │   ├── media/
│       │   ├── platforms/
│       │   └── posts/
│       │
│       ├── integrations/
│       │   ├── facebook/
│       │   ├── instagram/
│       │   └── wordpress/
│       │
│       ├── persistence/
│       │   ├── models/
│       │   └── repositories/
│       │
│       ├── services/
│       │   ├── credentials/
│       │   ├── error_reporting/
│       │   ├── images/
│       │   ├── language/
│       │   └── logging/
│       │
│       ├── ui/
│       │   ├── accounts/
│       │   ├── posts/
│       │   ├── settings/
│       │   └── shared/
│       │
│       └── main.py
│
├── tests/
│
├── ARCHITECTURE.md
├── DECISIONS.md
├── DEVELOPMENT.md
├── FEATURES.md
├── README.md
└── ...
```

This hierarchy is an architectural direction, not an instruction to
create every directory immediately.

Directories should be introduced only when implementation requires them.

Within these areas, prefer specific names that describe responsibility.
For example, `language_detector.py` communicates substantially more than
a generic `utils.py`.

The hierarchy may evolve as real implementation reveals better
boundaries. Significant changes should be reflected in this document
and, when appropriate, `DECISIONS.md`.

------------------------------------------------------------------------

## 29. Architecture Boundaries

The following dependencies should generally flow inward:

``` text
UI
 │
 ▼
Application
 │
 ├──────────────► Platform interfaces
 │
 ├──────────────► Persistence interfaces
 │
 └──────────────► Shared services
```

Platform implementations depend on external APIs.

Persistence implementations depend on infrastructure details. The current account repository uses JSON; the future broader database layer is planned to use SQLite/SQLAlchemy.

The core application should not need to know HTTP endpoint details, SQL
statements, Qt widget implementation details, or credential-storage
implementation details.

------------------------------------------------------------------------

## 29A. WordPress Publishing and Image Cleanup (Implemented)

The composition root wires `UrllibWordPressPostClient` and the shared credential
store into `WordPressPublisher` for WordPress accounts. Facebook and Instagram
continue to resolve to `UnconfiguredPublisher`. `PublishPost` prepares images per
account and destination, dispatches the publisher, records local success only
after publisher return, and reports independent account results.

`ImagePreparationService.prepare_all()` reserves destination-specific output
filenames with exclusive creation and UUID suffixes on collisions. If processing
fails, it attempts to unlink every reserved output path. An `OSError` during
partial cleanup is logged and does not replace the original processing error;
cleanup continues to subsequent files. Normal post-publish cleanup is performed
by `PublishPost`, with cleanup errors reported separately in `PublishResult`.

The Posts page invokes publishing asynchronously through
`PublishingController` and `PublishingWorker`. WordPress connection verification
uses a separate worker/controller. Network publishing and media uploads now
execute in the publishing worker; live-platform validation remains pending.

Automated tests cover WordPress post/media requests, publisher validation,
Gutenberg content, upload rollback, and cleanup failures. Live server tests
remain outstanding.

------------------------------------------------------------------------

## 30. Architecture Evolution

This architecture is expected to evolve as SocialFlow is implemented.

Changes should follow these rules:

1.  Do not introduce architectural complexity without a concrete
    requirement.
2.  Significant architecture changes should be discussed before
    implementation.
3.  Accepted significant decisions should be recorded in `DECISIONS.md`.
4.  `ARCHITECTURE.md` should describe the current agreed architecture.
5.  `FEATURES.md` should remain focused on functional requirements
    rather than implementation details.
6.  Tests should protect important architectural and behavioral
    assumptions where practical.

------------------------------------------------------------------------

## 31. Language Classification and Publishing Safety (Implemented)

Paragraph-level classification distinguishes Croatian, English, mixed, and
unknown content without changing the manual publishing language or splitting
posts. UI indicators provide explicit labels as well as visual cues.

Unconfigured Facebook and Instagram publishers fail explicitly, while WordPress
uses an account-specific REST publisher for text and prepared-image posts.
Successful publisher returns may be persisted to local history; remote post retrieval and text/tag editing are implemented through a separate WordPress workflow; publication-history image/tag serialization remains pending. The historical developer-reported Phase 21.9.21 checkpoint was 1081 passing tests; the latest Phase 21.9.30 checkpoint is 1188. This does not replace live WordPress API verification.

## 32. Background Publishing and Selective Retry (Implemented)

`ui/posts/publishing_controller.py` owns the publishing `QThread` and worker
lifecycle. `ui/posts/publishing_worker.py` calls
`application/publishing/publish_post.py` outside the UI thread and emits
per-account progress and a final result. The Posts page disables overlapping
publishing and restores controls after worker cleanup. `MainWindow.closeEvent`
defers shutdown while publishing or WordPress verification is running.

`PublishPost.execute()` attempts each selected account independently and
continues after account-specific exceptions. It emits progress via an optional
callback. Success is recorded in local history only after the publisher call
succeeds. Temporary prepared images are cleaned up after each attempt.

`application/publishing/build_retry_request.py` builds a new request containing
only failed accounts from the previous request/results. The Posts page retains
retry state until it is invalidated by draft changes (text, language, accounts,
images, tags, or starting a new post). Retry is not automatic and is not
restricted to transient errors. A successful retry does not republish accounts
that already succeeded.

## 33. Publishing Error Classification and Presentation (Implemented)

`application/publishing/error_classifier.py` maps `ConnectionError` and
`TimeoutError` to `TRANSIENT`; known invalid-content/configuration exceptions
to `PERMANENT`; and other exceptions to `UNKNOWN`. `PublishResult.error_category`
exposes this classification. `ui/posts/publishing_error_formatter.py` turns it
into generic user-facing status text. The original exception remains available
internally, but its raw message is not displayed in the per-account status.

`PublishPost` records a safe technical log message with account name,
destination, and exception class. Some other existing module loggers use
exception tracebacks; a comprehensive logging/redaction review is still
required before production release.

## 34. Application Startup and Logging Failure Handling (Implemented)

`main.create_application()` configures persistent logs after setting Qt
application identity. It catches `OSError` from log setup, emits a generic
warning, and continues. If `MainWindow()` construction fails, it logs the
exception type and re-raises. `main.run()` catches application creation and
window-display failures, logs the exception type, and returns `1`; normal
non-event-loop startup returns `0`.

The construction failure can currently be logged both by `create_application()`
and by `run()`. Deduplication, startup resource cleanup, and a reliable fallback
diagnostic when file logging is unavailable remain review items, not completed
features.

## 35. WordPress Tag Routing (Implemented, Limited Scope)

`ui/main_content.py` composes `RoutingTagProvider` with a
`WordPressTagProvider` backed by `UrllibWordPressTagClient` and the credential
store. `ListTags` and `CreateTag` use the application `TagProvider` contract.
WordPress tag listing and creation are authenticated operations; the fallback
for unsupported destinations is `NullTagProvider`. For new WordPress posts,
selected tags are resolved to remote IDs and passed to the post client. Missing
tags are created only after confirmation; this is not remote-post metadata
synchronization or remote-tag editing.

## 36. Remote WordPress Post Retrieval (Implemented)

The remote-post pipeline is separate from local `Publication` history:

- `domain/post/remote_post.py` models a remote post and its remote identifier.
- `application/publishing/remote_post_provider.py` and
  `list_remote_posts.py` define the provider boundary and use case.
- `infrastructure/wordpress/wordpress_post_client.py`,
  `urllib_wordpress_post_client.py`, `wordpress_post_parser.py`,
  `wordpress_post_retriever.py`, and `wordpress_post_provider.py`
  implement authenticated retrieval and conversion.
- `ui/workers/remote_post_loading_worker.py` and
  `remote_post_loading_controller.py` keep REST I/O off the UI thread.
- `ui/posts/remote_posts_panel.py` displays the retrieved posts;
  `posts_page.py` coordinates account selection, pending loads, stale results,
  and UI state.

The Posts page tracks which account produced the loaded results and rejects
results from outdated account selections. This does not backfill or replace
the locally stored `publications.json` history.

## 37. Remote WordPress Text Updating (Implemented)

`application/publishing/remote_post_updater.py` and
`update_remote_post.py` define the update boundary and use case.
`infrastructure/wordpress/wordpress_post_updater.py` uses the WordPress post
client and OS-backed application password to update a remote post by ID.

`ui/workers/remote_post_updating_worker.py` executes the operation off the UI
thread and distinguishes `succeeded`, `failed`, and terminal `finished`
signals. `remote_post_updating_controller.py` manages its `QThread`, forwards
success/errors, and emits completion after cleanup. `PostsPage` coordinates
account-scoped updates; the remote-post panel disables editing while a save is
in progress, restores it after errors, and refreshes the remote list on success.

Account identity, stale callbacks, concurrent starts, and shutdown are
explicitly guarded. Current scope is **remote post text and tag assignments**; remote image
editing, other metadata editing, and reconciliation with local
publication history are not implemented.

**Verification:** The developer reported 1081 passing tests after Phase 21.9.21,
including Qt worker/controller lifecycle regressions. This does not establish
live-server interoperability or cross-platform packaging readiness.

## 38. WordPress Tag Preparation, Confirmation, and Creation (Implemented)

`PostsPage` orchestrates tag preparation before invoking publishing.
`WordPressTagPreparationController` and its worker retrieve remote tags and
construct a `WordPressTagCreationPlan` through `WordPressTagResolver`.
`WordPressTagNameNormalizer` provides shared Unicode-aware comparison keys.
Existing selected tags must resolve unambiguously; missing tags are presented
through `WordPressTagConfirmationDialog`. Declining confirmation or encountering
a preparation error cancels the pending publish.

On approval, `WordPressTagCreationController` and
`WordPressTagCreationWorker` create missing tags through `WordPressTagClient`,
validating returned identities. `PostsPage` then resumes publishing.
`WordPressPublisher` re-fetches remote tags, resolves selected tags to numeric
IDs, and passes those IDs to `WordPressPostClient.create_post()`. It fails
explicitly if selected tags require an unavailable client or cannot be
resolved. Qt guards prevent overlapping preparation/creation/publishing and
prevent stale queued work during shutdown. The flow is covered by tests with
fake clients; live-site behavior remains unverified.

## 39. Publishing Worker, Controller, and UI Recovery (Implemented)

`PublishingWorker` invokes the publishing use case in a background Qt thread,
emits per-account progress and final results, and catches unexpected exceptions.
Unexpected failures are logged with tracebacks, while UI-facing messages avoid
exposing internal exception details. `PublishingController` manages thread
lifecycle, refuses overlapping starts, and supports synchronous, idempotent
shutdown. `PostsPage` clears stale retry state on an unexpected error and
restores publish controls after the controller finishes; selective retry
remains available only for known failed account results.

`MainWindow.closeEvent()` defers closing while verification or publishing is
active. A pending close is completed only when those operations finish;
repeated close requests do not cause premature or duplicate page shutdown.
Tests cover successful publishing, ordinary errors, unexpected worker
exceptions, restarting after failures, and close/shutdown ordering.

**Verification:** 1081 tests passing, as reported by the developer after
Phase 21.9.21. This documentation update did not execute pytest or test live
platform integrations.

## 40. WordPress Remote Tag Identity and Editing (Implemented — Phase 21.9.30)

**Domain and application.** `RemotePost.tag_ids` holds the WordPress numeric
IDs parsed from remote post responses. `RemoteTag` is an immutable value with
`remote_id` and display `name`. `RemoteTagProvider` and `ListRemoteTags` expose
the account-specific remote catalog independently from the generic `Tag` /
`TagProvider` path used to publish new posts.

**Infrastructure.** `WordPressTagProvider` implements both the generic
`TagProvider` and the remote-tag-specific `RemoteTagProvider`. The existing
WordPress post client, `WordPressPostUpdater`, and `UpdateRemotePost` accept an
optional tuple of numeric tag IDs. `tags=None` means **do not include the tags
field** in the REST update, whereas `tags=()` means **replace assignments with
none**. Positive integer validation protects the update boundary. Remote
media and arbitrary metadata updates are not implemented.

**Presentation.** `RemotePostsPanel` uses `RemoteTagSelector` (`QListWidget`
checkable items) for name-based selection, retaining IDs in Qt user data.
Unresolved assigned IDs appear as checked **Unknown WordPress tag (ID N)**
entries; loading or failing to load the catalog does not silently discard
them. Content-only saves emit `save_requested`; membership changes emit
`save_with_tags_requested`. The former omits tags, and the latter passes the
selected ID tuple. A failed save restores content and tag controls.

**Concurrency and account safety.** `RemoteTagLoadingWorker` and
`RemoteTagLoadingController` perform catalog retrieval off the GUI thread.
`PostsPage` clears catalog names when the WordPress account changes, queues
the latest request while an existing worker finishes, and discards stale
responses using account identity and pending-request checks. The remote-post
update remains bound to the account that loaded the selected post.

**Separation.** The remote editing selector is distinct from the existing
new-post `TagSelector`, whose tag preparation, confirmation, creation, and
name-to-ID resolution workflows are unchanged.

**Verification.** Developer-reported full suite: **1,188 passing tests** after
Phase 21.9.30. This documentation update does not rerun tests or validate a
live WordPress site.

## 41. Asynchronous Controller Ownership and Shutdown (Phases 21.9.31–21.9.59)

The Posts page coordinates several independent Qt worker/controller
lifecycles: publishing, WordPress tag preparation/creation, remote post
loading/updating, remote tag loading, and remote media selection. Request
identity, selected account, dialog lifecycle, and cancellation state are
checked before applying asynchronous results to UI state.

**Worker-to-controller signals must not bypass shutdown guards.**
`PublishingController`, `WordPressTagPreparationController`,
`WordPressTagCreationController`, and `RemotePostLoadingController` use
controller-owned `@Slot` forwarding methods that check `_shutting_down`
before emitting public result/error signals (and publishing progress).
Their thread-finished cleanup remains separate from business-result
delivery; valid normal results precede the controller's `finished`
notification. Regression tests exercise real queued Qt delivery after
shutdown, not only direct synchronous callback invocation.

`PostsPage` also prevents a cancelled WordPress tag-preparation request
from resuming publishing and accepts a fresh request after cancellation.
Remote editing, tag catalogs, and featured-media selection reject stale
callbacks when the selected account or operation changes.

These are local lifecycle guarantees. A shutdown or cancellation does not
undo WordPress network side effects already performed.

**Latest developer-reported full-suite checkpoint:** **1,478 tests passed** after Phase 21.9.59 (October 26, 2026). This documentation review did not execute pytest. The uploaded archive contains the three new remote-post-loading controller tests and the guarded-slot implementation.

## 42. WordPress Post Lifecycle and Categories (Phases 21.9.60–21.9.72, October 2026)

This section is the current implementation checkpoint and supersedes older feature-boundary statements above that described titles, excerpts, featured media, Trash/Restore, or categories as unavailable.

### Presentation and workflow

`PostsPage` coordinates the **Create Post**, **My Posts**, and **Trash** sub-tabs. `PostEditor` is the shared composer; `RemotePostsPanel` is the selected remote-post editor; `RemoteTrashedPostsPanel` handles trashed posts. WordPress publishing requires a nonempty title. The My Posts editor supports title, content, excerpt, status, tags, featured media, and category assignments. The Accounts UI has a master/detail layout, explicit New/Edit modes, and a masked stored Application Password toggle.

### Categories — domain, infrastructure, application

- `RemoteCategory` carries a WordPress numeric ID, name, and parent relationship; category parsers and WordPress HTTP clients/providers translate REST payloads.
- `ListRemoteCategories` and the remote-category provider load the selected account's catalog; a separate WordPress category creation path supports confirmed creation with an optional parent.
- `RemoteCategoryLoadingWorker`/`RemoteCategoryLoadingController` and `WordPressCategoryCreationWorker`/`WordPressCategoryCreationController` keep network work off the GUI thread.
- `RemoteCategorySelector` displays a hierarchical multi-select UI while retaining numeric IDs. `WordPressCategoryDialog` collects the new category name and optional parent.
- Create Post passes selected IDs through the WordPress publishing path. My Posts reads existing IDs from `RemotePost` and sends changed IDs through the remote-post update path.

### Remote update semantics and UI signals

`categories: tuple[int, ...] | None = None` is carried through the remote-post update boundary. `None` omits `categories` from the REST update; `()` explicitly requests an empty assignment; `(id, ...)` replaces assignments. Validate positive integer IDs, excluding bool. The panel compares category membership as sets; when changed, it emits `save_with_categories_requested`, carrying the other edited fields as well. Unchanged category assignments preserve the existing save paths.

### Account and asynchronous safety

`PostsPage` tracks category loading generation/account, successful catalog account, and loaded posts account. Editing is authorized only when both catalogs and posts belong to the same selected WordPress account. An empty successful catalog is valid; a failed catalog is not. Refresh and account changes revoke editing; stale callbacks are rejected. Category controls are locked while saving/trashing, and failed updates restore editing only under the current permission state. Post-loading failures clear loaded-post identity and disable category editing.

### WordPress post lifecycle

Recent remote posts are deliberately limited to a small set (about 5–10); pagination and full historical retrieval are outside scope. My Posts can update existing posts and move them to Trash. The Trash tab retrieves trashed posts and restores selected posts as drafts. Operations use account/generation guards and asynchronous Qt controllers.

### Verification boundary

The developer reported that the complete automated test suite passed after Phase 21.9.72D2-C2 and pushed the changes. A live WordPress REST connection and Application Password authentication had been established previously. The final live category publishing/editing and integrated lifecycle checks remain pending; documentation preparation did not rerun pytest. Facebook/Instagram integrations remain future work.

## 43. Target Architecture — Feature-First, Laravel-Inspired (Approved November 1, 2026)

**Design only: NOT YET IMPLEMENTED.** This section supersedes earlier *proposed* source layouts, but the current code still uses the existing `domain/`, `application/`, `infrastructure/`, and `ui/` organization. Preserve existing behavior and clean dependency direction during migration.

```text
src/socialflow/
├── core/
│   ├── contracts/           # pure ports/interfaces, including platform contracts
│   ├── exceptions/
│   ├── events/              # framework-independent event definitions
│   └── services/            # genuinely cross-feature logic
├── modules/
│   ├── accounts/
│   │   ├── models/
│   │   ├── requests/
│   │   ├── controllers/
│   │   ├── services/
│   │   └── views/
│   ├── posts/
│   │   ├── models/
│   │   ├── requests/
│   │   ├── controllers/
│   │   ├── services/
│   │   ├── views/
│   │   ├── components/
│   │   └── workers/
│   ├── wordpress/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── requests/
│   │   ├── services/
│   │   ├── mappers/
│   │   └── adapters/
│   ├── instagram/           # FUTURE; not implemented
│   └── facebook/            # FUTURE; not implemented
├── infrastructure/
│   ├── persistence/
│   ├── storage/
│   └── security/
├── config/
├── bootstrap/
└── main.py
```

This is an illustrative ownership map, not a mandate to create every directory. Only create folders for actual responsibilities. Tests can remain centrally under `tests/` (mirroring modules) to preserve pytest discovery; do not move tests into production packages by default. Concrete file ownership is decided after dependency mapping.

### Dependency rules

- Pure models, request values, contracts, and business rules must not import PySide6, concrete HTTP clients, or persistence implementations.
- UI controllers coordinate views and application services; Qt workers run I/O off the GUI thread and preserve guarded signal delivery, shutdown, cancellation, and account/request-generation checks.
- Platform adapters implement core contracts and declare supported capabilities; common publishing logic depends on interfaces, not on WordPress/Instagram/Facebook implementations.
- WordPress-specific REST payloads, Application Password auth, category/tag/media semantics, and mappers stay in the WordPress module. Instagram/Facebook API and OAuth design requires separate official API review later.
- Avoid cyclic feature imports, duplicate models, unnecessary compatibility shims, and premature generic frameworks. Use explicit dependency registration in bootstrap where useful.
- Keep WordPress's small recent-post scope, ID-based category assignments, omitted-vs-empty update semantics, and title requirement.

### Migration sequence and acceptance gates

1. Audit actual imports, dependencies, tests, Qt worker lifetimes, and Git status; establish baseline.
2. Define contracts/module boundaries and compatibility approach before moving files.
3. Migrate Accounts and Posts feature files in cohesive, testable batches.
4. Move WordPress-specific integration behind its adapter; keep REST behavior identical.
5. Add capability/adapter registration for future platforms, without claiming Instagram/Facebook functionality.
6. Update imports and tests per batch, run full pytest at milestones, verify WordPress live smoke tests after migration, then commit and document.

**Estimate:** 35–55 engineering hours, provisional, excluding Instagram/Facebook implementation. Do not mistake structural reorganization for performance optimization or a guarantee of fewer bugs.

### November 1 verification checkpoint

Developer reported six passing live WordPress tests: category load, multi-category publish, category edit, category clear, Trash, and Restore as Draft. Developer reported complete headless pytest suite passing; numeric count unknown. This documentation edit did not execute tests. The prior October 31 pending-live-verification statements are historical for these six flows; additional failure recovery/account switching and packaging remain separate checks.

---

## November 1, 2026 — Feature-Aligned Test Architecture (Approved Target)

**This section extends the feature-first modular target above; it is not the current implemented file layout.**

```text
src/socialflow/                     tests/
├── core/                            ├── core/
├── modules/                         ├── modules/
│   ├── accounts/                    │   ├── accounts/
│   ├── posts/                       │   ├── posts/
│   ├── wordpress/                   │   ├── wordpress/
│   ├── instagram/ (future)          │   ├── instagram/ (future)
│   └── facebook/ (future)           │   └── facebook/ (future)
├── infrastructure/                  ├── infrastructure/
├── config/                          ├── integration/
├── bootstrap/                       ├── fixtures/ (as needed)
└── main.py                          └── conftest.py
```

Within a module, use Laravel-inspired, Python-appropriate responsibilities (`models`, `requests`, `controllers`, `services`, `views`, `components`, `workers`, `api`, `adapters`) **only where needed**. Example: a `modules/posts/controllers/publishing_controller.py` test may live in `tests/modules/posts/controllers/test_publishing_controller.py`. Cross-platform publishing and Trash/Restore workflows belong in `tests/integration/` when they span modules.

**Test boundary rules:**
- Unit tests should isolate domain/application behavior from PySide6 and network adapters where possible.
- Platform adapter tests should use mocked HTTP boundaries; live WordPress checks remain explicitly controlled smoke tests.
- Keep Qt UI/worker tests with the owning feature and retain thread cleanup, signal lifetime, and stale-result coverage.
- Prefer feature-local fixtures; use shared fixtures only for genuinely shared setup.
- Do not rename tests or rewrite assertions merely to achieve cosmetic symmetry.
- Preserve pytest discovery and collected-test coverage across every migration batch.

**Migration:** inspect source and test dependencies first; migrate cohesive source/test slices together; run focused tests, full-suite collection checks, and final WordPress live smoke checks. Current snapshot has **not** been refactored. Total provisional estimate is **41–67 engineering hours**, excluding Instagram/Facebook implementation. See ADR-078.

---

## 44. Implemented Feature-First Architecture — November 1, 2026

**Status: implemented.** This section supersedes the earlier *target-only* and *migration-pending* wording in Sections 43 and the feature-aligned test architecture handoff. Those sections remain as historical design context.

### Verified source and test ownership

```text
src/socialflow/
├── modules/
│   ├── accounts/           # Account models, repositories, services, UI
│   ├── posts/              # Composer, publishing, publications, tags, UI
│   └── wordpress/          # WordPress API, adapters, platform behavior
├── ui/
│   └── main_content.py     # Feature composition
├── core/                   # Shared contracts and primitives
├── application/            # Shared credential and clock contracts
└── infrastructure/         # Keyring, logging, paths, system clock

tests/
├── modules/
│   ├── accounts/
│   ├── posts/
│   └── wordpress/
└── integration/            # Cross-feature workflows
```

This is a *representative* ownership map, not an exhaustive directory listing. Keep existing shared folders and test infrastructure as implemented; do not create empty Instagram/Facebook placeholders.

### Enforced dependency direction

- **Accounts → Posts/WordPress:** forbidden.
- **Posts → WordPress:** forbidden; platform-specific behavior is supplied through contracts/adapters.
- **WordPress → Posts:** permitted for shared Posts models and service contracts, not Posts UI, controllers, workers, or repositories.
- **Posts → Accounts:** permitted for account models, account lookup, and account serialization used in publication history and migration.
- **WordPress → Accounts:** permitted for account/credential contracts.
- **Composition:** `socialflow.ui.main_content` connects Accounts, Posts, and WordPress.
- **Shared infrastructure:** credential store, clock, keyring, logging, and paths stay outside feature modules.

Posts owns `RemoteTagCreationPlan` and `RemoteTagCreationService`; WordPress supplies its platform adapter. The historical `WordPressTagCreationPlan` name is retained as a compatibility alias.

### Verification and limits

The developer reported **2,151 passing pytest tests**, **zero forbidden feature dependency violations**, clean Git checks, and a successful manual application GUI smoke test on `refactor/feature-first-architecture`. This establishes completion of the planned structural migration; it is not a guarantee that every possible runtime scenario or external WordPress API failure has been tested. Instagram/Facebook remain future work. Earlier migration estimates are historical planning figures, not actual recorded effort.

---

## 45. Facebook Pages Runtime Publishing Architecture — November 4, 2026

**Implemented through Phase 22.4E.** The earlier feature-first diagram and statements describing Facebook as future-only are historical; `src/socialflow/modules/facebook/` and `tests/modules/facebook/` now exist.

### Ownership and flow

```text
Posts publishing workflow
  PublishRequest -> PublishPost -> PublisherRouter
                                    |
                                    +-- account factory (FACEBOOK)
                                          -> FacebookPublisher
                                               |-- Account.facebook_config (Page ID)
                                               |-- CredentialStore / FacebookCredentialKeys
                                               +-- FacebookPublishingService
                                                     -> FacebookGraphClient
                                                          -> FacebookHttpTransport
                                                               -> HTTPS Graph API
```

- **Composition:** `src/socialflow/ui/main_content.py` creates the Facebook Graph client and publishing service, and registers a Facebook account-specific publisher factory alongside existing routing.
- **Accounts:** `src/socialflow/modules/accounts/models/facebook_page_config.py`, account persistence, and Facebook credential services own non-secret Page configuration and token-key management.
- **Facebook:** `modules/facebook/api/` owns Graph HTTP behavior and structured `FacebookApiError`; `modules/facebook/adapters/facebook_publisher.py` implements the Posts publishing contract. The publisher supports text-only posts and rejects images/tags.
- **Posts:** `PublishPost` handles per-account results; `PublisherRouter` resolves publishers. `modules/posts/services/error_classifier.py` classifies `FacebookApiError` as transient when `is_transient` is true, otherwise permanent. It does not implement retries.
- **Integration boundary:** `tests/integration/test_facebook_text_publishing.py` exercises real application/publisher/API components with a mocked HTTP transport; it does not make live Facebook calls.

### Verification and limitations

Phase 22.4D: runtime registration and configuration-error behavior, commit `2af2717`. Phase 22.4E: success/OAuth rejection/HTTP 503 integration tests and classifier support, commit `f233571`. Full developer-reported suite: **2,598 passed**; latest branch synchronized and clean. **Phase 22.5** will validate user-facing Posts publishing GUI behavior. No live Facebook post or completed GUI end-to-end validation is asserted here.

Preserve the feature-first dependency direction: Posts may use Accounts models/contracts but must not import Facebook platform implementation; composition and the platform adapter bridge those boundaries.

## 46. Facebook Pages Publishing and Persistence Reliability — November 9, 2026

**Current implementation:** The earlier Section 45 text-only restriction is a
historical November 4 snapshot. The Facebook adapter now supports text-only,
single-photo, and multiple-photo publishing (2–10 photos). Tags remain unsupported.

### Implemented boundaries

- **Accounts:** `modules/accounts/` owns Facebook Page configuration, credential
  keys and secure credential services; non-secret account configuration is persisted.
- **Facebook:** `modules/facebook/api/` owns Graph API transport, parsing, structured
  errors, Page discovery and publishing services. `modules/facebook/services/`
  includes image validation and connection verification.
  `modules/facebook/adapters/facebook_publisher.py` adapts prepared posts to
  Facebook text, single-photo, and multi-photo operations.
- **Posts:** `modules/posts/services/publish_post.py` prepares per-destination
  images, invokes the selected publisher, records publication history when
  configured, and emits account-scoped `PublishResult` values.
  `build_retry_request.py` selects only remotely failed accounts.
- **Presentation:** `modules/posts/components/publish_status.py` distinguishes
  successful publishing, persistence warnings, and genuine publishing failures.

### Remote-success versus local-failure contract

```text
PreparedPost -> FacebookPublisher -> Graph API publication
                      |
                 remote success
                      |
            attempt local history add
                 /             \
              saved          add fails
                |                |
        succeeded=True     succeeded=True
                           persistence_error set
                                   |
                           GUI warning; no retry

Image cleanup runs afterward; cleanup_error is retained independently.
A genuine remote publishing failure remains succeeded=False and may be retried.
```

A remote-success result must not be reclassified as a remote failure because
local history storage or prepared-image cleanup fails. This avoids a known
duplicate-post retry path; it is not a universal exactly-once guarantee for
uncertain network outcomes.

### Verification and handoff

Relevant offline integration coverage includes
`tests/integration/test_facebook_text_publishing.py`,
`tests/integration/test_facebook_photo_publishing_pipeline.py`, and
`tests/integration/test_facebook_multiple_photo_publishing.py`, together with
Posts service, controller, view, and component tests. Developer-reported full
suite: **2,905 passed** on November 9, 2026; latest pushed commit `77aafc4`.
Live Page creation, authentication/permissions, and actual remote posts remain
unverified. Maintain feature-first dependencies and start any further
refactoring on a new branch after an authorized merge to `main`.

---

## 47. Instagram Runtime Publishing and Provider Resolution — November 11, 2026

The Instagram feature is implemented within the feature-first architecture:

- `modules/accounts/models/instagram_account_config.py` and account services
  own account configuration, token keys, secure token operations, and cleanup.
- `modules/instagram/api/` owns the Instagram Graph client, transport, and
  structured API errors.
- `modules/instagram/auth/instagram_connection_verifier.py` verifies account
  connectivity.
- `modules/instagram/services/instagram_publishing_service.py` owns image
  container creation, processing-status checks, and publishing.
- `modules/instagram/adapters/instagram_publisher.py` bridges the generic
  `Publisher` contract and Instagram-specific publishing.
- `modules/instagram/services/instagram_image_url_provider.py` defines the
  abstract `get_public_url(Path) -> str` hosting boundary.
- `instagram_image_provider_config.py` defines immutable provider selection
  and the `UNCONFIGURED`, `EXTERNAL_HOSTING`, and `SELF_HOSTED` categories.
- `instagram_image_provider_factory.py` resolves explicitly registered
  provider implementations, rejecting invalid registrations and unavailable
  backends.
- `ui/main_content.py` composes the Graph client, publishing service, provider
  configuration/factory, and account-specific `InstagramPublisher` factory.

### Composition and safety boundary

```text
MainContent
  ├── InstagramGraphClient ──> InstagramPublishingService
  ├── InstagramImageProviderConfig (default UNCONFIGURED)
  ├── InstagramImageProviderFactory (no registered backend by default)
  └── PublisherRouter.account_factories[INSTAGRAM]
        └── InstagramPublisher(account, credential_store,
                               publishing_service,
                               image_url_provider=resolve())
              ├── validates account, one image, tags/prepared images
              ├── retrieves account token
              ├── requires configured image URL provider
              ├── obtains and validates public HTTPS image URL
              └── calls publishing_service.publish_image(...)
```

`_resolve_instagram_image_provider()` returns `None` for `UNCONFIGURED`;
for a selected category, it calls the factory. An unregistered category raises
`ValueError` at account-specific publisher construction. Neither provider
lookup nor publisher construction hosts images or publishes media. Missing
hosting rejects a publish before Graph API publication. The destination-level
unconfigured publisher fallback remains, and Facebook/WordPress factories
are unchanged.

**Limitations:** No concrete hosting backend or provider settings UI is
established by this checkpoint. The Graph API requires an image URL accessible
to Instagram; a local file path is not sufficient. Tests of mock providers do
not prove a real remote image is reachable. Multi-image and video Instagram
publishing are outside this implemented adapter scope.

**Verification:** developer-reported 3,381 offline tests passed on November 11,
2026; pushed commit `fd24e47`. Preserve module ownership and test safety
during Phase 25.7.

---

## 48. Unified Notifications, Verification Safety and AccountsPage Ownership — November 26, 2026 (Historical)

### Shared notification boundary

`application/notifications/notification.py` defines the frozen, slotted model (`severity`, `title`, `message`, `source`, optional `technical_details`). Required text is nonempty. `notification_manager.py` owns bounded history (default 100), RLock-protected metadata, identity-based subscriptions and isolated listener failures. History is an immutable tuple snapshot, oldest first; callbacks execute outside the lock. History is process-local, not a persistent notification inbox.

`ui/main_window.py` owns the manager, `ui/notification_bridge.py` and `ui/notification_widget.py`. AccountsPage and PostsPage emit `notification_requested`; MainWindow connects both to manager.publish. The bridge queues delivery to Qt, retains the exact subscribed callback for unsubscription and ignores delivery after close. The widget shows one notification at a time in the status bar; dismiss clears the display, not manager history. Only title/message and severity styling are rendered; technical details must not carry secrets. MainWindow defers close while verification/publishing runs, then shuts down pages and closes the bridge.

### Account verification and credential safety

`application/credentials/revision_tracking_credential_store.py` wraps `KeyringCredentialStore`; `PendingCleanupGuardedCredentialStore` wraps the tracker for all three provider save services. Reads/deletes use the tracker. The pending-cleanup journal remains authoritative for guarded writes. Each attempted tracked save/delete increments the key revision before backend access, even if it fails or repeats the same value; reads do not increment it. Active mutation counts make `stable_revision(key)` return None until all active mutations finish. Revisions and listener metadata are protected by RLock; no secret copies or hashes are retained. The tracker does not serialize backend operations, persist revisions or detect changes outside this wrapper.

`ui/credential_revision_bridge.py` forwards revision events to the GUI thread. `VerificationCoordinator` checks active account identity, destination/configuration, current repository state and stable credential revision before accepting results. Selection and presentation ownership are separately guarded. `AccountStatus` tracks presentation generation and `VerificationStatusContext` (credential key/revision/presentation identity); newer feedback must not be overwritten by stale callbacks. Revision events reconcile against the current stable revision, not just the event payload. Failed repository/revision reads fail closed. Previously accepted global history remains historical; invalidation clears only the owned inline presentation. Shutdown closes bridges and prevents stale queued feedback.

### AccountsPage ownership

Under `modules/accounts/views/accounts_page/`:

| File | Responsibility |
|---|---|
| `__init__.py` | Public AccountsPage re-export |
| `page.py` | QWidget composition, signals, selection and delegation |
| `layout.py` | Layout construction and AccountsLayoutWidgets |
| `operations.py` | AccountOperationsCoordinator: add/update/remove, credentials and outcomes |
| `verification.py` | VerificationCoordinator: connection lifecycle, acceptance and feedback |
| `facebook_discovery.py` | FacebookDiscoveryCoordinator: Page discovery lifecycle |

Tests mirror this package under `tests/modules/accounts/views/accounts_page/`, with provider-specific credential/verification tests and shared context, concurrency and presentation tests. Existing feature-first ownership and composition in MainContent remain unchanged. No arbitrary file-length rule or new architectural layer is introduced.

### Publishing and remote operation semantics

PostsPage emits aggregate publishing outcomes from `PublishResult` values, including independent persistence/cleanup warnings. Empty results are an error; all failed is error, mixed results or successful results with warnings are warning, clean success is success. Remote success must not become a retryable failure because local history or cleanup failed. Interrupted publishing advises checking destinations before retrying. Remote WordPress callbacks retain account/lifecycle guards and use fixed user-facing messages. PublishingWorker logs exception type rather than raw exception details/tracebacks at its background failure boundary. Do not expose tokens or passwords in global notifications, inline errors or logs.

### Legacy package cleanup

The developer scanned 608 Python files for 12 obsolete namespaces before cleanup; zero references were found. This was an AST import/literal check, not proof against all dynamic imports. Sixteen directories were removed after content validation and backup: four old application feature folders, three old domain feature folders, three old UI feature folders, three empty application test packages, `tests/domain/connections`, and the two obsolete domain parent packages. Full regression remained 4,616 tests. Empty `__init__.py` files may appear as R100 renames in Git because their contents are identical; this is not a migration of domain logic. Shared application credentials, notifications, time, core, infrastructure, modules and UI remain legitimate. No further cleanup or refactoring is required for this milestone.

### Verification and next boundary

- Source snapshot: `SocialFlow_Python Pycharm(20261126-194622).zip`.
- Branch: `feature/instagram-integration`.
- Code commit: `fc0c17eeade59e4d4148e78b139ec3b93d9a8e5b` — `feat: add unified application-wide notification system`.
- Push advanced `a9c8581` to `fc0c17e`; local and remote hashes matched, working tree clean before documentation edits.
- Commit: 98 files changed, 19,465 insertions, 4,434 deletions (includes test relocation and restructuring, not solely new implementation).
- Developer-reported final regression: `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short` — **4,616 passed in 13.12s**; `git diff --check` and staged whitespace check clean. Desktop launch and manual verification reported successful. No live publishing was required for this check.
- Documentation review does not constitute a new pytest run or independent live API verification.

1. Resume Instagram integration at the concrete hosting decision (historically Phase 25.7). The provider interface, configuration enum, factory and runtime resolution are already implemented; do not rebuild them.
2. Inspect `modules/instagram/services/instagram_image_url_provider.py`, `instagram_image_provider_config.py`, `instagram_image_provider_factory.py`, `modules/instagram/adapters/instagram_publisher.py`, `modules/instagram/services/instagram_publishing_service.py` and `ui/main_content.py` under `src/socialflow/`, plus their tests. Confirm the hosting strategy with the developer before implementation.
3. Plan actual public HTTPS hosting, credential/configuration handling, upload failure behavior and resource lifetime/cleanup; implement only the agreed backend in test-first increments. Default `UNCONFIGURED` must remain safe. No vendor or hosting strategy has been selected here.
4. Perform controlled live Meta verification when credentials, hosting and permissions are available. Facebook live Page publication is separately pending. Do not equate mocked transport tests with live success.
5. Defer dedicated architecture refinement until Instagram integration is complete. Do not reopen completed notification work or perform unrelated refactoring. No merge to `main` without explicit approval.

---

## 49. December 4, 2026 — Publishing, Credential and Image Safety Architecture (Historical — superseded by December 15)

### Facebook-assisted Instagram publication

`MainContent` selects `FACEBOOK_BACKED` at runtime and builds an operation-specific `PublicationOperationSnapshot` containing the router and assisted-mode flag. The configuration model's default remains `UNCONFIGURED`; external and self-hosted categories remain extension points, not deployed backends.

`PublishPost` validates duplicate accounts and assisted dependencies before remote work, processes Facebook before Instagram, and returns results in original request order. `FacebookPublisher` returns a `FacebookPhotoPublicationReceipt`; the operation-local receipt tracker and `FacebookAssistedPublicationContext` connect it to the Instagram publisher. The factory creates a context-bound `FacebookBackedInstagramImageUrlProvider`, not a static registered instance. The provider checks account/Page/photo identity and the expected image path, reads the Facebook Page token through the credential store, retrieves the photo URL through `FacebookPublishingService`, and validates the trusted CDN URL. The Instagram service creates a container, polls readiness and performs final publication. Signed trusted Facebook CDN query parameters are supported; arbitrary query-bearing URLs are not accepted by that exception.

The Facebook post remains published. Instagram failure does not roll back Facebook success. Assisted retry requires exactly one retry-eligible Facebook account and one original image; otherwise Instagram is excluded. No persistent receipt reuse or Instagram-only staging workflow is established. The URL check is syntactic/trust-policy validation, not proof of reachability or Meta acceptance.

### Credential identity and recovery

Instagram credential keys bind tokens to local account UUID and remote identity. Legacy migration and replacement are separate services; `UpdateInstagramAccountIdentity` preserves the UUID, records cleanup intents before staging a new token, persists replacement metadata, then removes obsolete credentials/intents. Incomplete identity repair discards unverified legacy tokens before metadata persistence. Recovery uses persisted identity to decide which journaled credentials to preserve; pending cleanup guards prevent unsafe use. Account GUI verification and credential revision guards remain in force. This is recoverable staging, not an atomic transaction spanning keyring and JSON. Public coordinator interfaces replace cross-component protected-member access.

### Publication outcome boundary

Final visible publication calls (Facebook text/published photo/album feed, Instagram media_publish, WordPress create_post) distinguish confirmed rejection from uncertain outcomes. Missing/invalid success IDs where required, transport failures, unexpected statuses and ambiguous server responses can produce `PublicationOutcomeUnknownError`. `ErrorClassifier`, `PublishResult.outcome_unknown` and `retry_eligible`, `BuildRetryRequest`, status presentation and notifications propagate that distinction. WordPress final creation uses HTTP status (201 success); its rejection classification is status-based. Facebook/Instagram structured rejection classification is more specific. Intermediate media upload/container operations retain their existing behavior. Do not delete staged remote media after an uncertain final publication merely to retry. Local persistence and cleanup failures remain separate from confirmed remote success.

No durable unknown-outcome ledger, automatic reconciliation or prevention of a fresh manual submission is implemented. A subsequent retry of other accounts may replace the displayed previous results. Remote orphan media remain possible.

### Image validation and profile contracts

Under `modules/posts`, `ImageAttachment` requires a Path and supported extension/existing file; `PreparedImage` validates source, destination and path types without requiring output existence. `ImageDimensions` requires positive exact integers (not bool). `ImageProfile` requires dimensions, JPEG/PNG/WEBP output and finite positive ordered optional aspect ratios. `ImageProfileProvider` copies its dictionary and validates destination/profile types at construction and lookup. Default profile coverage is tested against the destination enum; defaults are application policy, not independently verified platform limits.

`ImageValidator` verifies format against extension, runs Pillow verify and reopens for load, rejecting decompression warnings/errors. Facebook `FacebookImageValidator.validate` remains a metadata/path check; `validate_content` reads bytes and delegates to `validate_bytes`, which enforces immutable bytes, string extension, JPEG/PNG support, verify/load and format matching. Both validators convert Pillow pixel warnings/errors to ValueError without changing the configured global pixel threshold.

Remaining risks: Python 3.12 warning filters are temporarily process-wide; Posts reopens a path that may change; full animated-frame validation is not guaranteed. Direct processing entry points, output ownership, collision/rollback and cleanup need the D-4–D-6 audits. No arbitrary new file-size limit or complete filesystem safety claim is made.

### Verified checkpoint

- Source archive: `SocialFlow_Python Pycharm(7).zip` (630 entries, 623 Python files, 295 `test_*.py` files, six Markdown files and `pyproject.toml`; CRC check passed).
- Branch: `feature/instagram-integration`.
- Code commit: `d3635b3bd6ac339be7356a09e28ce41a24fd41bc` — `fix(images): harden image validation and destination profiles`.
- Push advanced `188c322` to `d3635b3`; developer confirmed matching HEAD and remote-tracking hashes and clean working tree before documentation edits.
- Latest commit: 16 files, 1,394 insertions, 40 deletions; 251 additional passing tests relative to `188c322`.
- Developer-reported final full regression: `QT_QPA_PLATFORM=offscreen pytest -q --tb=short` — **5,719 passed in 15.27s**. Facebook module: 855 passed; Facebook image validators: 90 passed (before final formatting cleanup). No failures or warnings reported in final run.
- Documentation review is not a new test execution, desktop smoke test or live API verification.

### Remaining roadmap

| Phase | Status / scope |
|---|---|
| 25.9A–C | Complete: inventory, credential/architecture safety, publishing pipeline audit |
| 25.9D-1–3 | Complete: image inventory, models, validation and destination profiles |
| 25.9D-4 | Next: processing and conversion audit |
| 25.9D-5 | Preparation, output ownership and failure cleanup |
| 25.9D-6 | Publishing lifecycle and temporary files |
| 25.9D-7 | Image selector and GUI |
| 25.9D-8 | Image pipeline regression |
| 25.9E | Publication history and persistence |
| 25.9F | Security and architecture review |
| 25.9G | Final offline regression |
| 25.9H | Live-testing preparation, followed by controlled live verification and corrections |

Do not expand the release scope before completing the agreed work. Live WordPress, Facebook and Instagram verification is planned at the end; Instagram account creation is deferred until that stage. Earlier WordPress live checks are historical and do not certify the current release. Instagram-only assisted upload, carousel/video/tag publishing and additional hosting backends are not approved implementations for this checkpoint.

---

## 50. December 15, 2026 — Current architecture and maintainability (Historical — superseded by December 16)

### Authoritative checkpoint and scope

- Source: `SocialFlow_Python Pycharm(2).zip` (December 15, 2026), 900,022 bytes, 639 entries, CRC verified, 632 Python files, 299 `test_*.py` files and six root Markdown documents.
- Repository: `https://github.com/damir-bubanovic/SocialFlow`.
- Local branch: `refactor/code-maintainability`; created from `feature/instagram-integration` at `ea647b3ec91f3bc37cc647e8ca6576db1ad9e09f`. The original branch and its remote tracking reference were aligned at branch creation. No refactoring push or commit reported.
- Developer-reported clean working tree and diff check before branch creation; full regression on new branch: 6,797 passed in 17.95s, no failures or reported warnings. Earlier F closure: 6,797 passed in 17.57s. These are developer-run results, not tests rerun during documentation editing.
- R1-1 (verify baseline), R1-2 (create branch), R1-3 (full regression) GREEN. R1-4 (maintainability audit) NOT STARTED locally. No production/test edits for refactoring yet.
- Preserve the feature-first, Laravel-inspired architecture, PySide6, JSON persistence and existing provider scope. Internal refactoring only, not architectural replacement.

### Completed work since December 4

| Phase | Result |
|---|---|
| 25.9D-4 | Image processing/conversion: alpha compositing, RGB output, aspect-ratio bounds, finite positive limits, extreme-ratio and intermediate allocation guards, owned image cleanup. |
| 25.9D-5 | Image preparation and atomic output ownership; preserve caller-owned files and clean only owned outputs. |
| 25.9D-6 | Publishing lifecycle, interruption handling and prepared-image cleanup. |
| 25.9D-7 | Image selection, duplicate/alias handling, stale previews and publishing busy-state. |
| 25.9D-8 | Image pipeline regression; full suite reported 5,963 passed. |
| 25.9E | Publication history integrity, migration, atomic persistence, WordPress title/category metadata and validation. |
| 25.9F-1 | Credential deletion/recovery and sanitized application logging; full 6,202 passed. |
| 25.9F-2 | HTTPS validation, authenticated WordPress transport, remote previews, Facebook/Instagram URL validation; full 6,637 passed. |
| 25.9F-3 | Private application storage, logs and staged image permissions; full 6,797 passed. |
| 25.9F-4 | Architecture/dependency review complete; intentional provider error/receipt imports deferred; no code changes. |
| 25.9F-5 | Scoped static security/dependency review complete; pip check clean; no code changes. |
| 25.9G-1 | Startup and partial manual GUI verification completed; remaining GUI checks pending. |
| 25.9G-2 onward / H | Paused by developer before completing live diagnostics or publishing. |

### Deferred issues and verification limits

- Startup command is `python -m socialflow`; Linux SecretService keyring confirmed. Existing WordPress and Facebook accounts displayed, local publication history and three remote WordPress posts loaded, Trash empty, PNG/WebP selection and previews observed. This is partial GUI evidence, not release certification.
- WordPress tag retrieval shows a generic failure. Source rejects `X-WP-TotalPages: 0`; an empty catalog is a plausible cause, NOT confirmed. Diagnostic attempts failed or were interrupted due to terminal input/paste issues. No fix applied. Do not resume live diagnostics until developer approves.
- Settings navigation displays Accounts rather than a dedicated Settings page. Dedicated Settings implementation is deferred; no settings controls or scope approved beyond the need to address duplication.
- Instagram account creation and controlled live publication remain pending. Facebook-backed single-image Instagram publishing only; no external hosting, standalone upload, carousel/video/tag expansion approved. Preserve Facebook success on Instagram failure and do not automatically retry unconfirmed publication.
- Offline tests do not establish live API compatibility or Windows behavior. Security review was scoped, not a guarantee: concurrent hostile filesystem changes, ancestor symlinks, legacy file permissions, Windows ACLs, cross-process persistence locking, directory fsync and durable remote reconciliation remain limitations or deferred topics. Do not expand scope without approval.

### Refactoring roadmap (proposed order, not completed work)

| Phase | Scope |
|---|---|
| R1 | Audit actual source, responsibilities, complexity, duplication and dependency cycles; establish baseline. |
| R2 | Application composition/bootstrap; reduce MainContent dependency construction responsibilities. |
| R3 | PostsPage decomposition into cohesive workflows; reuse existing controllers. |
| R4 | Accounts operations and verification decomposition; preserve credential transaction semantics. |
| R5 | Investigate shared provider transport/contracts and intentional dependency boundaries. |
| R6 | Organize large test modules and shared fixtures without losing behavioral coverage. |
| R7 | Full regression, GUI checks as authorized, documentation and developer-approved integration. |

The order and extraction boundaries may change after audit. File length is an indicator, not a target or proof of poor design. No new features or unrelated bug fixes in structural batches. Live testing stays paused until explicitly resumed.

### Architecture constraints and verified candidates

- `src/socialflow/ui/main_content.py`: 768 lines, constructor 512 lines; investigate composition root extraction.
- `src/socialflow/modules/posts/views/posts_page.py`: 2,982 lines, constructor 526 lines; investigate cohesive publishing, remote posts, tags/categories, trash, media, history and lifecycle responsibilities.
- `src/socialflow/modules/accounts/views/accounts_page/operations.py`: 1,004 lines, `handle_update_account` 518 lines; preserve credential rollback, identity replacement and recovery.
- Preserve private storage helpers (POSIX directories 0700, files 0600, ownership/type/link checks), private rotating logs, staged image ownership, atomic JSON replacement, migration failure handling and WordPress metadata defaults.
- Preserve default TLS, redirect protection, finite timeouts, provider-specific HTTPS URL validation, remote preview bounds and stale reply guards. Do not weaken these through shared transport extraction.
- Keep credentials in keyring, cleanup journal identifiers only, identity-bound Instagram credentials and safe deletion. Do not assume every worker signal is sanitized; verify actual source.

The three size measurements above were checked against the archive. Comprehensive audit remains pending.

---

## 51. December 16, 2026 — Refactored architecture (Historical — superseded by December 17)

### Verified checkpoint

- Repository: [SocialFlow](https://github.com/damir-bubanovic/SocialFlow).
- Refactoring baseline: `ea647b3ec91f3bc37cc647e8ca6576db1ad9e09f`, on `feature/instagram-integration`. Baseline offline regression: 6,797 passed in 17.95s.
- Latest code checkpoint: `838b86cd7322a503e2b812e53a26a1530f89bb90` — `refactor(tests): split PublishingController tests by responsibility`.
- Branch: `refactor/code-maintainability`, tracking `origin/refactor/code-maintainability`; successful push and matching local/remote HEAD reported. Working tree clean before this documentation update.
- Final offline regression: **8,103 passed in 19.12s**, 1,306 more cases than baseline. Architecture/composition selection: 112 passed in 1.11s. Python 3.12.3; dependency check and Git diff checks passed.
- The supplied `SocialFlow_Python Pycharm(2).zip` was inspected: 1,060,444 bytes, 782 entries, CRC check passed; 775 Python files, including 347 production modules and 387 test modules (386 tracked plus one ignored local live-test module); six root Markdown documents. A ZIP is not independent proof of Git ancestry.
- All test results and Git state above are developer-reported terminal evidence. Documentation editing does not rerun tests, perform a live API request, merge branches or publish a release.

### Refactoring outcome

| Phase | Result |
|---|---|
| R1 | Baseline, dedicated branch and maintainability audit complete. |
| R2 | Extract credentials, storage, accounts, provider services, publishing, WordPress services and navigation construction from MainContent. |
| R3 | Decompose PostsPage into feature coordinators, narrow workflow contracts and page composition/wiring. |
| R4 | Separate account creation, update, removal, credential persistence and Facebook credential transactions; split verification context, credentials and feedback. |
| R5 | Consolidate HTTPS/Graph infrastructure, segregate WordPress client capabilities, share verification worker/controller lifecycle and extract publication execution responsibilities. |
| R6 | Reorganize 14 large test modules by behavior; preserve test/fixture definitions and production source. |
| R7 | Final offline regression, maintainability comparison, branch synchronization and branch ancestry audit complete; documentation updated here. Live validation and integration approval remain separate gates. |

The approved structural refactoring is closed for this checkpoint. Further improvement is possible, but module length alone is not a reason to reopen it. Scope remains behavior-preserving; no new platform functionality is implied by these changes.

### Current implementation map

All paths below are relative to `src/socialflow/`.

| Boundary | Current ownership |
|---|---|
| Composition | `application/composition/`: `credential_composition.py`, `storage_composition.py`, `account_composition.py`, `provider_composition.py`, `publishing_composition.py`, `post_publishing_composition.py`, `wordpress_composition.py`. |
| Shell | `ui/main_content.py` remains the integration root, delegating construction; `ui/navigation.py` encapsulates navigation with dynamic resolution. |
| Posts | `modules/posts/views/posts_page.py` is the page facade; `modules/posts/controllers/` owns available tags, WordPress categories, active/trashed remote posts, remote tags, media, editing, lifecycle, WordPress tag preparation and publishing coordinators. |
| Accounts | `modules/accounts/views/accounts_page/` retains page/layout/operations and focused creation, update, removal, credential persistence, Facebook credential transaction, verification context/credential/feedback modules. |
| Verification | Structural `VerificationController` contract, shared `BaseVerificationController` and `BaseVerificationWorker`; platform-specific controllers and workers remain. |
| Transport | `core/https_opener_factory.py`, `https_request_executor.py`, `http_timeout_validator.py`, `https_media_url_validator.py`; shared Graph transport, request validation, response parsing, errors and publication outcome classification. |
| WordPress | `modules/wordpress/api/wordpress_post_client.py` composes read, write, lifecycle and media contracts; concrete urllib adapter preserves full runtime capabilities. |
| Publishing | `modules/posts/services/publish_post.py` delegates planning, account execution and history recording; provider adapters and services remain feature-owned. |

### Publishing sequence and invariants

`PublishPost.execute` validates content, preparation configuration and duplicate accounts, resolves the operation snapshot once, creates an operation-local receipt tracker, and calls `PublicationExecutionPlanner.plan`. The immutable `PublicationExecutionPlan` records account order, assisted-mode state, resolved Facebook dependency and validation error without performing publication. `AccountPublicationExecutor` runs each account with context-aware routing, preparation, receipt handling and cleanup; `PublicationHistoryRecorder.record` persists successful remote outcomes and returns persistence failures separately. Progress callback failures are isolated. Assisted execution processes the required Facebook account first and returns results in original request order.

`core/graph_publication_outcome.py` supplies shared unknown-outcome classification for Graph publishing. Preserve provider-specific error mapping and request validation, remote receipts, dependency validation, no automatic retry after uncertain publication, independent outcomes and history/cleanup warnings. No provider API semantics or persistence format change is implied by extraction.

Preserve default TLS, redirect protection, finite timeout checks, trusted media URL policies and preview bounds; private POSIX storage and logs, atomic JSON replacement and image ownership; keyring-based secrets, identity-bound credential keys, cleanup journal identifiers and credential revision guards. Provider-specific contracts are retained where appropriate; avoid generic abstractions that weaken validation or change behavior.

### Maintainability and test preservation

| Metric | Baseline | Refactored |
|---|---:|---:|
| Production Python modules | 301 | 347 |
| Production source lines | 26,971 | 29,021 |
| Classes | 269 | 309 |
| Functions/methods | 1,007 | 1,159 |
| Largest production module | 2,982 | 755 |
| Largest production class | 2,863 | 705 |
| Longest production function/method | 526 | 208 |
| Production modules over 500 lines | 11 | 9 |
| Classes over 300 lines | 16 | 19 |
| Functions/methods over 100 lines | 25 | 25 |
| Functions/methods over 200 lines | 5 | 1 |
| MainContent module | 768 | 314 |
| PostsPage module | 2,982 | 677 |
| Accounts operations module | 1,004 | 288 |
| PublishPost module | 369 | 182 |
| PublishPost.execute | 268 | 87 |

R6 was a test-only reorganization from R5 checkpoint `b30e8d2` to `838b86c`:
334 → 386 tracked test modules; 113,477 → 114,133 test lines; largest module 7,369 → 1,539 lines; modules over 2,000 lines 9 → 0; modules over 1,000 lines 18 → 13. AST equivalence of 3,415 tracked test functions and 43 fixture definitions, production-source equivalence and full regression were reported PASS. The extra local-only test function accounts for the filesystem inventory of 3,416 functions. No cases were removed to improve the metrics. The 8,103 collected offline cases include parametrization.

Larger total source and test line counts are expected from explicit boundaries, new focused coverage and imports; this is not a claim that every class or method became smaller.

### Pending live verification and deferred scope

- Earlier Linux startup/GUI smoke evidence (before refactoring): SecretService keyring available, WordPress and Facebook accounts displayed, local history and three remote WordPress posts loaded, empty Trash, PNG/WebP selection and previews observed. This does not certify the refactored application.
- WordPress tag retrieval previously showed a generic failure. Rejection of `X-WP-TotalPages: 0` for an empty catalog is a hypothesis, not a confirmed cause; no fix has been made. Reproduce and inspect sanitized diagnostics before changing code.
- Settings navigation displays Accounts rather than a dedicated Settings page. Dedicated Settings UI remains deferred.
- Instagram account creation and live publication remain pending. The implemented runtime uses a Facebook-backed single-image workflow; no standalone upload/hosting, carousel, video, Instagram tag publishing or additional hosting backend is approved. A successful Facebook publication is not rolled back because Instagram fails. Never automatically retry an unconfirmed final publication.
- Live WordPress, Facebook and Instagram permissions, API acceptance and destination behavior still require verification. Windows validation and packaging remain pending.
- Scoped security review is not a security guarantee. Concurrent hostile filesystem changes, ancestor symlinks, legacy permissions, Windows ACLs, cross-process locking, directory fsync and durable remote reconciliation remain limits or deferred topics.

------------------------------------------------------------------------

## 52. December 17, 2026 — Shared icon and reusable widget architecture (Historical — superseded by December 18)

### Verified checkpoint

- Code: `ae984d2d7b062a39c1f88183e72843dd3788134e` (`feat(ui): finalize publish icons and notification color handling`).
- Branch: `refactor/code-maintainability`. Developer-reported push advanced origin from Documentation 024 (`82e25bc`) to `ae984d2`; subsequent fetch, status and full SHA comparisons confirmed a clean working tree and matching local/remote HEAD. This documentation revision is not yet committed or pushed.
- Latest offline regression: **8,521 passed in 19.50s**, versus 8,103 at the pre-UI refactoring checkpoint (+418 collected cases, including parametrization). All seven final Linux desktop visual checks were developer-confirmed.
- Source evidence: the December 17 archive `SocialFlow_Python Pycharm(2).zip` (1,086,109 bytes; 794 entries; CRC clean) contains 787 Python files: 353 under `src/` and 434 under `tests/`, including 391 `test_*.py` files (390 outside the local live-test tree). It includes six root Markdown documents and `pyproject.toml`. Archive counts are filesystem inventory, not verified Git tracking counts.
- This update reviews the supplied source and developer-reported terminal/GUI results; it does not rerun tests, independently query GitHub, perform a live publication, or certify Windows/release packaging.

### Reusable presentation infrastructure

All paths are relative to `src/socialflow/`.

| Boundary | Responsibility |
|---|---|
| `ui/icons/provider.py` | Owns the sole semantic-name-to-QtAwesome mapping (21 entries), default `QApplication.palette().color(QPalette.ColorRole.ButtonText)` at creation, optional explicit valid `QColor`, and 0.75 glyph scale. Unknown names/invalid colors raise `ValueError`. |
| `ui/icons/button.py` | `set_button_icon(button, name, size=18, *, color=None)` for `QAbstractButton`; validates positive logical size and applies icon and `QSize` without changing labels, enablement or signals. |
| `ui/icons/__init__.py` | Public `get_icon(name, *, color=None)` and `set_button_icon(...)` imports; other views do not need QtAwesome identifiers or imports. |
| `ui/widgets/password_visibility_button.py` | Reusable `QPushButton` for one `QLineEdit`: 32-pixel width, 16 × 16 logical icon, no button text, not a default action; masked by default, crossed eye for hidden and open eye for visible; action tooltip/accessibility name, explicit reset. |
| `ui/widgets/centered_icon_tab_bar.py` | `CenteredIconTabBar(QTabBar)` paints native tab shapes and a centered icon/label group using explicit rectangles and six-pixel spacing. Selected tab painted last; disabled icon mode respected; text-only tabs use native label drawing. Native tab selection, indices and signals retained. |
| `ui/widgets/__init__.py` | Public exports for both reusable widgets. |
| `ui/navigation.py` | Three existing primary tab identities and indices; 18 × 18 icons for Posts, Accounts, Settings. No change to page routing. |
| `ui/notification_widget.py` | Retains five severity-specific text/background/border styles; Dismiss icon matches foreground via `QColor`, resets to palette default on clear. |

Feature-specific widgets remain inside their feature modules; no provider, persistence or network dependencies belong in shared UI widgets. Keep the existing feature-first and coordinator architecture intact.

QtAwesome 1.4.2 is a direct runtime dependency pinned in `pyproject.toml`; QtPy is transitive (2.4.3 observed in the development environment). The initial manually drawn SVG paths and explicit pixmap/device-pixel-ratio rendering were replaced because visual clipping and maintenance were concerns. Keep one provider and one button helper instead of duplicated icon paths/rendering logic; do not add a new theme subsystem merely to refresh icons.

### Integration map

- Accounts: `account_form.py` (Discover Pages, Create account, reusable WordPress password toggle), `accounts_page/layout.py` (New account; redundant plus text removed), `accounts_page/page.py` (Save changes, Remove account, Verify connection). Reset visibility when loading/clearing an account and when leaving the WordPress platform. Loading and clearing continue to clear the application-password field; platform switch remasks it, not necessarily clears it. Facebook and Instagram token fields remain masked as before; no new token toggle is claimed.
- Posts: `posts_page.py` (New Post, Retry Failed), `post_editor.py` (Add category), `remote_posts_panel.py` (Browse WordPress Media, Save changes, Move to Trash), `tag_selector.py` (Add tag, Clear tags), `image_selector.py` (Add images, Clear images, dynamic Remove), `remote_trashed_posts_panel.py` (Refresh Trash, Restore as Draft), and `publish_button.py` (paper-plane Publish). Existing workflow enablement, labels, signals and provider behavior are preserved. Posts sub-tabs are not converted to the centered primary tab widget.
- Tests mirror `ui/icons/` and `ui/widgets/`; integration checks are in existing Accounts, Posts, navigation and notification test modules. Provider cases share one `ICON_NAMES` tuple and check render sizes 16/18/24/32, alpha content, margins, palette/explicit colors, errors and disabled mode. Widget tests cover toggling/reset, text preservation, accessible names, icon identity, independent controls, native selection, keyboard navigation, disabled tabs and basic rendering. Pixel margin tests do not establish full native-style/DPI/focus behavior on every OS.

### Live readiness and remaining limits

- Linux Mint desktop startup via `python -m socialflow` succeeded and the final icon GUI checks passed. The developer reported that the WordPress test site and admin login were accessible, and WordPress connection feedback was observed earlier in the app. Facebook and Instagram browser sessions were available. Browser login alone does not establish app credentials, required permissions, or destination identity; no current end-to-end remote publishing result is claimed.
- LT-1 has partial current evidence (startup and visual UI checks). Finish the remaining read-only startup/log, account/history/image and clean shutdown checks as needed on the synchronized checkpoint; then proceed to LT-2 account verification. Do not repeat completed refactoring or icon work.
- The reported WordPress tag retrieval failure remains unresolved. Empty catalog handling of `X-WP-TotalPages: 0` is an unconfirmed hypothesis; reproduce with sanitized diagnostics before changing code.
- The Settings tab has an icon but there is no dedicated Settings page. `MainContent._show_selected_page` handles Posts and Accounts only, so selecting Settings does not switch to a new page.
- Existing palette-based icons do not automatically refresh on runtime application palette changes. New icons use the current palette; restart after a system theme change if needed, provided Qt detects the new palette. A dedicated theme manager and dynamic icon refresh are deferred. Windows runtime, DPI/style differences and packaging/license-notice verification remain open.
- No new provider capability, credential storage format, API permissions, publication behavior or remote mutation is implied by visual icon changes. Preserve independent outcomes and never automatically retry an unconfirmed final publication.
- The earlier transport/storage/security boundaries and deferred limitations remain in force; offline tests are not a security guarantee or live provider sign-off.

## 53. December 18, 2026 — Field help, transient feedback and Facebook credential boundaries (Documentation 026) (Historical — superseded by December 19)

### Verified checkpoint

- Branch: `refactor/code-maintainability`; code commit `dfc5f29` — `feat(accounts): improve credential management and reusable UI feedback`.
- Developer-reported push advanced `72d3b49` to `dfc5f29`. Subsequent fetch, status and abbreviated SHA checks confirmed matching local/remote HEAD and a clean working tree. Commit scope: 74 files changed, 4,529 insertions and 475 deletions (including the generalized conversion service and its renamed test). Documentation 026 is prepared after this code commit; its own commit/push is pending.
- Full offline regression: **8,752 passed in 23.40s** with `tests/wordpress_live_test/` excluded; +231 collected cases compared with the Documentation 025 baseline of 8,521. The developer reported clean staged diff checks and no tracked local-only files.
- Source evidence: `SocialFlow_Python Pycharm(3).zip`, 1,125,043 bytes, 808 entries, CRC clean; 801 Python files (361 under `src/`, 440 under `tests/`), including 397 `test_*.py` files (396 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. Archive inventory is not a Git tracked-file count.
- This documentation review uses the supplied source and developer-reported tests, GUI checks and Git evidence. It does not rerun tests, independently query GitHub, perform a remote mutation, or certify Windows/release packaging.

### Reusable presentation infrastructure

All paths below are relative to `src/socialflow/`.

| Boundary | Responsibility |
|---|---|
| `ui/widgets/field_help.py` | Frozen `FieldHelp` content (tooltip, details, optional documentation URL); `FieldHelpButton` keyboard-focusable info icon and window-modal read-only dialog; `FieldHelpLabel` pairs field label and button. Details are explicitly plain text and selectable; optional documentation action opens a valid HTTPS URL with a host supplied by feature code, not input. |
| `ui/widgets/styled_tooltip.py` | `set_styled_tooltip(widget, text, *, hint=None)` escapes input before forming Qt rich text and applies palette window/window-text/mid styling once without discarding existing widget stylesheet. Hint is smaller/italic, no extra blank paragraph. Styling is palette-based, not a new dynamic theme engine. |
| `modules/accounts/views/account_field_help.py` | Owns the nine feature-specific help definitions (shared two, WordPress three, Facebook four). AccountForm uses `FieldHelpLabel` and buddies. Keep help content here, reusable rendering in shared UI; no provider/network or form-specific logic in the shared widget. |
| `ui/widgets/password_visibility_button.py` | Generalizes the existing masked-input control with configurable `secret_name`, accessible action text, `password_input` access and a `visibility_changed` signal. Reused for WordPress and Facebook User tokens. |
| `ui/widgets/sensitive_text_copy_button.py` | Observes visibility, text and input enablement; copies only revealed, enabled, nonblank secret; checkmark feedback via a 1,500 ms single-shot timer. `getattr` and Shiboken `isValid` guard partial construction/Qt destruction and queued events; no secret logging. No clipboard timer that overwrites user clipboard content. |
| `ui/notification_appearance.py` | Immutable `NotificationAppearance` and severity map (foreground/background/border/semantic icon), shared rendering through the existing icon provider. |
| `ui/notification_dismissal.py` | Single shared severity-to-timeout mapping, `NotificationDismissalTimer` wraps a precise single-shot Qt timer; stops prior timer on restart, progress has no timeout. |
| `ui/notification_widget.py` | Structured app-wide Notification display: severity icon, title/message and dismiss action; owns its own timer and clear/reset. |
| `ui/widgets/inline_notification.py` | `InlineNotificationWidget` renders one plain-text message with severity icon, accessible dismiss X and independent shared-policy timer. Clears display non-virtually during construction to avoid invoking partially initialized subclasses. |
| `modules/accounts/views/account_status.py` | Extends InlineNotificationWidget with domain-specific status messages and `VerificationStatusContext`; increments presentation generation and invalidates prior ownership on presentation or clear, including timer/manual dismissal. |
| `modules/accounts/views/accounts_page/verification_feedback.py` | Retains account selection, account existence, credential-revision and presentation-generation guards; safe provider-specific messages for rejected Facebook access. Reads authoritative revision instead of trusting queued event revision. |

The shared icon provider supplies semantic `info`, `copy`, `close`, and `status-*` names alongside the existing action icons. No additional runtime dependency was introduced. Qt/PySide/Shiboken integration is verified by the reported offline and Linux GUI checks, not by cross-platform lifecycle certification.

### Facebook credential data and control flow

| Credential | Stable key | Consumer |
|---|---|---|
| Page access token | `facebook:<account UUID>:page_access_token` | FacebookConnectionVerifier and FacebookPublisher; selected from discovery result. Existing publishing key remains unchanged. |
| User access token | `facebook:<account UUID>:user_access_token` | Account form restore and subsequent User-initiated Page discovery. Not substituted for the publishing token. |

`FacebookCredentialKeys`, `GetFacebookCredentials`, `SaveFacebookCredentials` and `DeleteFacebookCredentials` expose separate operations for the two secrets. The existing CredentialStore abstraction and platform keyring implementation remain responsible for actual secrets, with credential revision tracking and guarded pending-cleanup behavior in composed application services. Keys are not token values. Account metadata remains separate; no new secret-bearing JSON fields, database, app secret or OAuth exchange/refresh service was added.

- AccountForm clears transient discovery results/selected token and resets the User token display on selection or platform changes. Saved complete Page metadata produces a disabled `Saved: ...` placeholder, not a fake discovery result. The User token is retained in the form after discovery and is remasked; discovery actions disable both input and reveal/copy interaction while running.
- `AccountsPage._load_facebook_user_token` reads the saved User token through `GetFacebookCredentials.get_user_access_token`; selection/discovery-context/platform checks and a non-empty-input guard prevent overwriting a newer edit or wrong account. Retrieval failure is a safe inline warning. Restore explicitly remasks the real value.
- `AccountCreationCoordinator` / `AccountUpdateCoordinator` and `credential_persistence.py` persist a nonblank User token on explicit create/save after metadata and selected Page credential handling. Empty input is a no-op (preserves previous value); no validation that the stored User token is still usable is inferred. Existing Page transaction/rollback behavior is retained. User-token storage failure is reported as partial success with a warning and leaves the saved publishing account intact.
- Verification revisions remain scoped to the publishing credential, not inferred from the separately stored discovery token. A successful restore of the discovery token does not constitute a verified Page.

### Read-only preflight and publishing outcomes

`modules/facebook/auth/facebook_page_access.py` defines `FacebookPageAccessError` and `require_facebook_page_access`. The helper requires a decimal ASCII Page ID, nonblank token, a dictionary response to `GET /me?fields=id,name`, and exact matching `id`. Token transport uses the existing Graph client and its credential-handling boundary. Both `FacebookConnectionVerifier` and `FacebookPublishingService.require_page_access` delegate to this helper. The verifier distinguishes transient API rejection/unreachable, invalid credentials/permissions and other identity/configuration errors without exposing raw diagnostics.

`FacebookPublisher.publish` performs configuration/post validation and reads the Page key, then invokes the preflight **before** calling text, photo or multiple-photo publishing operations. If preflight fails, no photo upload/feed write occurs for that account. It is an identity/access check, not an introspection of expiry timestamps or guarantee of later write permission. Direct low-level service calls have their own request validation; the application-level publishing adapter is the preflight boundary. Provider version configuration remains `v24.0` in composition; no version bump is implied by the Meta browser tools.

`ErrorClassifier` recognizes `FacebookPageAccessError` as permanent/configuration failure; `PublishingErrorFormatter.credential_message` produces sanitized guidance for confirmed credential failure and Graph codes 190, 10 and 200. `PublishingCoordinator` deduplicates credential guidance in aggregate notifications. Preflight read failures must not be conflated with uncertainty after final write: existing PublicationOutcomeUnknownError and retry eligibility rules preserve the distinction. The Posts result display remains separate from transient notification expiry. Facebook-assisted Instagram dependency/receipt rules and album cleanup behavior are unchanged.

### Recoverable credential lifecycle

- `RemoveAccountWithCredentialCleanup` journals both Facebook keys before metadata removal; deletes credentials and removes each completed journal entry. Startup recovery rechecks account identity/provider before deleting; active credentials are preserved.
- `UpdateAccountWithCredentialCleanup` replaces `UpdateAccountWithInstagramCleanup`, generalizing conversion cleanup to source Facebook and Instagram. Record obsolete keys before the metadata update; if update raises, inspect persisted metadata before clearing cleanup intent. On successful update, remove obsolete credentials and journal entries; partial cleanup raises `AccountConversionCleanupIncompleteError` and leaves recovery intent. Normal account composition supplies this service; legacy direct-coordinator fallbacks still handle immediate cleanup without identical journaling guarantees. Conversion from WordPress is outside this new generalized source-provider coverage.
- `JsonPendingCredentialCleanupRepository` accepts both valid Facebook credential key types, continues validating canonical UUID/platform/type, rejects malformed/duplicate entries, and stores only cleanup keys in private JSON (no secrets). Storage lifecycle tests cover failure/recovery and avoid deletion of current-provider credentials. This is recoverable sequencing, not a cross-repository atomic transaction.

### Live readiness and remaining limits

- WordPress and Facebook account setup/connection verification were developer-reported successful in the live test environment. The developer also confirmed the revised tooltips, notifications, saved Page display, and restored masked Facebook User token with reveal/copy behavior in the Linux desktop app. These are connection/UI checks, not end-to-end live publication results. No credentials, account-specific identifiers or raw provider responses are recorded here.
- Facebook access checks run on user-requested Verify connection and as a read-only preflight immediately before Facebook publishing. There is no background token-expiration calendar, proactive days-before-expiry notification, automatic token refresh, or guaranteed permanent token. A successful Page identity check is not proof every publishing permission is available or will remain valid. Discovery validates the User token independently; a saved User token can still be expired even when the Page token works.
- The current field help covers WordPress credentials and Facebook discovery/renewal for an already registered Meta app. A full app-registration/use-case/permission-review walkthrough and Instagram-specific field help are not completed. Meta UI, token types, lifetimes and permission requirements may vary; consult the provider's tools/documentation and verify the actual token type and validity rather than assume the tokens are interchangeable. No app secret is needed in the SocialFlow account form.
- The prior WordPress tag retrieval issue remains unresolved; reproduce with sanitized diagnostics before changing code. The empty-catalog header hypothesis is not verified. Instagram professional account configuration/permissions and hosted-media/publication checks remain outstanding. No new live published content is evidenced.
- Settings still has no dedicated page. Runtime theme refresh, cross-platform runtime/DPI verification, packaging and license notices remain deferred. The established storage, network and publication-outcome safety boundaries remain in force; offline tests are not live-provider sign-off.

------------------------------------------------------------------------

## 54. December 19, 2026 — Instagram discovery, credential lifecycle and test isolation (Documentation 027) (Historical — superseded by December 28)

### Verified development checkpoint

- Working branch: `refactor/code-maintainability`. The latest code and Documentation 027 are prepared for review and commit; no new commit SHA, push, clean working-tree state or remote synchronization is claimed.
- Developer-reported final offline regression: **8,954 passed in 42.51s**, excluding `tests/wordpress_live_test/`, with isolated data directories and headless Qt. `git diff --check` returned no output. The account-view regression passed **1,639 tests in 10.24s** after the final validation fix.
- Comparison: Documentation 026 recorded 8,752 collected passing cases; this checkpoint records 202 more. The pre-final-review milestone was 8,946 passed in 42.57s; the validation fix added eight cases.
- Source evidence: the December 19 archive `SocialFlow_Python Pycharm(6).zip` (1,174,089 bytes; 827 entries; CRC clean) contained 820 Python files (372 under `src/`, 448 under `tests/`), including 404 `test_*.py` files (403 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. All Python source in that archive parsed successfully. The final validation fix and its existing-test adjustment were made locally after this archive; their regression results are developer-reported. Archive counts are not Git tracked-file counts.
- This update uses the reviewed source and developer-reported test and GUI evidence; it does not independently rerun the full suite, query the current remote branch, perform a remote mutation, or certify Windows/release packaging.

### Discovery composition and boundaries

- `application/composition/provider_composition.py` builds the Instagram Graph client, connection verifier and `InstagramAccountDiscoveryService`; `ui/main_content.py` injects the service into AccountsPage. UI widgets do not perform HTTP requests or directly implement keyring persistence.
- `modules/instagram/services/instagram_account_discovery_service.py` performs a bounded `me/accounts` GET against the versioned Facebook Graph endpoint using the supplied Meta User credential. `mappers/instagram_account_parser.py` validates the response, skips Pages without a linked account, rejects malformed/duplicate linked identities, and creates `models/DiscoveredInstagramAccount` values. The token is omitted from repr/comparison; no secret is part of account metadata. One response page is currently supported.
- `modules/accounts/workers/base_discovery_worker.py` and `controllers/base_discovery_controller.py` share execution, sanitized outcomes, QThread ownership and shutdown. Facebook and Instagram keep separate concrete worker/controller classes and provider-specific discovery services. The worker releases its User-token reference before emitting a result/error; the form retains a discovery credential only in its applicable context.
- `accounts_page/instagram_discovery.py` coordinates request state, notifications and result acceptance. Account identity, platform and discovery generation guard stale completion; running state gates discovery controls. Inline result feedback is generation-guarded against newer status presentations. Page shutdown waits for active discovery, and the Instagram context is invalidated first.
- AccountForm retains non-secret saved Instagram configuration independently of the temporary discovery list. The label is derived only when current normalized metadata matches the saved complete identity. The placeholder uses no credential item data. Editing user token/account/platform invalidates applicable temporary state; identity-bound restored/discovered publishing credentials are cleared when the remote ID changes.

### Secrets, storage and recovery

| Credential | Key shape | Purpose |
|---|---|---|
| Instagram publishing | `instagram:<account UUID>:<Instagram User ID>:access_token` | Read-only verification and publication. |
| Instagram discovery | `instagram:<account UUID>:user_access_token` | Optional User-token discovery. |
| Instagram legacy | `instagram:<account UUID>:access_token` | Compatibility/migration/cleanup only; not normal publishing lookup. |

`InstagramCredentialKeys` defines the keys. `SaveInstagramCredentials`, `GetInstagramCredentials` and `DeleteInstagramCredentials` own the operations through the credential-store abstraction. Actual bearer values remain in the OS credential backend, not JSON. AccountCredentialPersistence and the creation/update coordinators capture the optional User token before clearing sensitive inputs and persist it separately after successful applicable metadata/publishing-token operations. Missing or unchanged User tokens do not overwrite saved values. A User-token save failure is reported without rolling back an already saved account/publishing credential. The restore workflow checks account, platform, generation and newer input before applying values.

Removal and conversion use `account_cleanup_keys` to enumerate applicable legacy, identity-bound and User-token keys. The JSON cleanup journal validates only key shapes and writes no secrets. Normal composition records cleanup intents before metadata changes; startup recovery preserves active account-scoped keys and the active identity-bound publishing key. The dedicated identity replacement workflow stages the new identity key, retains cleanup intent on uncertainty and discards obsolete credentials after successful metadata change; an account-scoped User token is not bound to the changed remote ID. These are recoverable operations, not a distributed atomic transaction.

### Connection/publishing boundary and final review

- Instagram Graph GET uses the bearer Authorization header and validated path/query inputs. The shared `require_instagram_account_access` routine checks a complete numeric ASCII ID, nonblank credential and matching response ID; the connection verifier maps provider auth and transport failures to safe statuses.
- `InstagramPublisher` uses that check before resolving the image URL and writing Instagram media. The preflight does not certify every write permission. ErrorClassifier and PublishingErrorFormatter distinguish access errors and known auth/permission rejections from uncertain publication outcomes. Existing retry/dependency/receipt contracts still apply.
- CR-1: the creation coordinator and update coordinator validate the target Instagram configuration when a publishing credential is supplied, before metadata mutation or provider cleanup. Existing Instagram updates continue to require a valid ID even without a new token. The check runs after sensitive-input extraction/clearing and before persistence. Non-publishing draft creation/conversion remains supported; no token is written for an incomplete identity. The low-level key generator still rejects invalid identity keys independently.
- Keep shared discovery and field-help components focused. The earlier saved-token/user-token UI and composition typing changes do not introduce new runtime dependencies.

### Test isolation boundary

`tests/conftest.py` provides a function-scoped autouse fixture. It sets `XDG_DATA_HOME` and `LOCALAPPDATA` to the current test's temporary directory, asserts `data_directory()` resolves within it, and monkeypatches keyring get/set/delete to a test-local in-memory mapping. Missing deletion mimics keyring's PasswordDeleteError path. `tests/infrastructure/test_test_isolation.py` verifies separate test state and delete behavior. The shell-level temporary data home is applied before pytest starts, protecting early data-path resolution; do not rely solely on a per-test fixture for collection-time code. The keyring patch is not a general network sandbox; exclude `tests/wordpress_live_test/` and continue using fake transports for offline tests.

### Live readiness and remaining limits

- The developer verified WordPress, Facebook and Instagram account connections in the Linux desktop application, including after restarting. Instagram's existing manual configuration, saved-account label and masked publishing token were observed working. The discovery User-token input was empty because the developer had never supplied one; this is expected behavior and is not a failed credential restore.
- Discovery, separate User-token persistence and restoration have automated coverage. A live discovery/selection/save/restart round-trip with an actual User token is not evidenced. The developer elected to proceed with the code/documentation checkpoint without requiring that live gate or a new live publication first.
- Successful connection verification is read-only identity/access evidence, not proof of all publishing permissions or future token validity. Credential errors are surfaced during explicit verification, discovery or publishing; no background expiration scheduler, proactive days-before-expiry notification, automatic refresh or permanent-token guarantee is implemented.
- Current Instagram publishing is single-image, through the existing configured hosting boundary (Facebook-assisted in the current desktop composition). Confirm a successful Facebook receipt and hosted media before attempting assisted Instagram publication. No new live publication, edit or destructive provider operation is evidenced by this checkpoint.
- Discovery is bounded to one response batch (default 25 Pages, configurable up to 100 through the service); pagination is not implemented. A discarded discovery request may leave a global progress notification visible until dismissed/replaced. Its late account results are rejected, and controls are restored when the worker finishes.
- The previously reported WordPress tag retrieval issue remains open; reproduce with sanitized diagnostics before changes. Settings, runtime theme refresh, cross-platform runtime/DPI checks, packaging and license notices remain deferred. Do not equate this development checkpoint with release readiness or a merge to main.

------------------------------------------------------------------------

## 55. December 28, 2026 — Rich-text representation, editor appearance and offline destination preview architecture (Documentation 028) (Historical — superseded by January 1, 2027)

### WordPress selection and layout

UrllibWordPressTagClient and UrllibWordPressCategoryClient recognize the valid empty first-page/zero-total case while preserving bounded and consistent pagination checks. Posts components TagSelector and RemoteCategorySelector present checkable compact menus and selected-name summaries; the category selector retains ID-based hierarchy. WordPressCategoryDialog and its coordinator handle prefilled creation and parent choice; keep remote API calls in the provider boundary. Selection-driven retry invalidation remains separate from programmatic restoration. The composer scroll area contains the left editing column; the publishing column remains separate. Startup uses showMaximized(), not hard-coded monitor coordinates.

### Rich-text model and persistence

- modules/posts/models/rich_text_document.py: immutable versioned RichTextDocument with plain text and HTML; Post.rich_text is optional, and its plain text must match Post.text. Keep Post.text as the canonical compatibility projection. Old publication records without rich text remain valid.
- publication_serializer.py and json_publication_repository.py retain the optional nested rich-text field across persistence/reload. No new database or migration framework.
- PostEditor uses QTextEdit, with RichTextToolbar for deliberate persistent edits and plain-text paste. rich_text_editor_document.py captures only actual document formatting (not syntax highlighting); unformatted text uses the legacy path. Restoration renders supported content, preflights a temporary document and checks text round-trip before replacing the editor. PostsPage reports invalid restoration without silently discarding user work.
- Actual content/formatting changes invalidate retry eligibility where required; changing editor-only visual preferences does not. Do not mix syntax highlighter layout formats with persistent character formats.

### Rendering services and destination boundary

modules/posts/services/rich_text_html_parser.py parses the supported document body into a constrained tree, validates visible-text consistency, rejects unsupported/malformed structures and bounds nesting. rich_text_formatting.py interprets allowed formatting and link attributes; HTTP(S) links without credentials are supported. rich_text_inline_renderer.py and rich_text_html_renderer.py generate escaped, constrained semantic HTML and allowed style attributes. Do not transmit raw Qt rich HTML directly as newly formatted publish content.

modules/wordpress/mappers/wordpress_rich_text_renderer.py generates native Gutenberg blocks for supported paragraph/heading/list structures and Custom HTML blocks for unsupported native alignment/structure combinations. The shared render_wordpress_post_content(post) helper validates rich text and returns the legacy text unchanged for plain posts. The WordPress publisher and preview use it; Posts never imports the WordPress implementation.

rich_text_plain_renderer.py provides render_post_plain_text(post) for Facebook and Instagram. It retains original text when no projection is required, renders list markers/numbering, nesting and link targets when needed, and validates rich-text consistency. Both adapters use it before provider writes. instagram_caption_validator.py is reused by the adapter, Instagram publishing service and preview service; the 2,200-character bound applies to the actual converted caption. The original rich document remains available in local history, including Facebook-assisted Instagram operations. Do not use decorative Unicode alphabets as a rich-text substitute.

### Editor appearance settings

LanguageAppearancePreferences and LanguageIdentificationMode store validated mode and English/Croatian family names (defaults: colored underline; Sans Serif and Serif). JsonLanguageAppearanceRepository loads version-1 JSON, uses private storage and atomic replacement, supplies defaults when missing and rejects malformed/unsupported data. AppPaths.language_appearance_file identifies language_appearance.json. Malformed settings fall back with a user notification rather than silently overwrite on load; explicit successful save is the persistence boundary.

ui/settings_page.py owns controls, preview and save-request signal; MainContent owns repository composition and preference propagation to PostEditor, and MainWindow forwards settings notifications through the shared notification manager. ui/text_font_catalog.py filters text-capable families using Latin coverage including Croatian letters. Previously saved unavailable families are shown as such and use generic fallbacks. ParagraphLanguageHighlighter uses QSyntaxHighlighter overlays per text fragment, preserves explicit manual font and underline choices and retains paragraph language states. Unknown language receives no automatic formatting. Applying appearance preferences blocks editor signals during rehighlight so it does not invalidate retry context. Raw Qt HTML can contain block-state metadata; safe renderers exclude it from the published output.

### Offline preview composition

application/destination_preview_service.py builds an immutable DestinationContentPreview (destination, content, title, HTML/conversion flags, caption limit/error, warning tuple and source image attachments). Application layer may call provider renderers; Posts UI receives an injected callable from MainContent. PostEditor.preview_requested emits the current Post; PostsPage builds the three previews, handles rendering errors with a safe notification, opens a modal DestinationPreviewDialog and preserves draft/retry state. No provider account, network access, image preparation/upload or publication call is needed.

DestinationPreviewPanel uses OfflinePreviewBrowser (read-only, links not opened, resource loading blocked) and plain-text labels for title, notes and warnings. WordPress rich text uses HTML display; legacy text and the two plain-text destinations display literally. Instagram length/error is separate from local content warnings. These checks are advisory and not a replacement for publisher validation. DestinationPreviewImageGallery uses the shared image_thumbnail.load_image_thumbnail also used by ImageSelector: dimension/pixel limits, aspect-preserving decode, null pixmap on failure. The gallery is horizontal, bounded in height, displays selected originals with filenames, and hides when empty. It does not expose removal controls or fetch remotely hosted previews.

### Verified checkpoint

- Code commit: 495275896ff4db70b59c8a5c014ad31016644690, branch refactor/code-maintainability. Developer-reported push advanced origin from d02a088 to 4952758; subsequent fetch and local/remote SHA comparison matched, with a clean working tree.
- Full isolated offline regression: **9,811 passed in 48.03s**, versus 8,954 at Documentation 027 (+857) and 9,744 before destination previews (+67). The code commit contains 89 changed files (45 modified, 44 new), 12,230 insertions and 193 deletions. Staged whitespace check was clean and local-only files were not tracked. These are developer-reported command results, not an independently repeated suite or remote audit.
- Documentation 028 is prepared against that source checkpoint. Its commit and push are not yet claimed. No merge to main, release, packaging or Windows-runtime validation is claimed.

### Live evidence and remaining verification

- Linux Mint desktop: developer reports improved maximized startup and composer layout, matching tag/category selection UX, tag creation reflected on WordPress, publication with title/content/tags/category and image, and visible rich formatting on the destination WordPress site. Settings changes persisted across restart; language-specific font highlighting and the destination preview (including warnings and selected images) were live verified in the desktop app.
- A WordPress theme, installed fonts, editor version and server-side content sanitization can change final rendering. Preview is a local approximation, not a remote theme preview; successful formatted publication does not certify every style on every theme or editor. No new remote edit/Trash/Restore verification is asserted in this milestone.
- Prior all-three account connection verification remains read-only evidence. Facebook and Instagram plain-text projection and assisted publishing have offline coverage; actual Facebook Page and Instagram publication, remote receipts and hosted-media availability remain to be tested. The separate Instagram discovery User-token round-trip remains unverified live.
- Retain the existing identity-bound credential, unknown-outcome, independent result, dependency-aware retry and safe-shutdown contracts. No automatic token rotation, new provider, standalone Instagram hosting, carousel/video, new packaging framework or runtime theme refresh was introduced.
- Next: controlled Facebook text/single-image/2–10-image album checks; then Facebook-assisted Instagram with one selected Facebook account and one image, followed by partial outcomes, history/restart and safe shutdown checks as appropriate. Confirm designated test destinations and obtain approval before remote writes. Never retry an unconfirmed outcome without verification. Main integration requires a fresh remote ancestry review and separate approval.

------------------------------------------------------------------------

## 56. January 1, 2027 — Publication diagnostics and inline status architecture (Documentation 029)

### Facebook permission resolution and safe diagnostics

The existing account help already names `pages_show_list`, `pages_read_engagement` and `pages_manage_posts`; an existing account-view test checks the latter. The user must grant the required permissions to the intended Page and have permission to create Page content. `CREATE_CONTENT` is a Page-level task, not a token-scope checkbox. Read-only Verify connection checks Page access/identity; it does not establish that all publishing permissions were granted. Changing the Explorer selection alone cannot update a credential already stored in the application. Renew the User token, authorize the intended Page, rediscover/select it and save the updated Page credential through the existing account workflow. Keep credentials identity-bound and separate; never print them or raw provider responses.

The Facebook publishing service now logs a fixed operation label and numeric HTTP status, Graph code and subcode (when available) for caught `FacebookApiError` failures in pre-publication `GET /me` and photo publication `POST /PAGE_ID/photos`. The literal `PAGE_ID` is a placeholder, not a real identifier. The logging is diagnostic only; the original error propagation and published-photo unknown-outcome conversion remain unchanged. No token, Page ID, file path, caption, URL or raw provider response is emitted by these new messages. Text/feed and other operations did not receive additional diagnostic logging in this milestone.

### Notification composition and lifecycle

- `modules/posts/components/publish_status.py`: `PublishStatus` extends the existing `ui/widgets/inline_notification.py` `InlineNotificationWidget`, replacing the plain QLabel design. It does not duplicate appearance, icon, X button or timer code. The base widget uses `ui/notification_appearance.py` and `NotificationDismissalTimer` from `ui/notification_dismissal.py`; plain-text wrapped labels remain the presentation boundary. `set_text(text, *, severity=NotificationSeverity.PROGRESS)`, `show_success()`, `show_error()`, `show_results()` and `clear_status()` are the component API; inherited `text()` keeps existing readers compatible.
- `_show_status()` delegates to `show_notification()`, stops its timer for non-auto-dismiss statuses, and hides the dismiss button for progress. New status replaces old text and cancels the previous timer through the shared widget; `clear_status()` delegates to `clear_notification()`, which stops the timer and hides/clears the widget. Success auto-dismisses according to the existing shared 10-second policy. Other global notifications retain their existing policy (including warning/error timeouts); the per-account result intentionally remains persistent for warnings/errors.
- `show_results()` builds credential-safe per-account lines, distinguishing Published, Failed and Unconfirmed. Successful publications with local history/storage or resource-cleanup problems show warnings. A confirmed failure takes precedence over warnings; otherwise any unconfirmed outcome or persistence/cleanup error selects warning, and clean success selects success. Empty results clear the inline widget; the publishing coordinator separately emits the aggregate outcome-unavailable notification.
- `modules/posts/controllers/publishing_coordinator.py`: publishing progress uses the new lowercase `set_text()` API; the extra blocked Instagram selective-retry explanation preserves error severity. Existing aggregate notifications, history refresh, request/result tracking and dependency-aware retry rules remain separate from visual dismissal.
- `modules/posts/controllers/wordpress_tag_preparation_coordinator.py`: progress stays progress; rejected tag authorization has warning severity; missing preparation/creation services and preparation/creation errors have error severity. The existing confirmation, error propagation, cancellation and pending-worker rules remain unchanged.
- `modules/posts/views/posts_page.py`: the New Post button now routes through `_start_new_post()`, checking `PublishingCoordinator.is_busy()` before calling `PostEditor.new_post()`, invalidating retry and clearing the status. The previous redundant button-to-retry-signal connection was removed. Manual visual dismissal intentionally does not touch the coordinator or local publication repository.

| Publishing feedback | Appearance and lifetime |
|---|---|
| In progress | Shared neutral/grey progress appearance; no X button and no automatic dismissal |
| All accounts succeed without warnings | Shared green success appearance; one X dismisses the whole result; automatically cleared using the existing 10-second success policy |
| Confirmed failure (including mixed results) | Red error appearance; persists until explicitly dismissed or reset |
| Unconfirmed outcome, local history failure or resource-cleanup warning without a confirmed failure | Amber warning appearance; persists until explicitly dismissed or reset |

Each completed request displays a single styled box with one line per account (not a separate timer or X for each account). The result widget and the separate aggregate application notification retain their own lifecycle. Dismissing feedback changes its presentation only: it does not delete publication history, reinterpret an outcome or invalidate retry eligibility. New Post, when the workflow is idle, clears the draft and status and explicitly discards the previous retry context while retaining the existing account selection. A busy guard prevents New Post from clearing active publishing or WordPress tag-preparation work. Replacing a message cancels the previous dismissal timer, so a stale success timer cannot erase new progress or warnings.

### Instagram hosting boundary retained

The existing composition creates a Facebook-assisted Instagram provider around a successful Facebook photo receipt, verifies account identity, resolves a trusted Facebook-hosted image URL and uses Instagram's media-container workflow. The selected destination dependency and one-image validation remain in place. A future alternative `InstagramImageUrlProvider` would need an explicitly approved hosting, credential, availability and cleanup/lifetime design; no fallback hosting, implicit Facebook post, or unapproved remote mutation was added.

### Verified checkpoint

- Branch: `refactor/code-maintainability`. The previous documentation commit `60d6c74` (`docs: update project documentation 028`) was confirmed at HEAD and origin before this milestone's code commit.
- Code commit: `0d5e96217a511ea6460034d17169afb76667b673` (`fix: improve publishing diagnostics and notification lifecycle`). The developer reported a successful push advancing origin from `60d6c74` to `0d5e962`, followed by fetch, matching local/origin full SHA values and a clean branch status.
- Full protected offline regression: **9,817 passed in 48.56s**, versus 9,811 in 48.03s at Documentation 028 (+6). Focused developer-reported runs were 500 passed in 0.59s (Facebook diagnostics), 380 passed in 4.17s (status dismissal/reset), 445 passed in 4.83s (styled notifications), and 445 passed in 5.06s after the lowercase method rename.
- Code commit: seven modified Python files, 292 insertions and 51 deletions; six new component tests and an extended existing PostsPage test. The developer reported a clean staged whitespace check, no staged Markdown and no tracking of the private agent instructions or local live-test tree. These test, live and Git results are developer-reported; the supplied source archive was independently inspected and syntax-checked, but the live calls, test suite and remote Git operations were not independently repeated.
- Documentation 029 is prepared against that verified source checkpoint; its own commit and push are not yet claimed. No merge to main, release, packaging or Windows-runtime validation is claimed.

### Live evidence and remaining verification

- Linux Mint, previously verified: WordPress publication with title, text, selected tags/category, image and rich formatting; improved composer layout, language appearance preference persistence and offline previews (advisory rather than exact remote appearance).
- Facebook: connection verification initially succeeded while a single-image-with-text publication failed with the application's insufficient-permissions message. The permission selection omitted `pages_manage_posts`. After obtaining an appropriately authorized User token, reselecting/saving the same Page and verifying the connection, the developer reported successful text with one image, text-only and multiple-image publication. The precise Graph error code/subcode from the original failure was not captured; the missing permission and successful credential renewal are the observed resolution. The exact number of images in the successful multiple-image test was not specified; the supported 2–10 image range is not a claim that every count was live tested.
- Instagram: the developer reported successful single-image publication with Facebook and Instagram selected together. Selecting Instagram alone was rejected before publication because the current desktop Facebook-assisted route requires exactly one selected Facebook Page. This is an intentional current dependency, not a general requirement that Instagram content must also be posted on Facebook. Independent image hosting is a deferred enhancement.
- Publishing feedback: the developer reported that stale success messages disappeared after the dismissal/reset fix and confirmed the styled notification worked in the desktop app. The focused and full offline suites cover the implemented timing, visual state, manual dismissal, reset and severity behavior. No live failure or unconfirmed-outcome dismissal test is claimed.
- Still pending: a deliberate all-three-destinations simultaneous test, partial success/safe retry (including Facebook-assisted dependencies and uncertain outcomes), local history/restart/shutdown checks, additional WordPress remote edit/Trash/Restore verification and the separate Instagram discovery User-token round-trip. No automatic credential rotation, independent hosting, Instagram carousel/video, runtime theme refresh, Windows/DPI certification, release packaging or main merge was introduced.
- Continue user-led live testing with designated test destinations and read-only checks first; obtain approval before remote writes or destructive operations. Never retry a potentially completed remote operation without verifying its outcome. Main integration requires a fresh remote ancestry review and separate approval.