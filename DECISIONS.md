# SocialFlow --- Architecture Decisions

> **Current checkpoint — January 1, 2027 (Documentation 029):** WordPress publishing (including rich formatting), Facebook Page text/single-image/multiple-image publishing and Facebook-assisted single-image Instagram publishing are live verified in the developer's Linux Mint checkout. Missing Facebook publishing permission was resolved by renewing the authorized token; sanitized publishing diagnostics and styled, dismissible per-account publishing feedback are implemented. **9,817 offline tests passed in 48.56s.** Code commit 0d5e962 is synchronized with origin on refactor/code-maintainability; Documentation 029 is prepared and its commit/push is pending. The January 1 section at the end of this document is authoritative; older dated checkpoints and original planning sections are historical.

**Historical decisions:** ADR-072 through ADR-076 record the October 31, 2026 WordPress scope and verification handoff.


## Purpose

This document records significant technical and development decisions
for SocialFlow.

`ARCHITECTURE.md` describes the current system design. This document
records important decisions behind that design so future development
does not lose the reasoning that established the project direction.

Decisions may be revised when requirements or external platform
capabilities change. When that happens, the existing decision should
remain documented and a new decision should record the change.

------------------------------------------------------------------------

## ADR-001 --- Python as the Primary Language

**Status:** Accepted

### Decision

SocialFlow will be developed primarily in Python.

The initial development environment uses Python 3.12.

### Context

SocialFlow is a desktop application that requires:

-   cross-platform support;
-   HTTP API integrations;
-   image processing;
-   local persistence;
-   background operations;
-   automated testing;
-   application packaging.

Python provides mature libraries for these requirements and is already
available in the development environment.

### Alternatives Considered

-   PHP / Laravel
-   Java
-   C#
-   JavaScript / TypeScript with Electron

### Consequences

The project can use a single primary language for the application logic,
platform integrations, image processing, persistence, and desktop UI.

------------------------------------------------------------------------

## ADR-002 --- PySide6 and Qt 6 for the Desktop Interface

**Status:** Accepted

### Decision

SocialFlow will use PySide6 with Qt 6 for its desktop user interface.

### Context

The application must run on both Linux and Windows and requires a full
desktop interface.

### Consequences

The UI remains within the Python ecosystem while using a mature
cross-platform desktop framework.

Qt-specific implementation details should remain in the presentation
layer and should not spread into application or platform-integration
logic.

------------------------------------------------------------------------

## ADR-003 --- Linux and Windows Are First-Class Targets

**Status:** Accepted

### Decision

SocialFlow will support:

-   Linux, including Linux Mint;
-   Windows.

### Context

Development currently takes place on Linux Mint, but the finished
application must also operate on Windows.

### Consequences

Dependencies, filesystem behavior, credential storage, packaging, and
other platform-specific functionality must be evaluated for both
operating systems.

Code should not assume Linux-only paths or behavior.

------------------------------------------------------------------------

## ADR-004 --- SQLite for Local Persistent Storage

**Status:** Accepted

### Decision

SocialFlow will use SQLite for its local application database.

### Context

SocialFlow is a desktop application and does not currently require a
separate database server.

### Consequences

Installation remains simpler because users do not need to install and
manage a database service.

SQLite should contain broader application data and synchronization metadata once
the relational database layer is introduced, but sensitive credentials should
use secure credential storage where practical.

A small UTF-8 JSON repository is currently used for configured account records
(see ADR-032). This does not supersede the SQLite decision for the broader
application database.

------------------------------------------------------------------------

## ADR-005 --- SQLAlchemy for Database Access

**Status:** Accepted

### Decision

SQLAlchemy will be used as the primary database access layer.

### Context

Database logic should not be distributed throughout UI widgets or
unrelated application code.

### Consequences

Persistence behavior can be organized behind a defined persistence layer
and tested independently from the UI.

------------------------------------------------------------------------

## ADR-006 --- Separate Platform Integrations

**Status:** Accepted

### Decision

Facebook, Instagram, and WordPress will each have separate integration
implementations.

### Context

The platforms do not expose identical APIs or capabilities.

They can differ in:

-   authentication;
-   publishing rules;
-   editable fields;
-   media requirements;
-   tags and metadata;
-   rate limits;
-   post retrieval;
-   account/page/site concepts.

### Consequences

SocialFlow may expose common application concepts where appropriate, but
it must not pretend all platforms behave identically.

Platform-specific behavior belongs inside the relevant integration
whenever practical.

------------------------------------------------------------------------

## ADR-007 --- Verify External API Capabilities Before Implementation

**Status:** Accepted

### Decision

Features involving Facebook, Instagram, or WordPress must be verified
against the current supported APIs before their platform-specific
implementation is finalized.

### Context

External APIs, permissions, authentication requirements, and supported
operations can change independently of SocialFlow.

### Consequences

The project documentation may describe desired behavior broadly, but
actual integration work must respect current platform capabilities.

Unsupported operations must not be simulated or silently presented as
supported functionality.

------------------------------------------------------------------------

## ADR-008 --- HTTPX for HTTP Communication

**Status:** Accepted

### Decision

HTTPX will be the preferred HTTP client for external API communication.

### Context

SocialFlow requires structured communication with multiple HTTP APIs.

### Consequences

HTTP behavior should be concentrated in integration/service code rather
than performed directly from UI components.

The design should allow HTTP communication to be replaced or mocked
during automated testing.

------------------------------------------------------------------------

## ADR-009 --- Pillow for Image Processing

**Status:** Accepted

### Decision

Pillow is used for application-level image processing and is a current runtime dependency.

### Context

SocialFlow must prepare images for destinations that may have different
image requirements.

Required operations may include:

-   reading image metadata;
-   validation;
-   resizing;
-   conversion;
-   compression;
-   generation of destination-specific versions.

### Consequences

Original user images should not be modified unnecessarily.

Processed images should normally be generated as temporary/runtime
artifacts.

------------------------------------------------------------------------

## ADR-010 --- Layered Application Architecture

**Status:** Accepted

### Decision

SocialFlow will separate major responsibilities into layers.

The primary conceptual layers are:

-   presentation;
-   application;
-   platform integrations;
-   persistence;
-   shared services.

### Context

Directly mixing UI, HTTP APIs, database access, image processing, and
business logic would make the application difficult to test and
maintain.

### Consequences

UI components should coordinate with application services rather than
directly performing HTTP or database operations.

External integrations should be replaceable by test doubles where
practical.

------------------------------------------------------------------------

## ADR-011 --- Use a `src` Project Layout

**Status:** Accepted

### Decision

Application source code will live beneath:

``` text
src/socialflow/
```

Tests will live separately beneath:

``` text
tests/
```

### Context

The project should clearly separate application packages from tests,
documentation, configuration, and repository-level files.

### Consequences

Directories will be introduced incrementally as their functionality is
implemented rather than creating a large empty hierarchy immediately.

------------------------------------------------------------------------

## ADR-012 --- pytest as the Primary Test Framework

**Status:** Accepted

### Decision

SocialFlow will use pytest as its primary automated testing framework.

`pytest-qt` may be used where Qt-specific testing provides meaningful
value.

### Context

Testing is a normal part of feature development and not a final cleanup
phase.

### Consequences

New behavior should normally include appropriate tests.

Bug fixes should include regression tests where practical.

Live external services should not be required for the normal automated
test suite.

------------------------------------------------------------------------

## ADR-013 --- Features Must Be Tested Before Completion

**Status:** Accepted

### Decision

A feature or logical development section is not considered complete
until its relevant automated tests pass.

Before major completed sections are committed and pushed, the broader
required test and quality-check suite should also pass.

### Context

SocialFlow integrates with remote systems and handles user content,
making regressions potentially difficult to diagnose after release.

### Consequences

The normal development sequence is:

``` text
Requirement
    ↓
Design
    ↓
Implementation
    ↓
Tests
    ↓
Relevant checks
    ↓
Review
    ↓
Commit
    ↓
Push
```

------------------------------------------------------------------------

## ADR-014 --- Incremental Git Workflow

**Status:** Accepted

### Decision

Development should be committed in logical, verified units.

After a feature or development section is complete and checks are green,
the AI assistant should provide an appropriate Git commit message.

The user normally performs the commit and push unless another workflow
is explicitly requested.

### Consequences

Git history should reflect meaningful project changes rather than
arbitrary editing checkpoints.

Failing or knowingly incomplete changes should not be treated as
completed feature commits.

------------------------------------------------------------------------

## ADR-015 --- No Credentials or Secrets in Git

**Status:** Accepted

### Decision

Credentials and sensitive authentication material must never be
committed to the repository.

This includes, where applicable:

-   API secrets;
-   access tokens;
-   refresh tokens;
-   passwords;
-   private keys;
-   OAuth credentials;
-   production authentication data.

### Consequences

Sensitive values must use appropriate local or operating-system
credential storage.

`.gitignore` provides an additional safeguard but is not a substitute
for proper secret handling.

Logs and error emails must also avoid leaking sensitive values.

------------------------------------------------------------------------

## ADR-016 --- Preserve Unicode and Croatian Characters

**Status:** Accepted

### Decision

SocialFlow will use Unicode throughout the application and UTF-8 for
project text files and textual external data where applicable.

The application must correctly preserve Croatian characters such as:

``` text
č ć ž š đ
Č Ć Ž Š Đ
```

### Context

SocialFlow will initially manage content written in Croatian and
English.

### Consequences

Unicode handling must be considered across:

-   UI input;
-   persistence;
-   API requests and responses;
-   tags and metadata;
-   logs;
-   file handling where applicable.

------------------------------------------------------------------------

## ADR-017 --- Isolate Multi-Platform Publishing Failures

**Status:** Accepted

### Decision

Publishing to multiple destinations will not be treated as a single
remote transaction.

Each destination must have an independently recorded result.

### Example

``` text
Facebook   -> Success
Instagram  -> Failure
WordPress  -> Success
```

### Consequences

Failure on one platform must not incorrectly report successful
destinations as failed.

The user should be able to determine which destinations succeeded and
which require further action.

------------------------------------------------------------------------

## ADR-018 --- Network Work Must Not Freeze the UI

**Status:** Accepted

### Decision

Long-running network operations and expensive processing must not block
the Qt user interface.

### Context

Publishing, synchronization, uploads, downloads, authentication, and
some image processing may take noticeable time.

### Consequences

A Qt-compatible background execution approach will be selected when this
functionality is implemented.

The exact mechanism is intentionally not fixed yet because it should be
chosen against concrete requirements rather than prematurely.

------------------------------------------------------------------------

## ADR-019 --- Centralized Logging and Production Error Reporting

**Status:** Accepted

### Decision

SocialFlow will have centralized application logging.

Important production/runtime failures will also be capable of generating
an email notification to a configured recipient.

### Consequences

Error email is supplemental reporting and does not replace local
logging.

Error reports must be sanitized before transmission.

The system should prevent uncontrolled repeated notifications for the
same failure.

------------------------------------------------------------------------

## ADR-020 --- Scope Is Controlled by Project Documentation

**Status:** Accepted

### Decision

Features should not be implemented merely because they appear useful.

New functionality must first be discussed and accepted.

Accepted functional requirements belong in `FEATURES.md`.

Significant technical decisions belong in this document.

Current system structure belongs in `ARCHITECTURE.md`.

### Consequences

Speculative "version 2" functionality and unrelated enhancements should
not be introduced during implementation unless explicitly accepted.

This keeps development aligned with the agreed SocialFlow scope.

------------------------------------------------------------------------

## ADR-021 --- Documentation Is Part of the Project

**Status:** Accepted

### Decision

Project documentation will be maintained alongside the source code.

Tracked documentation initially includes:

-   `README.md`
-   `FEATURES.md`
-   `ARCHITECTURE.md`
-   `DECISIONS.md`
-   `DEVELOPMENT.md`

Local AI-agent instructions will be maintained separately in `AGENTS.md`
and will not be committed to the repository.

### Consequences

Significant implementation changes should update relevant documentation
when the existing documentation would otherwise become inaccurate.

------------------------------------------------------------------------

## ADR-022 --- Packaging Technology Will Be Chosen Later

**Status:** Accepted

### Decision

SocialFlow must ultimately be distributable on Linux and Windows, but
the specific packaging technology will not be selected during initial
project setup.

### Context

Packaging requirements are easier to evaluate once the application
foundation, dependencies, assets, and runtime behavior are established.

### Consequences

The project avoids prematurely locking itself into a packaging solution.

Packaging will be evaluated as a deliberate project decision before
release work begins.

------------------------------------------------------------------------

## ADR-023 --- Prefer Small, Focused Modules and Classes

**Status:** Accepted

### Decision

SocialFlow will favor small, focused Python modules and classes with
clear responsibilities instead of large multi-purpose `.py` files.

There is no arbitrary maximum line count. File size is a design signal:
when a module becomes difficult to navigate or contains multiple
independent responsibilities, it should be decomposed into meaningful
components.

### Context

The project should remain easy to understand and modify as integrations,
UI, persistence, image processing, synchronization, and other
capabilities grow.

### Consequences

Related behavior should be separated according to responsibility.

Splitting code should improve discoverability and cohesion rather than
create many tiny files with no meaningful boundary.

------------------------------------------------------------------------

## ADR-024 --- Use a Predictable, Laravel-Inspired Project Hierarchy

**Status:** Accepted

### Decision

SocialFlow will use a predictable hierarchical organization inspired by
the discoverability of well-structured frameworks such as Laravel, while
remaining appropriate for a Python/PySide6 desktop application.

Laravel itself will not be introduced as part of the Python desktop
stack.

### Context

A developer should be able to infer where code belongs and where an
existing behavior is likely implemented.

### Consequences

Code should be grouped by clear responsibility and domain, including
areas such as:

-   application workflows;
-   domain concepts;
-   platform integrations;
-   persistence;
-   shared services;
-   user interface.

Directories should be introduced as needed rather than creating an
extensive empty hierarchy at project startup.

------------------------------------------------------------------------

## ADR-025 --- Use Meaningful, Responsibility-Oriented Names

**Status:** Accepted

### Decision

Files, directories, classes, methods, and services should use names that
communicate their purpose.

Generic dumping-ground modules should be avoided.

Examples of names to avoid as catch-all locations include:

``` text
utils.py
helpers.py
misc.py
manager.py
```

A name such as:

``` text
language_detector.py
```

is preferable when it accurately describes the responsibility.

### Consequences

Developers should be able to navigate the project by meaning rather than
by remembering where unrelated helper functions were accumulated.

Generic names remain acceptable only when they describe a genuinely
cohesive concept and do not become containers for unrelated behavior.

------------------------------------------------------------------------

## ADR-026 --- Favor Reuse Without Premature Abstraction

**Status:** Accepted

### Decision

Shared behavior should be implemented as reusable components when there
is a real shared responsibility.

Object-oriented programming should be used deliberately to establish
clear boundaries, state, lifecycle, replaceable behavior, and
testability.

The project will not force every operation into a class hierarchy merely
to appear object-oriented.

### Context

SocialFlow should have strong modularity and reuse while avoiding an
over-engineered architecture.

### Consequences

Duplication between platform integrations or UI components should be
reduced when a genuine common abstraction exists.

Platform differences must not be hidden behind an abstraction that
falsely implies identical behavior.

Simple stateless behavior may remain simple when a class provides no
practical benefit.

------------------------------------------------------------------------

## ADR-027 --- Language Detection Is a Dedicated Capability

**Status:** Accepted

### Decision

Croatian/English language detection will be implemented outside the Qt
post editor as a dedicated application/service capability.

Initial recognized content languages are:

-   Croatian (`HR`);
-   English (`EN`).

### Context

Language awareness affects UI presentation and post information, but
language detection is not a presentation responsibility.

Keeping it outside widgets makes the behavior reusable and independently
testable.

### Consequences

The UI consumes language information rather than implementing detection
logic itself.

The implementation may evolve independently from the post editor.

------------------------------------------------------------------------

## ADR-028 --- Automatic Language Detection Must Allow Uncertainty and Override

**Status:** Accepted

### Decision

Automatic Croatian/English detection will not be treated as infallible.

The application must support:

-   a detected language when sufficiently reliable;
-   an uncertain/undetermined state when appropriate;
-   manual user override.

### Context

Short captions, hashtags, product names, URLs, proper names, and
mixed-language content may not provide enough evidence for reliable
automatic classification.

### Consequences

Publishing must not depend on blindly accepting a language detector's
guess.

Tests should cover clear Croatian/English examples as well as ambiguous
input when the language service is implemented.

------------------------------------------------------------------------

## ADR-029 --- Language Identification Must Not Depend on Color Alone

**Status:** Accepted

### Decision

The post editor should use an explicit textual language indicator such
as:

``` text
HR
EN
```

Color, typography, or other visual styling may additionally distinguish
languages but must not be the only indication.

### Context

Visual styling can improve quick recognition, but color or font alone
can be ambiguous and less accessible.

### Consequences

The language state remains understandable without relying on a
particular color perception, font rendering, or theme.

The final visual treatment will be designed when the post editor UI is
implemented.

------------------------------------------------------------------------

## ADR-030 --- Separate Stable Constants from Environment Configuration

**Status:** Accepted

### Decision

Stable values that are intrinsic to the SocialFlow application may be
centralized in focused code modules such as `socialflow.constants`.

Environment-specific configuration, credentials, access tokens, secrets,
and machine-specific values must be handled separately and must not be
placed in the constants module.

### Context

Values such as the application name and default window dimensions are
stable application facts. Credentials and deployment-specific settings
have different security and lifecycle requirements.

### Consequences

Current stable constants include the application name, Qt organization
name, and default main-window dimensions.

A dedicated configuration mechanism will be introduced when
environment-based configuration is implemented.

------------------------------------------------------------------------

## ADR-031 --- Separate Main Window and Main Content Responsibilities

**Status:** Accepted

### Decision

The Qt main window and its primary content area will remain separate UI
components.

`MainWindow` owns top-level window behavior. `MainContent` owns the
primary content container and its internal layout.

### Context

The UI should remain modular from the beginning rather than allowing the
main window class to accumulate navigation, editors, platform controls,
and other unrelated responsibilities.

### Consequences

New UI areas should be introduced as focused components and composed
into the appropriate parent component.

The agreed initial top-level navigation sections are `Posts`,
`Accounts`, and `Settings`. Their navigation component will be
implemented separately rather than embedded directly into `MainWindow`.

------------------------------------------------------------------------

## ADR-032 --- Use UTF-8 JSON for the Initial Account Repository

**Status:** Accepted

### Decision

Configured publishing accounts will initially be persisted through an
`AccountRepository` implementation backed by `accounts.json`. Storage uses
UTF-8 with readable Unicode and a platform-specific application data directory.

### Context

The current account model contains only a display name and publishing
destination. Introducing the planned relational database stack solely for this
small record shape would add dependencies and migration concerns before they are
needed. Account persistence is already isolated behind a repository contract, so
the storage implementation can be replaced later without moving persistence
logic into the UI or application services.

### Consequences

-   Account add/list/update/remove operations survive application restarts.
-   Croatian and other Unicode account names are preserved as readable UTF-8.
-   Linux and Windows storage locations are resolved outside the repository.
-   Malformed account storage is surfaced as a storage-specific error.
-   Credentials and tokens must not be stored in this JSON file.
-   ADR-004 and ADR-005 remain the direction for the broader relational data
    store when it becomes necessary.

------------------------------------------------------------------------

## ADR-033 --- Publish Requests Target Configured Accounts

**Status:** Accepted

### Decision

`PublishRequest` will contain the `Post` and the selected configured `Account`
objects rather than only a tuple of `PublishingDestination` enum values.

`PublishPost` will use each account's destination to select the appropriate
publisher through `PublisherRouter`.

### Context

A platform enum alone cannot distinguish two configured accounts on the same
platform. SocialFlow must eventually publish through specific authenticated
pages, profiles, or sites, so account identity must survive from UI selection
through the publishing request.

### Consequences

-   Multiple Facebook, Instagram, or WordPress accounts can remain distinct.
-   `DestinationSelector` displays configured accounts rather than generic
    platform checkboxes.
-   Platform routing remains reusable because publishers are still selected by
    `PublishingDestination`.
-   Future platform credentials/remote identifiers can be associated with an
    account without redesigning `PublishRequest` around generic destinations.

------------------------------------------------------------------------

## ADR-034 --- Synchronize Account Changes with Qt Signals

**Status:** Accepted

### Decision

`AccountsPage` emits an `accounts_changed` Qt signal after successful add,
update, or remove operations. `MainContent` connects that signal to
`PostsPage.refresh_accounts()`.

### Context

The Posts page and Accounts page share the same repository-backed account data.
When a user changes an account, the publishing selector must update immediately
without restarting SocialFlow or coupling the two pages directly to storage.

### Consequences

-   Account changes appear immediately in the post editor.
-   `AccountsPage` does not need a direct reference to `PostsPage`.
-   Both pages continue to depend on application services rather than JSON
    storage details.
-   Integration tests cover add, update, and remove synchronization.

------------------------------------------------------------------------

## ADR-035 --- Prepare Images Before Publisher Delivery

### Decision

Publishing uses a two-stage image model: immutable source `ImageAttachment`
objects remain part of the domain `Post`, while destination-specific
`PreparedImage` objects are generated immediately before publisher delivery.
`PreparedPost` carries the original post plus those prepared images.

Temporary prepared files are runtime data and are cleaned after each publisher
attempt, including failure paths.

### Consequences

-   Source images are not modified by publishing preparation.
-   Platform publishers receive files already shaped by destination profiles.
-   Image-processing policy remains separate from external API code.
-   Cleanup behavior is testable independently from live platforms.

------------------------------------------------------------------------

## ADR-036 --- Use Destination Image Profiles

### Decision

Destination image requirements are represented by `ImageProfile` values and
resolved through `ImageProfileProvider`. Default profiles currently exist for
Facebook, Instagram, and WordPress and are treated as application policy that
must be re-verified against official APIs before live integration.

### Consequences

-   Image rules are centralized instead of scattered through UI or publishers.
-   Profiles can evolve without changing the source-image domain model.
-   Live integration work must validate the provisional/default limits.

------------------------------------------------------------------------

## ADR-037 --- Isolate Tag Operations Behind a Provider Contract

### Decision

Tag retrieval and creation use the application-facing `TagProvider` contract,
with `ListTags` and `CreateTag` application services. The current runtime routes WordPress tag operations to `WordPressTagProvider` and uses `NullTagProvider` for unsupported destinations (see ADR-058).

### Consequences

-   UI components do not call Facebook, Instagram, or WordPress APIs directly.
-   Tag workflows can be tested with in-memory/fake providers.
-   Platform-specific tag semantics can be introduced without changing the
    common post editor contract.

------------------------------------------------------------------------

## ADR-038 --- Merge Tags Across Selected Accounts and Create for Each Account

### Decision

When multiple publishing accounts are selected, the Posts page exposes the
ordered unique union of tags returned for those accounts. A genuinely new tag
entered by the user is sent through `CreateTag` once for every selected account.
Tag creation controls are disabled when no account is selected.

### Consequences

-   Duplicate tag names/values are not repeated in the common selector.
-   Multi-account composition has one predictable UI rule.
-   Real providers remain responsible for whether and how a destination can
    create or persist the requested tag.
-   Platform capability differences must be handled explicitly during live
    integration rather than assumed away by the UI.

------------------------------------------------------------------------

## ADR-039 --- Persist Local Publication History as UTF-8 JSON

**Status:** Accepted

### Decision

Use `JsonPublicationRepository` as the current persistent store for successful
local publication history. Store records in `publications.json` under the
platform-specific SocialFlow application-data directory.

### Context

The recent-post workflow needs history to survive application restarts before a
broader relational database is required. The existing repository boundary
allows the storage mechanism to remain replaceable.

### Consequences

-   UI code does not read or write publication JSON directly.
-   `PublicationSerializer` owns the storage representation.
-   The current format persists publication ID, account, text, language, and
    timestamp. Images and tags are not yet persisted in publication history.
-   SQLite/SQLAlchemy remains planned for richer relational persistence rather
    than being introduced prematurely.

------------------------------------------------------------------------

## ADR-040 --- Publications Have Stable Local Identity

**Status:** Accepted

### Decision

Every `Publication` has a required `PublicationId`. The ID is separate from the
account, timestamp, post content, and any future remote-platform post ID.

### Context

Account/timestamp or content equality is not a safe identity for a specific
publication. Stable local identity is required before reliable local update and
future remote-update workflows can be built.

### Consequences

-   Reconstructing a publication must preserve its existing ID.
-   The `Publication` domain model does not generate UUIDs implicitly.
-   Tests can compare and select exact publications without relying on
    timestamp/content identity.
-   Future remote identifiers can be modeled independently from the local ID.

------------------------------------------------------------------------

## ADR-041 --- Inject Publication ID Generation

**Status:** Accepted

### Decision

Create new publication IDs through the application-facing
`PublicationIdGenerator` contract. Production composition uses
`UuidPublicationIdGenerator`; tests may use deterministic implementations.

### Context

UUID generation is nondeterministic infrastructure behavior. Keeping it behind
an injected boundary makes `PublishPost` deterministic in tests and avoids
hiding creation behavior inside the domain model.

### Consequences

-   `PublishPost` requires a publication ID generator.
-   Production UUID creation is explicit in the composition root.
-   Tests can provide fixed or sequential IDs.
-   Deserialization never generates a replacement ID for a valid stored
    publication.

------------------------------------------------------------------------

## ADR-042 --- Migrate Legacy Publication Records Without IDs In Place

**Status:** Accepted

### Decision

When `JsonPublicationRepository` loads a legacy publication record that lacks an
`id`, generate a UUID for that record and immediately rewrite the history file.

### Context

Publication history existed before stable publication identity became required.
Generating a fresh ID on every load would make identity unstable and would make
future update behavior unsafe.

### Consequences

-   Each legacy record receives an ID once.
-   Subsequent loads preserve the migrated identity.
-   Migration remains localized to the JSON repository rather than weakening the
    `Publication` domain invariant.

------------------------------------------------------------------------

## ADR-043 --- Keep Detected Content Language Separate from Publishing Language

**Status:** Accepted

### Decision

Use rule-based paragraph detection and an overall English/Croatian/mixed/unknown
classification for UI feedback. Keep manual `Post.language` selection independent
of detection. Show both explicit text labels and visual cues; uncertain content
remains unknown. Preserve mixed-language posts intact for each selected account
without splitting or translation.

### Consequences

-   Detection does not silently overwrite the user's publishing-language choice.
-   Paragraph highlighting and the content indicator do not alter source text.
-   More advanced detection can replace the rule-based service behind its boundary.

------------------------------------------------------------------------

## ADR-044 --- Unconfigured Publishing Must Fail Explicitly

**Status:** Accepted

### Decision

Register `UnconfiguredPublisher` for destinations lacking live adapters. It
raises `PublisherNotConfiguredError`; `PublishPost` records a failed result
instead of persisting a successful local publication. Keep `NullPublisher`
for tests or deliberate no-op scenarios, not production publishing. Show the
error reason beside the affected account in `PublishStatus`.

### Consequences

-   Users cannot mistake unconfigured publishing for remote delivery.
-   Local history records successful publisher returns, not unconfigured attempts.
-   Regression tests cover the button-to-status-to-history failure path.
-   Real publisher adapters must be explicitly configured and tested.

------------------------------------------------------------------------

## ADR-045 --- Store WordPress Application Passwords in the OS Keyring

**Status:** Accepted and implemented

### Decision

Use the `CredentialStore` contract and `KeyringCredentialStore` implementation
for WordPress application passwords. Derive credential keys from stable account
UUIDs. Save or delete credentials through application services, including
cleanup after account removal or conversion away from WordPress.

### Context

Account JSON must not contain application passwords. Credentials need a
platform-appropriate secure store and predictable cleanup behavior.

### Consequences

WordPress passwords remain separate from account persistence. Keyring failures
are translated into credential-storage errors; Linux and Windows keyring
backends require platform-specific verification before release.

------------------------------------------------------------------------

## ADR-046 --- Persist WordPress Connection Metadata Separately from Secrets

**Status:** Accepted and implemented

### Decision

Store normalized `WordPressConnectionConfig` (HTTPS site URL and username) on
`Account` and serialize it with the account record. Preserve existing account
UUIDs on update, and support legacy records without WordPress configuration.

### Context

Connection verification must work with saved accounts after application restart
without persisting their application passwords in JSON.

### Consequences

The account serializer remains backward compatible and non-secret connection
metadata is available to the verification service.

------------------------------------------------------------------------

## ADR-047 --- Verify WordPress Connections Through a Dedicated HTTPS Adapter

**Status:** Accepted and implemented

### Decision

Keep connection verification behind `ConnectionVerifier` and `WordPressHttpClient`
contracts. The current production adapter uses standard-library `urllib`, HTTPS
certificate validation, a non-redirecting handler, and the WordPress REST API
current-user endpoint. Return typed `ConnectionResult` statuses.

### Context

Connection verification must not be coupled to Qt widgets or imply successful
remote publishing. It needs testable HTTP behavior and safe credential handling.

### Consequences

The verifier can be tested with fake credential storage and HTTP clients.
`urllib` is an implemented exception to the earlier preference for HTTPX
(ADR-008); HTTPX remains a future integration preference, not a current
runtime dependency. HTTP timeouts are not guaranteed end-to-end deadlines.

------------------------------------------------------------------------

## ADR-048 --- Run WordPress Verification in a Qt Worker with Deferred Shutdown

**Status:** Accepted and implemented

### Decision

Run connection verification in a `QObject` worker moved to `QThread`, managed by
`WordPressVerificationController`. Forward outcomes through Qt signals, reject
concurrent starts, and defer main-window closing while verification is active.
Complete closing after thread cleanup rather than blocking the GUI close event.

### Context

HTTPS requests can take time, and destroying a running Qt thread can crash the
application. Verification should not block normal interaction or shutdown UI.

### Consequences

`AccountsPage` exposes public verification state and completion signals, while
`MainWindow` coordinates deferred closing. Active network requests are not
forcibly cancelled; the direct page shutdown path may still wait synchronously.
Regression tests cover worker outcomes, thread cleanup, and window closing.

------------------------------------------------------------------------

## ADR-049 --- Route WordPress Publishers by Configured Account

**Status:** Accepted and implemented

### Decision

Use `PublisherRouter.account_factories` to construct `WordPressPublisher` with
the selected `Account`, shared `CredentialStore`, and `WordPressPostClient`.
`MainContent` wires the production `UrllibWordPressPostClient`. Continue using
`UnconfiguredPublisher` for Facebook and Instagram until their adapters exist.

### Consequences

- Each WordPress publish uses the selected account's connection settings and OS-stored application password.
- Publishers remain mockable independently of Qt widgets and transport code.
- Unconfigured destinations cannot be mistaken for successful remote publishes.

------------------------------------------------------------------------

## ADR-050 --- Use a Dedicated WordPress Post and Media REST Client

**Status:** Accepted and implemented

### Decision

Keep WordPress post creation and media operations behind `WordPressPostClient`,
implemented by `UrllibWordPressPostClient` using authenticated HTTPS requests.
Validate site URLs, media responses, and post-creation status. Represent
uploaded media as `WordPressMedia(media_id, source_url)`. Append escaped media
URLs and IDs as Gutenberg image blocks, and reject tags until remote metadata
support is implemented.

### Consequences

- HTTP transport and publisher orchestration can be tested separately with fakes.
- The implemented transport uses standard-library `urllib`, consistent with the earlier WordPress verification adapter, despite the future HTTPX preference in ADR-008.
- Remote post retrieval, updates, and tag operations remain outside the implemented scope.

------------------------------------------------------------------------

## ADR-051 --- Best-Effort Rollback for WordPress Media Upload Failures

**Status:** Accepted and implemented

### Decision

If an image upload fails during WordPress publishing, attempt to permanently
delete previously uploaded media in reverse order. Log recoverable deletion
errors without replacing the original upload exception. Do not automatically
delete uploaded media when the subsequent post-creation request fails.

### Consequences

- Failed uploads do not normally leave all earlier media behind when deletion succeeds.
- Cleanup is best-effort and may leave orphaned media; remote transactions are not atomic.
- Post-creation failure may leave uploaded media in place and requires a future recovery policy.

------------------------------------------------------------------------

## ADR-052 --- Preserve Image-Processing Errors During Partial Cleanup

**Status:** Accepted and implemented

### Decision

`ImagePreparationService.prepare_all()` tracks reserved temporary output paths.
When image processing fails, attempt to delete every partial output. Catch and
log `OSError` from individual deletion attempts, continue cleanup, and re-raise
the original processing exception. Preserve unique filename reservation to
avoid overwriting other outputs.

### Consequences

- Cleanup failures cannot mask the original image-processing failure.
- Other temporary outputs can still be removed after one deletion fails.
- Regression tests explicitly cover exception identity, deletion attempts, and logging.

------------------------------------------------------------------------

## Decision Maintenance

When a significant technical decision is proposed:

1.  Discuss the requirement or problem.
2.  Consider reasonable alternatives.
3.  Record the accepted decision when it materially affects the project.
4.  Implement the decision.
5.  Update `ARCHITECTURE.md` if the current architecture changes.

If an existing decision is replaced, do not silently rewrite project
history. Mark the previous decision as superseded where appropriate and
record the new decision separately.

## ADR-053 --- Use Qt Workers for Publishing

### Decision

Run the publishing use case through `PublishingWorker` and
`PublishingController` on a `QThread`. Emit per-account progress and final
results to the UI. Prevent overlapping publish requests and defer main-window
shutdown until active publishing work completes.

### Context

WordPress publishing and media operations can block the desktop UI. WordPress
connection verification already established a Qt worker pattern.

### Consequences

The UI remains responsive during publishing. Worker lifetime and shutdown must
be tested, and UI updates remain on the Qt UI thread.

## ADR-054 --- Retry Only Failed Publishing Accounts

### Decision

Build a retry request from the last request and its failed account results.
Do not republish successful accounts. Invalidate retry state whenever the draft
or account selection changes. Retry is user-initiated, not automatic.

### Consequences

Successful destinations are protected from accidental repeat publication during
selective retry. Error classification is advisory for presentation and does not
automatically restrict retry eligibility.

## ADR-055 --- Classify and Sanitize Publishing Failures

### Decision

Classify errors as transient, permanent, or unknown in the application layer,
and format safe user-facing messages in the UI. Log account/destination and
exception type for publishing failures without logging raw exception messages
or post text.

### Consequences

UI diagnostics are consistent and avoid exposing raw platform errors. The
classifier does not determine retry policy. Existing traceback-based log
statements elsewhere still require a broader security review.

## ADR-056 --- Store Rotating Logs in Application Data

### Decision

Initialize the `socialflow` logger at startup using UTF-8 rotating files under
the platform-specific application data directory. Use 2 MiB per file and three
backups. Reuse handlers for the same location; close replaced rotating handlers
when switching locations.

### Consequences

Diagnostics survive application restarts without unbounded single-file growth.
Filesystem permission errors during log initialization must not prevent the UI
from starting. This does not implement email error reporting.

## ADR-057 --- Return Nonzero on Startup Failure

### Decision

Log safe exception-type diagnostics for main-window construction and top-level
startup/display failures. Preserve the original constructor exception for
callers of `create_application()`, while `run()` returns exit code `1` when
startup fails. Catch logging initialization `OSError` separately and continue.

### Consequences

Startup failures have a predictable process-level status. Main-window
construction failures currently cause duplicate log entries when called through
`run()`; consolidation and resource-cleanup review remain follow-up work.

## ADR-058 --- Route WordPress Tag Operations Through a Dedicated Provider

### Decision

Use `RoutingTagProvider` to dispatch WordPress tag listing and creation to
`WordPressTagProvider` and retain `NullTagProvider` as a fallback for unsupported
destinations. Keep the tag service contract separate from the WordPress REST
transport and credential lookup.

### Consequences

WordPress tags can be listed and created through the existing application
services. This does not imply tags can be attached to a new published post;
WordPress publishing continues to reject that unsupported operation.

## ADR-059 --- Keep Remote WordPress Posts Separate From Local History

### Decision

Model remote posts with their platform identifiers and retrieve them through
`ListRemotePosts` and a provider/REST adapter chain. Display remote results in
`RemotePostsPanel` instead of treating local `Publication` history as a remote
source of truth.

### Consequences

Remote retrieval is explicitly account-scoped. The application can distinguish
a remote post that may be updated from a locally recorded publishing event.
Local publication-history persistence remains unchanged.

## ADR-060 --- Run Remote Post Retrieval and Updates in Qt Workers

### Decision

Use dedicated QObject workers and QThread-owning controllers for WordPress
remote-post retrieval and updating. Forward outcomes to the UI through Qt
signals, with terminal completion and controlled shutdown.

### Consequences

Network operations do not execute directly in the UI thread. Thread lifetime,
signal ordering, error paths, and shutdown require dedicated regression tests.
Shutdown may still wait for an in-flight blocking network call to finish; a
separate cancellation policy has not been established.

## ADR-061 --- Bind Remote Editing to the Loaded WordPress Account

### Decision

Permit a remote text update only when the selected WordPress account matches
the account that produced the displayed remote posts. Ignore stale retrieval
and completion callbacks after account changes; prevent overlapping updates
and new starts during shutdown. Preserve edited text on update failure and
refresh remote results after success.

### Consequences

An update cannot silently target a different selected account or treat an
outdated result as current. Remote text and tag editing are now implemented (Phase 21.9.30); remote media and other metadata remain future work.

## Phase 19 Verification Checkpoint

The developer reported **905 passing tests** after remote post updating and
Qt lifecycle tests, followed by a Git push. Documentation maintenance does not
constitute a fresh test run, and mocked REST tests do not prove live WordPress
server behavior.

## ADR-062 --- Confirm Missing WordPress Tags Before Creation

### Decision

Before publishing to WordPress, resolve selected tags against the account's
remote tags. Prepare a plan for missing tags and require explicit user approval
before creating them. Reject ambiguous matches; cancel publishing on rejection
or preparation/creation failure. Use shared Unicode-aware name normalization.

### Consequences

Publishing is gated by an additional asynchronous workflow when selected tags
are missing. Existing remote tags can be reused without creating duplicates.
Creation is never silently authorized by merely selecting a tag.

## ADR-063 --- Resolve WordPress Tag IDs at Publishing Time

### Decision

Keep generic `Tag` values in composed posts. `WordPressPublisher` uses the
account's `WordPressTagClient` and `WordPressTagResolver` to map selected names
to remote numeric IDs and passes the IDs to the WordPress post-creation API.
Do not assume tag names are interchangeable with remote IDs.

### Consequences

Publisher behavior remains account-specific and rejects missing or ambiguous
remote tag matches. WordPress tag assignment on newly created posts and editing tag assignments on existing remote posts are implemented.

## ADR-064 --- Treat Unexpected Publishing Worker Errors as Recoverable

### Decision

Catch unexpected exceptions at the publishing worker boundary, log their
tracebacks, and emit a safe error message. Clean up the controller thread,
restore the Posts-page publish controls, and discard stale retry state when
there is no valid per-account result set. Permit a later publish operation.

### Consequences

Internal exception details are not exposed in the UI. A failed worker does
not leave the page permanently disabled or permit a retry of stale results.
Regression tests exercise a failed first operation followed by a successful
second operation.

## ADR-065 --- Defer Window Closing Until Publishing Completes

### Decision

When publishing or account verification is active, `MainWindow.closeEvent()`
records a pending close and ignores the immediate close event. Complete the
close after the background operation finishes and clean up page controllers
once. Publishing-controller shutdown is idempotent.

### Consequences

The application does not destroy UI-owned workers during active operations.
Repeated close requests are safe; closing after both success and failure is
covered by regression tests.

## Phase 21.9.21 Verification Checkpoint

The developer reported **1081 passing tests** after publishing recovery tests
and a Git push (October 22, 2026). This documentation update does not run
pytest or validate a live WordPress server.

## ADR-066 --- Keep Remote WordPress Tag IDs Separate From Generic Tags

### Decision

Represent the tags assigned to an existing WordPress post as numeric IDs in
`RemotePost.tag_ids`. Use immutable `RemoteTag(remote_id, name)` values from
`RemoteTagProvider` / `ListRemoteTags` to show human-readable names. Keep the
generic `Tag` and new-post publishing selector separate.

### Consequences

Remote updates retain the IDs required by WordPress without changing the
existing publishing-time name-resolution and missing-tag confirmation workflow.
Unresolved IDs can be preserved and displayed as unknown-tag placeholders.

## ADR-067 --- Make WordPress Tag Updates Optional and Explicit

### Decision

Allow `UpdateRemotePost`, `RemotePostUpdater`, and the WordPress REST client to
accept `tags: tuple[int, ...] | None`. Omit the REST `tags` field when the value
is `None`; send an empty list when the tuple is empty. Validate positive
integer IDs. The remote editor compares tag membership as sets, so reordering
alone is not treated as an update.

### Consequences

Text-only saves preserve remote tag assignments, while tag-only and combined
changes can replace them, including clearing every tag. Remote images and
other metadata are outside this update contract.

## ADR-068 --- Load Remote Tag Names Asynchronously and Scope Them to Account

### Decision

Retrieve remote tag catalogs in a Qt worker/controller. Immediately clear
the displayed catalog when the selected WordPress account changes; reject
outdated responses and queue the latest account request. Keep selected
numeric IDs when a catalog arrives late or fails.

### Consequences

Tag names from one WordPress account cannot silently be displayed for another.
The user can still remove an assigned tag whose name is unavailable. Network
work stays off the UI thread, subject to the existing worker shutdown policy.

## ADR-069 --- Use a Dedicated Checkbox Selector for Remote Tag Editing

### Decision

Use `RemoteTagSelector` in `RemotePostsPanel` instead of a numeric-ID text
field. Keep the new-post publishing `TagSelector` unchanged. Disable the
remote selector during saves and restore its state if an update fails.

### Consequences

The UI exposes readable names without losing stable WordPress IDs. Checkbox
changes enable saving only when content or tag membership differs from the
loaded post. Regression tests cover add/remove/clear/revert, missing catalog
entries, late catalog loading, and account switching.

## Phase 21.9.30 Verification Checkpoint

The developer reported **1,188 passing tests** after completing the
WordPress remote-post tag-editing workflow and committing/pushing the changes.
This documentation update did not execute pytest or perform live WordPress
integration testing.

## ADR-070 --- Forward Queued Worker Notifications Through Guarded Qt Slots

### Decision

Controllers that can shut down while worker notifications are queued
must connect worker result/error (and progress, where applicable) signals
to controller-owned `@Slot` methods. These methods check `_shutting_down`
before emitting public signals. Keep thread termination and cleanup
connections independent of result forwarding.

### Context

Phases 21.9.52, 21.9.57, 21.9.58, and 21.9.59 reproduced late
notifications in the publishing, WordPress tag-preparation,
WordPress tag-creation, and remote-post-loading controllers. Real Qt
worker tests failed when queued signals reached listeners after shutdown,
then passed after guarded forwarding was introduced.

### Consequences

- Queued results/errors after shutdown do not update subscribers.
- Normal result-before-controller-`finished` ordering remains covered.
- Do not use `is_running` as a substitute for `_shutting_down`: a valid
  queued result may arrive after the worker thread has stopped.
- Thread cleanup must remain safe and idempotent.
- This does not reverse remote side effects or replace live integration tests.

## ADR-071 --- Bind Asynchronous UI Results to Their Request Context

### Decision

Asynchronous PostsPage callbacks must be associated with the active
account, request, or dialog generation, and cancelled WordPress
preparation must not resume an obsolete publish request.

### Context

Phases 21.9.31–21.9.56 extended regression coverage for remote post
editing/loading, tag loading and creation, featured-media selection,
publishing/retry state, controller reuse, and WordPress preparation
cancellation and recovery.

### Consequences

- Late callbacks from a previous account, operation, or picker lifecycle
  must not overwrite the current UI.
- Publishing/retry context is retained or reset at explicit workflow
  boundaries.
- A fresh publish request may start after preparation cancellation.
- Regression tests should exercise realistic Qt signal timing when
  asynchronous delivery is the behavior under test.

**Latest developer-reported full-suite checkpoint:** **1,478 tests passed** after Phase 21.9.59 (October 26, 2026). This documentation review did not execute pytest. The uploaded archive contains the three new remote-post-loading controller tests and the guarded-slot implementation.

## ADR-072 --- Keep Remote WordPress Retrieval Deliberately Small

**Status:** Accepted (reaffirmed October 31, 2026)

### Decision

Retrieve only a small recent set of WordPress posts (approximately 5–10) for the desktop UI. Do not implement pagination or an all-history browser unless the product requirement changes.

### Consequences

The My Posts interface remains focused on recent editing; it is not a full WordPress archive manager. Tests and future changes should preserve the limited retrieval behavior.

## ADR-073 --- WordPress Title Is Required Only for WordPress Publishing

**Status:** Accepted

### Decision

Require a nonempty title when WordPress is a selected publishing destination, including validation through the editor and publishing pipeline. Do not impose the same requirement on future non-WordPress destinations without their own product/API requirements.

## ADR-074 --- Category IDs Are Authoritative and Optional Update Fields Are Explicit

**Status:** Accepted

### Decision

Represent WordPress categories using numeric remote IDs and account-scoped catalog records. A hierarchical selector presents names and parent relationships, while REST publishing and updates transmit IDs. For remote updates, `categories=None` means omit the field, `categories=()` means explicitly clear assignments, and a nonempty tuple means replace with those IDs. Reject non-positive IDs and booleans.

### Consequences

Category-only changes must be detectable by ID membership, not ordering. An unrelated text/metadata edit must not unintentionally overwrite category assignments. WordPress may apply its default category when a post has no assignments; verify actual behavior live.

## ADR-075 --- Gate Category Editing on Account-Scoped Catalog Readiness

**Status:** Accepted

### Decision

Allow My Posts category editing only when both the remote posts and category catalog are loaded for the same selected WordPress account. Successful loading of an empty catalog counts as readiness. Revoke permission on account switching, errors, active saves, and shutdown. Ignore superseded asynchronous results and restore editing after failures only if still authorized.

### Consequences

A failed or stale catalog response cannot enable editing for a different WordPress site. Account-aware UI state and controller generation checks require dedicated regression tests.

## ADR-076 --- WordPress Closure Requires Live Integration Verification

**Status:** Accepted as current handoff criterion (October 31, 2026)

### Decision

Passing mocked/unit/UI tests and successfully launching the desktop app are not sufficient to declare the WordPress milestone completely signed off. Finish controlled live checks of category publishing/editing and a WordPress lifecycle smoke test, then record any issues and final sign-off. The next planned platform will be chosen between Instagram and Facebook after that review.

### Evidence

The developer reported that the full test suite passed and Phase 21.9.72D2-C2 was committed/pushed. Earlier live WordPress connectivity and Application Password authentication were verified; comprehensive live category workflows remain pending. This documentation edit did not run tests.

## ADR-077 — Adopt Feature-First Laravel-Inspired Modular Architecture

**Date:** 2026-11-01
**Status:** Accepted for future implementation; refactoring not yet started

### Context

SocialFlow's current Python/PySide6 architecture separates `domain`, `application`, `infrastructure`, and `ui`, but related feature code is distributed across several directories. WordPress is functional and developer-reported live checks plus the full automated suite passed. Instagram and Facebook remain future integrations. The developer prefers Laravel's discoverable organization of requests, controllers, services, and views.

### Decision

Refactor incrementally to a **feature-first, Laravel-inspired structure**: `modules/accounts`, `modules/posts`, `modules/wordpress`, and later `modules/instagram` and `modules/facebook`. Each feature owns its relevant models, requests, controllers, services, views, components, and workers as appropriate. Keep cross-feature contracts and pure business logic in `core/`, external storage/security adapters in `infrastructure/`, configuration in `config/`, and dependency wiring in `bootstrap/`. Preserve Python conventions, Clean Architecture dependency direction, and PySide6 GUI/thread safety; do **not** import Laravel's web routing/middleware architecture literally.

WordPress, Instagram, and Facebook will use shared platform contracts and explicit capabilities, with independent API/auth adapters. Do not assume all platforms support WordPress-specific concepts such as categories, tags, or titles. Platform-specific input rules belong in the relevant adapter/validation layer; avoid scattered platform string conditionals.

### Migration and consequences

- Incremental, testable migration; no rewrite and no big-bang file move.
- Existing WordPress behavior, tests, security, account isolation, and Qt async lifecycle semantics must remain unchanged.
- Shared code should not be duplicated merely to achieve module symmetry; avoid unnecessary empty folders and premature abstractions.
- First map imports/dependencies, then migrate in cohesive batches, updating imports and tests together. Use full-suite and live smoke-test gates.
- No Instagram/Facebook implementation is authorized by this ADR; those are future feature phases after refactoring.
- Planning estimate: **35–55 engineering hours**, provisional and excluding Meta integration development.
- This ADR supersedes earlier *proposed* layer-first source organizations where they conflict, but does not erase historical architecture decisions.

### Evidence boundary

On November 1, 2026 the developer reported six successful live WordPress tests (category load, publish, edit, clear, Trash, Restore) and a passing full pytest suite, without an exact count. The documentation edit did not independently run tests or inspect Git status. Functional signoff is limited to the checks reported.

---

## ADR-078 — Mirror Feature-First Modules in the Test Suite

**Date:** November 1, 2026
**Status:** Accepted — implementation pending
**Extends:** ADR-077 (Laravel-inspired feature-first Python/PySide6 architecture)

### Context

The developer approved a feature-first reorganization of SocialFlow and subsequently requested that the test tree follow the same discoverable structure. The supplied November 1 archive contains 180 Python files under `tests/` (including initializers), many currently grouped by technical layer (for example `tests/ui/`). A source-only reorganization would leave test navigation inconsistent.

### Decision

- Reorganize `tests/` alongside `src/socialflow/` into matching feature-owned modules: Accounts, Posts, WordPress, and future Instagram/Facebook.
- Use `tests/core/` and `tests/infrastructure/` for truly shared concerns, and `tests/integration/` for cross-module workflows.
- Keep reusable fixtures near their consumers, with shared fixtures only where needed; avoid a single oversized global `conftest.py`.
- Mirror feature ownership **where practical**, not every source file or subdirectory mechanically.
- Move source and corresponding tests in the same small, reversible batches; preserve existing test intent, discovery, fixture behavior, Qt worker/event-loop cleanup, and integration coverage.
- Do not create empty placeholder folders or claim future platform tests exist.
- Compare pytest collection with the pre-migration baseline; a green run with missing tests is not sufficient.
- Verify WordPress live behavior after migration. No new Instagram/Facebook API work is part of this ADR.

### Consequences

Improved test discoverability and clearer module ownership; migration cost and risk from changed imports, fixtures, and pytest collection must be managed. Revised total estimate **41–67 engineering hours** (35–55 application + 6–12 tests), excluding future platform development. ADR-077 remains in force except that its earlier estimate covered application restructuring only.

### Status and evidence

Documentation-only decision. No Python source or test files have been moved by this update. Earlier live WordPress and full-suite success reports remain developer-reported; the current project snapshot has not been re-tested as part of this documentation revision.

---

## ADR-079 — Complete Feature-First Source and Test Migration

**Date:** November 1, 2026
**Status:** Implemented and accepted
**Follows:** ADR-077 and ADR-078

### Context

ADR-077 approved a feature-first, Laravel-inspired organization for Python/PySide6; ADR-078 extended feature ownership to tests. Their original implementation-pending wording is historical. The migration was subsequently carried out in tested batches on `refactor/feature-first-architecture`.

### Decision and implemented boundaries

- Keep Accounts, Posts, and WordPress code under `src/socialflow/modules/` and corresponding feature tests under `tests/modules/`.
- Keep application composition in `src/socialflow/ui/main_content.py` and shared credential, clock, logging, and path infrastructure outside feature modules.
- Forbid Accounts importing Posts or WordPress, and Posts importing WordPress implementation modules.
- Permit WordPress to depend on Posts-owned models/contracts and Accounts contracts, but not Posts UI, controllers, workers, or repositories.
- Retain legitimate Posts dependencies on Accounts models, account lookup, and account serialization for publication persistence and legacy migration.
- Keep `RemoteTagCreationPlan` and `RemoteTagCreationService` Posts-owned; WordPress implements the adapter and retains the older plan name as a compatibility alias.
- Do not introduce empty Instagram/Facebook modules or claim those integrations are implemented.

### Evidence and consequences

The developer reported **2,151 passing automated tests**, **zero forbidden feature dependencies**, clean Git status and diff checks, and a successful desktop GUI smoke test. The latest refactoring milestone was reported as commit `23dcf3b`, synchronized with the remote branch before this documentation update. These results were not independently re-run from the supplied archive.

The planned source/test restructuring is complete. Historical estimates in ADR-077/078 are not actual elapsed time. Remaining release tasks are documentation commit/push and controlled merge to `main`. Existing WordPress functional boundaries and future platform roadmap remain unchanged.

---

## ADR-080 — Register Account-Specific Facebook Page Text Publishing at Runtime

**Date:** November 4, 2026
**Status:** Implemented (Phase 22.4D; commit `2af2717`)

### Context

Facebook Page configuration, credential services, Graph API foundations, discovery, and text publishing services existed, but the application's Posts runtime needed to resolve the selected Facebook account to a concrete publisher.

### Decision

- Compose `FacebookPublishingService` with the existing `FacebookGraphClient` in `MainContent`.
- Register a Facebook account factory in `PublisherRouter` that creates a `FacebookPublisher` for the selected `Account`.
- Keep WordPress account routing and the existing fallback publisher registrations intact.
- Raise `PublisherNotConfiguredError` for absent/incomplete Facebook Page configuration, so the existing Posts error formatter reports configuration issues rather than an unknown failure.
- Keep Facebook publishing text-only; do not silently add image/tag support.

### Consequences and verification

Account-specific publisher instances use the selected account's Page configuration and token key. Router and MainContent tests were added. The developer reported a passing full regression suite and pushed `2af2717`. Live Facebook posting was not part of this verification.

---

## ADR-081 — Verify Facebook Publishing Through the HTTP Boundary and Classify API Errors

**Date:** November 4, 2026
**Status:** Implemented (Phase 22.4E; commit `f233571`)

### Context

Unit tests alone did not verify the complete Posts-to-Facebook text publishing path. `FacebookApiError` already recorded `is_transient`, but the shared Posts `ErrorClassifier` categorized it as `UNKNOWN`.

### Decision

- Add cross-feature integration tests using real `PublishPost`, `PublisherRouter`, `FacebookPublisher`, `FacebookPublishingService`, and `FacebookGraphClient`, with a mocked credential store and HTTP transport.
- Verify a successful form-encoded Page feed POST, account-specific token lookup, Bearer authentication, and a successful publishing result.
- Verify that an OAuth HTTP 400 error becomes a failed result categorized as `PERMANENT`, and an HTTP 503 failure becomes a failed result categorized as `TRANSIENT`.
- Classify `FacebookApiError` from its validated `is_transient` flag: true → `TRANSIENT`; false → `PERMANENT`. Preserve existing classifications for other exceptions.
- Do **not** introduce automatic retries or treat mocked transport tests as live API verification.

### Consequences and verification

Added `tests/integration/test_facebook_text_publishing.py`, two focused classifier tests, and a small classifier change. The developer reported **2,598 passing pytest tests**, a clean working tree, and a successful push of `f233571` to `origin/feature/facebook-pages-integration`. The next planned work is Phase 22.5, Facebook publishing GUI integration and validation.

## ADR-082 — Preserve Remote Publishing Success Across Local Persistence Failures

**Date:** November 9, 2026  
**Status:** Implemented (Phase 22.9C; commit `77aafc4`)

### Context

After a platform publisher succeeds, recording the local `Publication` may fail
(e.g., due to filesystem errors). Previously, that exception could be reported as
a failed remote publication, making a retry capable of duplicating an already
published post. Prepared-image cleanup can also fail independently.

### Decision

- Keep remote publishing success (`PublishResult.succeeded=True`) authoritative
  after the publisher returns successfully.
- Capture local history-write failures in `PublishResult.persistence_error`
  rather than `PublishResult.error`.
- Preserve `persistence_error` when an independent image-cleanup error is attached.
- Show a safe, explicit GUI warning for missing local history; do not expose raw
  persistence exception text.
- Construct retry requests only from genuinely failed remote publishing results
  (`not result.succeeded`); never retry a successful remote post solely because
  local history storage failed.
- Retain error status precedence when a batch includes a genuine remote failure.

### Consequences and verification

The service, result model, status component, and regression tests were updated.
The developer reported **2,905 passing tests** on November 9, 2026. This change
does not recover missing local history automatically, guarantee exactly-once
delivery under ambiguous network failures, or establish live Facebook API success.

## ADR-083 — Treat Facebook Pages as Code-Complete Pending Live Verification

**Date:** November 9, 2026  
**Status:** Current development handoff

### Decision

- Consider the planned Facebook Pages scope implemented and offline-tested:
  account configuration, secure credentials, discovery/verification, Graph API
  support, text/single-photo/multiple-photo publishing, and GUI integration.
- Do **not** label it live-verified or production-ready until real Page credentials
  and controlled API tests confirm publishing and permissions.
- Keep Facebook tag publishing and Instagram outside the completed scope.
- Update tracked documentation before a separately authorized feature-to-`main`
  merge; begin subsequent refactoring on a fresh branch from updated `main`.

### Consequences

Live verification is blocked by Facebook Page creation errors, despite the account
showing no visible restrictions. The planned retry is around November 11, 2026;
no specific Meta restriction or resolution time has been confirmed.

---

## ADR-084 — Require a Public Image URL Boundary for Instagram

**Status:** Accepted — November 11, 2026

**Context:** The Instagram image publishing service submits a public HTTPS
`image_url` to the Graph API. A local prepared image path is not a remotely
accessible image URL.

**Decision:** Keep image hosting behind `InstagramImageUrlProvider` with
`get_public_url(Path) -> str`. `InstagramPublisher` validates post constraints,
retrieves credentials, requires a provider, validates its returned HTTPS URL,
and delegates to `InstagramPublishingService`. Do not fabricate a URL from a
local path or treat a mock hosting provider as production hosting.

**Consequence:** Image publishing is blocked until a real backend is configured.
This is deliberate and does not indicate a live Instagram publish.

## ADR-085 — Use Configurable, Explicitly Registered Instagram Hosting Providers

**Status:** Accepted — November 11, 2026

**Context:** The hosting vendor and deployment model have not been selected.

**Decision:** Use `InstagramImageProviderConfig` and
`InstagramImageProviderType` with `UNCONFIGURED`, `EXTERNAL_HOSTING`, and
`SELF_HOSTED`. `InstagramImageProviderFactory` accepts registered
implementations and rejects invalid registrations, an unconfigured selection,
and missing backends. Default configuration is `UNCONFIGURED` with no
registered providers. The selected category alone never implies hosting works.

**Consequence:** External and self-hosted backends can be introduced without
coupling Instagram publishing to one vendor. Concrete backend and settings
work is deferred to Phase 25.7.

## ADR-086 — Resolve Instagram Hosting at Account-Specific Publisher Construction

**Status:** Accepted — November 11, 2026

**Context:** `MainContent` already composes the shared Instagram Graph client
and the account-specific `PublisherRouter` factory.

**Decision:** `MainContent._resolve_instagram_image_provider()` returns `None`
for `UNCONFIGURED`, otherwise delegates to the provider factory. The Instagram
account factory calls this resolver when constructing `InstagramPublisher`.
An unavailable selected backend fails with a configuration `ValueError` before
credential access or Graph API requests. Keep the generic destination-level
fallback and other platform factories unchanged.

**Consequence:** Provider registration can be tested independently and supplied
without running hosting operations during construction. A valid registered
backend is necessary but not sufficient to claim live publishing readiness.

## November 11, 2026 — Verified Implementation Checkpoint

Phase 25.6C-2E completed; developer reported **3,381 passed** and clean
compilation/diff checks. Commit `fd24e47967c60734f2400fe1ed1b28084e093152`
was pushed to `feature/instagram-integration`; local and remote hashes matched,
and the working tree was clean. Phase 25.7 has not begun.

---

## ADR-087 — Centralize Application Notifications Without Coupling Features to Qt Delivery

**Status:** Accepted and implemented — November 26, 2026.

**Decision:** Use an immutable provider-independent notification model and bounded in-process manager, with a Qt bridge and one dismissible MainWindow display. Feature pages emit structured outcomes; inline context feedback remains. Listener failures are isolated and bridge shutdown removes the original callback identity. No persistent inbox is implied.

**Consequence:** Accounts and Posts share consistent severities and lifecycle feedback without requiring provider services to depend on widgets.

## ADR-088 — Invalidate Verification Feedback on Credential Mutation

**Status:** Accepted and implemented — November 26, 2026.

**Decision:** Wrap keyring storage with per-key revision tracking and retain the pending-cleanup guard for saves. Invalidate before attempted mutations, reject unstable revisions, and reconcile account/configuration/revision and presentation ownership before accepting asynchronous feedback. Track metadata only, not secrets. Preserve already accepted historical notifications.

**Consequence:** Stale verification results cannot legitimately represent a changed credential. External keyring edits and backend serialization are outside this mechanism.

## ADR-089 — Preserve Feature Ownership and Decompose AccountsPage by Responsibility

**Status:** Accepted and implemented — November 26, 2026.

**Decision:** Preserve the AccountsPage public import while separating page composition, layout, operations, verification and Facebook discovery. Mirror responsibilities in provider-oriented tests. Remove validated obsolete layer-first placeholders. Retain ADR-024/025 and ADR-077–079; avoid arbitrary size limits or empty hierarchy.

**Consequence:** Discoverability improves without a new architecture migration. Further refinement is deferred until Instagram integration is complete.

## ADR-090 — Present Safe Aggregate Publishing Outcomes

**Status:** Accepted and implemented — November 26, 2026.

**Decision:** Aggregate publishing results without raw exception messages; distinguish remote success, partial failure, persistence and cleanup warnings. Preserve existing retry semantics and use fixed user-facing remote-operation errors. Background publishing failure logging uses exception type. Do not expose credentials in notifications or inline errors.

**Consequence:** Users receive actionable outcomes without misclassifying remote success or leaking sensitive details. This extends, rather than replaces, ADR-082.

## November 26, 2026 — Verified Decision Handoff (Historical)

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

## ADR-091 — Reuse a Published Facebook Photo for Instagram

**Status:** Accepted and implemented offline; live verification pending.

**Decision:** Use Facebook-backed, operation-context-bound image URL resolution as the runtime default for assisted single-image publishing. Require exactly one Facebook account and one image when Instagram is selected. Preserve the visible Facebook publication and validate receipt identity and trusted CDN URLs. No external online hosting vendor is selected. This supersedes the unconfigured runtime default in ADR-085/086, not the standalone configuration model's safe default or provider abstraction.

**Context and consequences:** The developer rejected external online hosting and accepted publishing to Facebook first. Reuse avoids a separate hosting service but introduces a Facebook dependency and potential CDN expiration/recompression. Meta acceptance must be verified live. Instagram-only staging and durable receipt reuse are deferred, not approved by this decision.

## ADR-092 — Bind Instagram Credentials to Remote Identity

**Status:** Accepted and implemented offline.

**Decision:** Bind credentials to local UUID and remote Instagram identity; use verified migration and journaled replacement/cleanup, preserving account UUID. Discard unverified legacy credentials during incomplete-identity repair before metadata persistence. Recover according to persisted identity and guard pending cleanup.

**Consequences:** Tokens cannot be silently reused for a different identity through the normal workflow. Keyring and JSON are not a single atomic transaction; recovery and verification remain necessary. Use public coordinator interfaces rather than protected-member access.

## ADR-093 — Snapshot Publication Configuration and Validate Dependencies

**Status:** Accepted and implemented offline.

**Decision:** Capture routing and assisted-mode configuration per operation, reject duplicate accounts, validate remote media identifiers and album limits, isolate progress callback failures, and preserve per-account outcomes. Retry only eligible failed accounts; assisted Instagram requires an eligible Facebook dependency.

**Consequences:** A successful Facebook post is not repeated automatically to satisfy Instagram. Configuration changes do not replace the operation's captured routing policy. This is not a durable publication transaction.

## ADR-094 — Treat Unconfirmed Final Publication as a Distinct Outcome

**Status:** Accepted and implemented offline.

**Decision:** Distinguish uncertain final remote publication from ordinary failure and exclude it from Retry Failed. Preserve confirmed remote success across local persistence/cleanup failures. Advise users to inspect destinations before submitting again. Do not automatically clean up remote media after an uncertain final visible publication.

**Consequences:** Reduces unsafe retries but cannot guarantee exactly-once publication. Persistent reconciliation, fresh manual submission protection and orphan media handling remain future audit concerns. WordPress status-only classification has limitations.

## ADR-095 — Validate Image Contracts and Decode Before Acceptance

**Status:** Accepted and implemented offline.

**Decision:** Enforce model/profile types, positive integer dimensions, finite ordered positive aspect ratios and supported formats. Copy profile configuration and validate enum keys. Verify image structure, matching format and pixel decoding; treat Pillow decompression warnings/errors as validation failures. Preserve Facebook metadata-only validation as a separate contract.

**Consequences:** Invalid inputs fail early and consistently; no new arbitrary platform file-size limits. Python 3.12 warning-filter concurrency, mutable source paths, direct processing and output ownership remain audit items. No guarantee of full animated-frame validation.

## December 4, 2026 — Verified Decision Handoff (Historical — superseded by December 15)

### Verified checkpoint

- Source archive: `SocialFlow_Python Pycharm(7).zip` (630 entries, 623 Python files, 295 `test_*.py` files, six Markdown files and `pyproject.toml`; CRC check passed).
- Branch: `feature/instagram-integration`.
- Code commit: `d3635b3bd6ac339be7356a09e28ce41a24fd41bc` — `fix(images): harden image validation and destination profiles`.
- Push advanced `188c322` to `d3635b3`; developer confirmed matching HEAD and remote-tracking hashes and clean working tree before documentation edits.
- Latest commit: 16 files, 1,394 insertions, 40 deletions; 251 additional passing tests relative to `188c322`.
- Developer-reported final full regression: `QT_QPA_PLATFORM=offscreen pytest -q --tb=short` — **5,719 passed in 15.27s**. Facebook module: 855 passed; Facebook image validators: 90 passed (before final formatting cleanup). No failures or warnings reported in final run.
- Documentation review is not a new test execution, desktop smoke test or live API verification.

### Development milestones since November 26

| Code checkpoint | Milestone |
|---|---|
| `14d7578e` / `fe2a0c11` | Facebook-assisted publishing and runtime default |
| `2980c319` | Assisted dependency and retry validation |
| `e597d55b` | Identity-bound Instagram credentials and secure identity replacement |
| `166c15d2` | Public account coordinator interfaces |
| `43698e25` | Publishing orchestration and credential validation |
| `b8d124c` | Remote media IDs and album limits |
| `188c322` | Unconfirmed publication and unsafe retry protection; 5,468 passing tests |
| `d3635b3` | Image validation and destination profiles; 5,719 passing tests |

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

## December 15, 2026 — Current decision handoff (Historical — superseded by December 16)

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
### Implementation history since previous checkpoint

| Commit | Scope |
|---|---|
| `06bdd714` | Image processing and conversion |
| `c3c03324` | Image preparation and atomic output ownership |
| `ab4d5d96` | Prepared-image cleanup and interruption handling |
| `d8938043` | Image selection, previews and busy-state |
| `c747679d` | Publication history integrity and persistence safety |
| `c2398ae0` | WordPress publication metadata |
| `1694bbe6` | Credential deletion and sanitized logging |
| `0d238f52` | WordPress transport and remote media previews |
| `319c3524` | Facebook/Instagram HTTPS URL validation |
| `ea647b3e` | Private application storage and log permissions |

Commit identifiers are from prior developer reports and conversation handoff; the ZIP does not independently establish Git history.

### ADR-096 — Preserve architecture while refactoring internal responsibilities

**Status:** Accepted. Internal maintainability refactoring precedes further live verification. Preserve architecture and behavior; isolate work on dedicated branch. Terminal-first guarded batches replace manual edits for this phase. Specific extraction designs were proposals at this checkpoint; the December 16 decisions record their implementation.

---

## December 16, 2026 — Refactoring decisions and integration gate (Historical — superseded by December 17)

### Verified checkpoint

- Repository: [SocialFlow](https://github.com/damir-bubanovic/SocialFlow).
- Refactoring baseline: `ea647b3ec91f3bc37cc647e8ca6576db1ad9e09f`, on `feature/instagram-integration`. Baseline offline regression: 6,797 passed in 17.95s.
- Latest code checkpoint: `838b86cd7322a503e2b812e53a26a1530f89bb90` — `refactor(tests): split PublishingController tests by responsibility`.
- Branch: `refactor/code-maintainability`, tracking `origin/refactor/code-maintainability`; successful push and matching local/remote HEAD reported. Working tree clean before this documentation update.
- Final offline regression: **8,103 passed in 19.12s**, 1,306 more cases than baseline. Architecture/composition selection: 112 passed in 1.11s. Python 3.12.3; dependency check and Git diff checks passed.
- The supplied `SocialFlow_Python Pycharm(2).zip` was inspected: 1,060,444 bytes, 782 entries, CRC check passed; 775 Python files, including 347 production modules and 387 test modules (386 tracked plus one ignored local live-test module); six root Markdown documents. A ZIP is not independent proof of Git ancestry.
- All test results and Git state above are developer-reported terminal evidence. Documentation editing does not rerun tests, perform a live API request, merge branches or publish a release.

### ADR-097 — Responsibility-focused composition and UI coordination

**Status:** Implemented and offline-verified. Continue the feature-first architecture. Build narrowly scoped dependency groups in application composition, and keep Qt page facades and public signal/constructor contracts while extracting workflow coordinators. Avoid a new service locator or global mutable operation state. Consequence: more focused modules and explicit wiring; coordination/lifecycle tests remain necessary.

### ADR-098 — Shared provider infrastructure with segregated capabilities

**Status:** Implemented and offline-verified. Reuse shared HTTPS transport primitives and Graph contracts/classification, preserve provider-specific policies and error semantics, and expose narrower WordPress read/write/lifecycle/media capabilities. Share common verification worker/controller lifecycle without collapsing provider ownership. Consequence: less duplicated infrastructure with dedicated boundary tests; live API behavior remains unverified.

### ADR-099 — Separate publication planning, account execution and history persistence

**Status:** Implemented and offline-verified. Resolve a stable operation snapshot and plan once, execute each account with operation-local receipt tracking, record successful history independently, preserve original result order and public signatures. Do not convert a local persistence failure into a remote failure, or treat an unconfirmed remote outcome as safely retryable. Consequence: isolated tests for each responsibility plus end-to-end orchestration regressions.

### ADR-100 — Reorganize tests without reducing behavioral coverage

**Status:** Implemented and offline-verified. Split large suites by workflow, extract only verified shared helpers, preserve original test/fixture definitions and collected behavior. Test-only batches must not alter production source. Consequence: additional modules/import lines, smaller focused suites and unchanged R6 collected case count.

### ADR-101 — Separate offline refactoring closure from live and integration approval

**Status:** Proposed integration order, pending developer approval for live actions and main merge. Maintainability scope is complete; 8,103 passing offline cases are evidence, not proof of provider acceptance. Keep the synchronized refactor branch as the candidate until controlled live verification and corrections. Do not merge old branches individually when ancestry already includes them. Preserve local-only files and require explicit authorization for pushes, integration and remote publication.

### Git integration and release gates

The developer's remote ancestry audit found every fetched remote branch incorporated in `origin/refactor/code-maintainability`:

- `origin/main` at `d1d9150`
- `origin/feature/facebook-pages-integration`
- `origin/feature/instagram-integration`
- `origin/refactor/feature-first-architecture`
- `origin/refactor/code-maintainability`

No remote branch was reported outside that ancestry. There is no need to merge each feature branch individually. The earlier local Facebook alignment branch is represented in main's merge history. Main has not yet been advanced. Keep old branches until integration and verification are complete. Update and push the five public Markdown files to the existing refactor branch first; keep `AGENTS.md` and `tests/wordpress_live_test/` local-only. Re-fetch and recheck ancestry before a developer-approved integration into main. Prefer a fast-forward or normal reviewed merge when history permits; no force push, branch deletion or automatic merge.

Recommended next sequence: finish documentation commit/push, perform controlled live verification on the synchronized refactor branch, fix and regress any confirmed defects, obtain explicit integration approval, then merge and validate main. If the developer elects to integrate first, that is a separate explicit decision; main must not be described as live-verified until the live gates pass.

### Pending live verification and deferred scope

- Earlier Linux startup/GUI smoke evidence (before refactoring): SecretService keyring available, WordPress and Facebook accounts displayed, local history and three remote WordPress posts loaded, empty Trash, PNG/WebP selection and previews observed. This does not certify the refactored application.
- WordPress tag retrieval previously showed a generic failure. Rejection of `X-WP-TotalPages: 0` for an empty catalog is a hypothesis, not a confirmed cause; no fix has been made. Reproduce and inspect sanitized diagnostics before changing code.
- Settings navigation displays Accounts rather than a dedicated Settings page. Dedicated Settings UI remains deferred.
- Instagram account creation and live publication remain pending. The implemented runtime uses a Facebook-backed single-image workflow; no standalone upload/hosting, carousel, video, Instagram tag publishing or additional hosting backend is approved. A successful Facebook publication is not rolled back because Instagram fails. Never automatically retry an unconfirmed final publication.
- Live WordPress, Facebook and Instagram permissions, API acceptance and destination behavior still require verification. Windows validation and packaging remain pending.
- Scoped security review is not a security guarantee. Concurrent hostile filesystem changes, ancestor symlinks, legacy permissions, Windows ACLs, cross-process locking, directory fsync and durable remote reconciliation remain limits or deferred topics.

------------------------------------------------------------------------

## December 17, 2026 — UI icon decisions and live verification handoff (Historical — superseded by December 18)

### Verified checkpoint

- Code: `ae984d2d7b062a39c1f88183e72843dd3788134e` (`feat(ui): finalize publish icons and notification color handling`).
- Branch: `refactor/code-maintainability`. Developer-reported push advanced origin from Documentation 024 (`82e25bc`) to `ae984d2`; subsequent fetch, status and full SHA comparisons confirmed a clean working tree and matching local/remote HEAD. This documentation revision is not yet committed or pushed.
- Latest offline regression: **8,521 passed in 19.50s**, versus 8,103 at the pre-UI refactoring checkpoint (+418 collected cases, including parametrization). All seven final Linux desktop visual checks were developer-confirmed.
- Source evidence: the December 17 archive `SocialFlow_Python Pycharm(2).zip` (1,086,109 bytes; 794 entries; CRC clean) contains 787 Python files: 353 under `src/` and 434 under `tests/`, including 391 `test_*.py` files (390 outside the local live-test tree). It includes six root Markdown documents and `pyproject.toml`. Archive counts are filesystem inventory, not verified Git tracking counts.
- This update reviews the supplied source and developer-reported terminal/GUI results; it does not rerun tests, independently query GitHub, perform a live publication, or certify Windows/release packaging.

### ADR-096 — Use a centralized QtAwesome icon library

**Accepted.** An initial custom SVG provider passed basic tests but showed clipped icons in the desktop GUI. Adopt the approved QtAwesome 1.4.2 dependency rather than maintain individual SVG paths and manual HiDPI rendering. Keep semantic names behind `socialflow.ui.icons.get_icon`; action views use `set_button_icon`. Standard action icons are 18 logical pixels, compact password icons 16; provider scale factor is 0.75. Color defaults to the current application's ButtonText at creation; accept validated explicit QColor for exceptional surfaces. Preserve native QtAwesome disabled rendering rather than implement a separate engine. Benefits: consistent library, fewer rendering paths, testable API. Costs: extra runtime/transitive dependency and future packaging/font-license notice verification.

### ADR-097 — Organize shared presentation primitives into small packages

**Accepted.** Use `ui/icons/` for icon definitions/provider and button configuration and `ui/widgets/` for interactive reusable controls. Mirror the structure under `tests/ui/`; public package imports decouple feature views from internal files. Do not move feature-specific business logic into shared presentation code or add abstractions without a current need. Reuse shared helpers, retain visible action labels and signals, avoid redundant icon-plus-text symbols. Regression tests should verify actual rendered icon identity/size and label, not only non-nullness.

### ADR-098 — Use state-based password visibility and centered primary tab groups

**Accepted.** The icon reflects current state (crossed eye hidden, open eye visible), while tooltip/accessibility name describes the next action. Reusable Qt button owns masking, state and reset; account form owns when credentials are cleared and when visibility is reset. Preserve keyboard accessibility and non-default-button behavior.

Native expanded QTabBar separated icon and label; stylesheet text-align and constrained native-label attempts did not meet visual acceptance. Use a focused `CenteredIconTabBar` subclass retaining native tab shapes and interaction but drawing icon and label as an explicitly centered group. Preserve existing indices and signals; test selection and rendering. GUI acceptance on Linux is not proof of all style, focus, RTL, scroll, narrow-width, or Windows/DPI cases. Do not use this custom renderer indiscriminately for unrelated tab types without validating them.

### ADR-099 — Match severity colors; defer dynamic theme management

**Accepted.** Keep notification severity foreground/background/border ownership with NotificationWidget and pass the foreground through the common icon helper; restore default when cleared. QtAwesome disabled mode follows the tested application palette (black enabled vs gray disabled); all 21 semantic icon cases distinguish normal/disabled images. Palette diagnostics showed existing explicit/default-rendered icons do not update automatically when the app palette changes, while newly requested palette-based icons use the new color. Explicit severity colors remain intentional. Native QtAwesome calls without explicit color did not solve runtime refresh in the tested setup. No existing theme manager, so defer registry/custom engine/global theme changes until dedicated theme management is approved; restarting can recreate icons with the detected palette. A fixed color override is not a global contrast guarantee.

### ADR-100 — Close tested UI feature without bypassing live and release gates

**Accepted.** Developer approved the icon scope, verified the GUI and ran the full offline suite. Commit meaningful complete features or architectural changes, not each small successful test step. Code was pushed and synchronized before the requested Documentation 025 update. Do not re-open completed UI/refactoring phases absent a confirmed defect; continue controlled live verification after reviewing/synchronizing documentation. Keep AGENTS.md and live-test files local-only. No automatic main merge, new provider scope, live write or retry of unconfirmed outcome follows from the visual feature approval.

### Live readiness and remaining limits

- Linux Mint desktop startup via `python -m socialflow` succeeded and the final icon GUI checks passed. The developer reported that the WordPress test site and admin login were accessible, and WordPress connection feedback was observed earlier in the app. Facebook and Instagram browser sessions were available. Browser login alone does not establish app credentials, required permissions, or destination identity; no current end-to-end remote publishing result is claimed.
- LT-1 has partial current evidence (startup and visual UI checks). Finish the remaining read-only startup/log, account/history/image and clean shutdown checks as needed on the synchronized checkpoint; then proceed to LT-2 account verification. Do not repeat completed refactoring or icon work.
- The reported WordPress tag retrieval failure remains unresolved. Empty catalog handling of `X-WP-TotalPages: 0` is an unconfirmed hypothesis; reproduce with sanitized diagnostics before changing code.
- The Settings tab has an icon but there is no dedicated Settings page. `MainContent._show_selected_page` handles Posts and Accounts only, so selecting Settings does not switch to a new page.
- Existing palette-based icons do not automatically refresh on runtime application palette changes. New icons use the current palette; restart after a system theme change if needed, provided Qt detects the new palette. A dedicated theme manager and dynamic icon refresh are deferred. Windows runtime, DPI/style differences and packaging/license-notice verification remain open.
- No new provider capability, credential storage format, API permissions, publication behavior or remote mutation is implied by visual icon changes. Preserve independent outcomes and never automatically retry an unconfirmed final publication.
- The earlier transport/storage/security boundaries and deferred limitations remain in force; offline tests are not a security guarantee or live provider sign-off.

## December 18, 2026 — Account UX, credential separation and transient status decisions (Documentation 026) (Historical — superseded by December 19)

### Verified checkpoint

- Branch: `refactor/code-maintainability`; code commit `dfc5f29` — `feat(accounts): improve credential management and reusable UI feedback`.
- Developer-reported push advanced `72d3b49` to `dfc5f29`. Subsequent fetch, status and abbreviated SHA checks confirmed matching local/remote HEAD and a clean working tree. Commit scope: 74 files changed, 4,529 insertions and 475 deletions (including the generalized conversion service and its renamed test). Documentation 026 is prepared after this code commit; its own commit/push is pending.
- Full offline regression: **8,752 passed in 23.40s** with `tests/wordpress_live_test/` excluded; +231 collected cases compared with the Documentation 025 baseline of 8,521. The developer reported clean staged diff checks and no tracked local-only files.
- Source evidence: `SocialFlow_Python Pycharm(3).zip`, 1,125,043 bytes, 808 entries, CRC clean; 801 Python files (361 under `src/`, 440 under `tests/`), including 397 `test_*.py` files (396 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. Archive inventory is not a Git tracked-file count.
- This documentation review uses the supplied source and developer-reported tests, GUI checks and Git evidence. It does not rerun tests, independently query GitHub, perform a remote mutation, or certify Windows/release packaging.

### ADR-102 — Feature-owned field guidance with reusable presentation

**Accepted.** Rather than bespoke tooltips and dialogs for each account field, use immutable FieldHelp content, FieldHelpButton/FieldHelpLabel and an escaped palette-aware tooltip helper. Separate short hover instructions and detailed click-based help; the hint is smaller and italic, with no unnecessary blank line. Keep WordPress/Facebook text in the Accounts module and only allow optional help URLs defined by the feature with valid HTTPS/host. The dialog is readable, selectable and keyboard-accessible; no browser action occurs unless the documentation action is clicked. Benefit: reusable, consistent help and lower duplication; trade-off: provider-specific instructions must be kept current. Extend to other fields when required rather than claiming Instagram onboarding is complete.

### ADR-103 — Store discovery and publishing credentials separately

**Accepted.** The Facebook User access token is for Page discovery and the selected Page access token is for publishing/verification. Preserve the existing Page key and add a separate stable User key tied to the account UUID. Store both through the existing keyring abstraction, not metadata JSON or one-way hashes: bearer secrets must be retrievable for legitimate authorized requests. Restore the actual stored User value masked, allow intentional reveal/copy, and display saved Page metadata without pretending to rediscover it. Nonblank User token is saved only on explicit create/update; blank means preserve. A User-token save failure is a partial-success warning, not reason to undo a saved publishing account. Stored credentials are not necessarily valid; no guaranteed permanence/expiry introspection, scheduled reminder, or automatic refresh is implemented. User-token entry does not replace the Page key or directly establish publication readiness.

### ADR-104 — Verify Page identity before remote Facebook writes

**Accepted.** Use one shared read-only Page identity/access guard for Verify connection and Facebook publishing adapter preflight. Validate the configured decimal Page ID, nonempty token and matching Graph response identity; reject missing/mismatched credentials before any upload/feed write. Explain rejected access and known permission/OAuth codes with safe user guidance instead of raw provider response. The extra read adds request cost and may fail even when a publish could otherwise work; it prevents attempting writes with the wrong identity or known rejected credential but cannot guarantee write authorization or predict token expiry. Keep failure-before-write distinct from an unconfirmed final write; do not relax duplicate-post prevention or dependency-aware retry rules. Preserve per-account results and assisted Instagram receipt constraints.

### ADR-105 — Centralize transient notification appearance and dismissal

**Accepted.** Both global and inline notification presentations use a shared severity icon/color model and a shared timeout policy (10,000 ms success/info; 20,000 ms warning/error; no automatic timeout for progress). Each widget owns an independent restartable single-shot timer; manual clear cancels it. Clearing/replacing inline verification feedback releases its credential revision/presentation ownership so stale events cannot invalidate new messages. Keep provider/domain status mapping in AccountStatus and presenter; generic UI only renders severity/message. Dismissal concerns presentation, not job cancellation or modification of outcome/history. Trade-off: messages are transient, so retain actionable per-account results and do not infer success from disappearing feedback. Existing fixed severity colors and deferred runtime theme refresh remain intentional.

### ADR-106 — Explicit sensitive-text copying and Qt lifecycle guards

**Accepted.** Generalize existing PasswordVisibilityButton to support named sensitive text and visibility notification. Integrate a reusable SensitiveTextCopyButton with the Facebook User field: copy only when revealed, enabled and nonblank; copy actual text to the system clipboard and acknowledge briefly with a checkmark. Never synthesize placeholder secrets. Remask on restoration/discovery, reset on account/platform change. Do not automatically overwrite clipboard contents after a timer; users must handle copied secrets carefully. Guard Qt object lifetime and incomplete Python attributes when event filters/signals/timers fire during construction or teardown. The regression that exposed `_secret_input` AttributeError reinforces that widget tests must include Qt teardown and broader suite lifecycle checks.

### ADR-107 — Recover obsolete Facebook and Instagram credentials uniformly

**Accepted.** Generalize the existing Instagram conversion cleanup use case to `UpdateAccountWithCredentialCleanup` and include both Facebook credential keys in account removal and conversion-away cleanup. Journal cleanup keys prior to metadata mutation, recheck persisted accounts on failure/recovery, delete inactive secrets and remove completed journal intent. Retain active account/provider credentials; partial failures produce actionable warnings and recoverable intent. Use the service in normal composition; legacy fallbacks do not have equivalent crash-recovery guarantees. No raw secrets in the journal and no promise of atomic transactions across the keyring and JSON. WordPress-origin conversion is not newly generalized by this change.

### ADR-108 — Separate account-connection acceptance from live publication and release

**Accepted.** Record full offline regression and developer-confirmed GUI/connection checks separately. Code `dfc5f29` was pushed and synchronized before the requested Documentation 026 update; do not repeat completed refactoring/UI phases absent confirmed defects. No automatic main merge or new provider scope. Complete outstanding controlled live tests on designated accounts, explicitly approve remote writes, preserve sanitized evidence, and request integration approval later. Existing earlier ADRs are retained as historical records; these newly numbered decisions extend the previous maximum ADR-101 (older repeated identifiers are not retroactively renumbered).

### Live readiness and remaining limits

- WordPress and Facebook account setup/connection verification were developer-reported successful in the live test environment. The developer also confirmed the revised tooltips, notifications, saved Page display, and restored masked Facebook User token with reveal/copy behavior in the Linux desktop app. These are connection/UI checks, not end-to-end live publication results. No credentials, account-specific identifiers or raw provider responses are recorded here.
- Facebook access checks run on user-requested Verify connection and as a read-only preflight immediately before Facebook publishing. There is no background token-expiration calendar, proactive days-before-expiry notification, automatic token refresh, or guaranteed permanent token. A successful Page identity check is not proof every publishing permission is available or will remain valid. Discovery validates the User token independently; a saved User token can still be expired even when the Page token works.
- The current field help covers WordPress credentials and Facebook discovery/renewal for an already registered Meta app. A full app-registration/use-case/permission-review walkthrough and Instagram-specific field help are not completed. Meta UI, token types, lifetimes and permission requirements may vary; consult the provider's tools/documentation and verify the actual token type and validity rather than assume the tokens are interchangeable. No app secret is needed in the SocialFlow account form.
- The prior WordPress tag retrieval issue remains unresolved; reproduce with sanitized diagnostics before changing code. The empty-catalog header hypothesis is not verified. Instagram professional account configuration/permissions and hosted-media/publication checks remain outstanding. No new live published content is evidenced.
- Settings still has no dedicated page. Runtime theme refresh, cross-platform runtime/DPI verification, packaging and license notices remain deferred. The established storage, network and publication-outcome safety boundaries remain in force; offline tests are not live-provider sign-off.

------------------------------------------------------------------------

## December 19, 2026 — Instagram credential safety and protected test execution (Documentation 027) (Historical — superseded by December 28)

### Verified development checkpoint

- Working branch: `refactor/code-maintainability`. The latest code and Documentation 027 are prepared for review and commit; no new commit SHA, push, clean working-tree state or remote synchronization is claimed.
- Developer-reported final offline regression: **8,954 passed in 42.51s**, excluding `tests/wordpress_live_test/`, with isolated data directories and headless Qt. `git diff --check` returned no output. The account-view regression passed **1,639 tests in 10.24s** after the final validation fix.
- Comparison: Documentation 026 recorded 8,752 collected passing cases; this checkpoint records 202 more. The pre-final-review milestone was 8,946 passed in 42.57s; the validation fix added eight cases.
- Source evidence: the December 19 archive `SocialFlow_Python Pycharm(6).zip` (1,174,089 bytes; 827 entries; CRC clean) contained 820 Python files (372 under `src/`, 448 under `tests/`), including 404 `test_*.py` files (403 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. All Python source in that archive parsed successfully. The final validation fix and its existing-test adjustment were made locally after this archive; their regression results are developer-reported. Archive counts are not Git tracked-file counts.
- This update uses the reviewed source and developer-reported test and GUI evidence; it does not independently rerun the full suite, query the current remote branch, perform a remote mutation, or certify Windows/release packaging.

### ADR-109 — Use distinct Instagram discovery and identity-bound publishing credentials

**Decision:** Implement Account discovery using an optional per-account Meta User token, with its own secure key. Keep publication and verification on the existing identity-bound access-token key. Discovery results are temporary until explicit account creation/save; the saved label represents metadata, not current remote discovery or validation. Form masking and copying reuse the shared widget policy.

**Rationale:** A User token and a Page-derived publishing credential have different roles. Independent persistence allows repeated discovery without overwriting the publishing credential, supports existing manually configured accounts and avoids binding publication to a stale discovered account.

**Consequence:** User-token storage/restoration is optional and independent of verification. Blank or unchanged input preserves the stored value. A saved User token can be invalid even if publication credentials work. Cleanup handles the account-scoped User token on removal/conversion; identity replacement preserves that scope.

### ADR-110 — Share discovery infrastructure without merging provider-specific behavior

**Decision:** Share worker/controller lifecycle and safe error delivery across Facebook and Instagram. Keep their services, parsers/models and UI coordination provider-specific. Accept Instagram results only for the originating account/platform/discovery generation; protect inline feedback from stale results.

**Rationale:** Qt thread ownership and cleanup are genuine shared behavior. Provider response shapes, account metadata and credential semantics differ.

**Consequence:** Discovery is bounded, explicit and asynchronous. Do not silently follow arbitrary next-page URLs or automatically select a remote identity. One-page discovery and stale global progress dismissal remain known limitations.

### ADR-111 — Verify Instagram identity before publication

**Decision:** Use the same read-only identity check for connection verification and the Instagram publisher preflight. Send the credential in the Authorization header for GET; validate expected identity and map credential/permission errors to safe user feedback.

**Rationale:** A valid-looking token alone is insufficient to identify the intended destination. Failing early avoids Instagram media creation after a rejected identity check.

**Consequence:** No guarantee of all write permissions or token lifetime follows from a successful read-only check. Preserve existing outcome-unknown and dependency-aware retry safety rules; do not broaden retry based solely on a successful preflight.

### ADR-112 — Validate before destructive provider conversion or credential persistence

**Decision:** Reject incomplete or invalid Instagram identities before account creation or conversion when a nonblank publishing token is supplied. Keep existing same-provider identity validation and require a replacement token on identity change. Allow the pre-existing metadata-only draft behavior when no publishing token is supplied.

**Rationale:** Final review reproduced two failure paths with synthetic in-memory accounts: metadata could be persisted before the identity-bound key generator raised ValueError, and conversion could delete old Facebook credentials before that failure. An early boundary check prevents these partial changes without weakening the low-level key validator.

**Consequence:** Eight regression cases reject invalid creation/conversion without changing the existing account, stored credentials or journal. Existing cleanup-warning tests use valid target metadata so they still exercise the intended failure path. Keep this check before all repository or credential operations.

### ADR-113 — Isolate offline application storage and keyring state

**Decision:** Require isolated data-home environment variables before offline pytest and a root autouse fixture that sets a test-local data directory and in-memory keyring operations. Exclude local live-test code explicitly.

**Rationale:** Ordinary tests must not operate on a developer's real account JSON, publication history or keyring. Independent test state also avoids accidental credential reuse between cases.

**Consequence:** Treat test-data and real-user-data paths as separate boundaries; the fixture does not block all network requests. Continue to use isolated transports and explicit authorization for live work. Keep credentials, live-test files and local AGENTS instructions out of public commits and shared source archives.

### ADR-114 — Close an offline development checkpoint without declaring live-provider sign-off

**Decision:** Accept the developer-confirmed account connection checks and the green offline regression as the current development milestone. The developer deferred new live discovery and publication gates while proceeding to review, documentation and Git synchronization.

**Rationale:** A tested feature implementation and a successful read-only connection are useful independent milestones, but neither establishes live publication success.

**Consequence:** State the verification level explicitly. Require separate user authorization/evidence for remote content operations and main integration. Track the Git state only after actual commit/push/fetch evidence.

### Live readiness and remaining limits

- The developer verified WordPress, Facebook and Instagram account connections in the Linux desktop application, including after restarting. Instagram's existing manual configuration, saved-account label and masked publishing token were observed working. The discovery User-token input was empty because the developer had never supplied one; this is expected behavior and is not a failed credential restore.
- Discovery, separate User-token persistence and restoration have automated coverage. A live discovery/selection/save/restart round-trip with an actual User token is not evidenced. The developer elected to proceed with the code/documentation checkpoint without requiring that live gate or a new live publication first.
- Successful connection verification is read-only identity/access evidence, not proof of all publishing permissions or future token validity. Credential errors are surfaced during explicit verification, discovery or publishing; no background expiration scheduler, proactive days-before-expiry notification, automatic refresh or permanent-token guarantee is implemented.
- Current Instagram publishing is single-image, through the existing configured hosting boundary (Facebook-assisted in the current desktop composition). Confirm a successful Facebook receipt and hosted media before attempting assisted Instagram publication. No new live publication, edit or destructive provider operation is evidenced by this checkpoint.
- Discovery is bounded to one response batch (default 25 Pages, configurable up to 100 through the service); pagination is not implemented. A discarded discovery request may leave a global progress notification visible until dismissed/replaced. Its late account results are rejected, and controls are restored when the worker finishes.
- The previously reported WordPress tag retrieval issue remains open; reproduce with sanitized diagnostics before changes. Settings, runtime theme refresh, cross-platform runtime/DPI checks, packaging and license notices remain deferred. Do not equate this development checkpoint with release readiness or a merge to main.

------------------------------------------------------------------------

## ADR-096 — Accept Valid Empty WordPress Collections and Bound Composer Growth

**Status:** Accepted, implemented and tested.

An empty first-page tag/category list with zero total pages is valid, not a remote retrieval failure. Continue to reject malformed, inconsistent and out-of-range pagination metadata. Compact checkable selectors share visual conventions while categories retain IDs and hierarchy. Maximized startup and a scrollable editing column address observed screen-size/monitor issues without forcing a larger application window. This supersedes the earlier open empty-catalog issue, not the existing provider pagination and remote lifecycle safety contracts.

## ADR-097 — Preserve Rich Text Independently from Legacy Plain Text

**Status:** Accepted, implemented and tested.

Use optional, versioned rich-text documents with a matching plain-text representation in Post, persistent history and retry snapshots. No new dependency or database migration is needed. The composer uses Qt rich editing for explicit user formatting and does not automatically accept arbitrary formatted paste. Capture real document styles, restore through validated rendering and reject a text mismatch before replacing editor content. Legacy posts retain their established behavior. This avoids treating Qt HTML as a universal provider protocol.

## ADR-098 — Render by Destination Rather Than Promise Identical Appearance

**Status:** Accepted, implemented and tested.

WordPress rich content uses constrained HTML and native Gutenberg blocks where supported, with Custom HTML fallback for structures not representable by native blocks. Shared validated plain-text projection for Facebook and Instagram preserves readable content, links and list markers, not visual font/color/size styles. Validate the Instagram converted caption against the existing 2,200-character bound before external writes. Use the same renderers for previews and publishers. Do not imply that different WordPress themes, fonts or editors will reproduce the local appearance exactly. This extends the destination-specific preparation decisions while preserving prior identity/access, retry and image contracts.

## ADR-099 — Keep Language Identification Visual and Settings Private

**Status:** Accepted, implemented and tested.

Retain colored language underlines and add configurable English/Croatian visual fonts or both. Default behavior is colored underlines. Store validated preferences as versioned private JSON with atomic save and explicit user intent. Exclude icon-only fonts and handle unavailable saved families with generic fallback. Automatic formatting is a transient syntax-highlighter overlay, not a published text style; manual font/underline styles take precedence. Applying preferences is not a content edit and must not invalidate selective retry. This supersedes the earlier deferred Settings milestone only for editor appearance; runtime theme refresh remains deferred.

## ADR-100 — Provide Offline Destination Previews as Advisory UI

**Status:** Accepted, implemented and tested.

The application-level builder reuses real destination text renderers and supplies immutable preview data to Posts via dependency injection. No account connection, remote read/write, or publication/image transformation is required. Preview displays WordPress title, rich or plain text, advisory content warnings, converted Instagram caption count and selected original local images. Block external resource loading and link navigation, use bounded shared thumbnail decoding and preserve the original draft and retry state. Do not represent previews as exact remote appearance, full validation or readiness certification.

## December 28, 2026 — Decision and verification handoff (Documentation 028) (Historical — superseded by January 1, 2027)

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

## ADR-115 — Distinguish Read-Only Facebook Access from Publishing Authorization

**Status:** Accepted, implemented and live verified for the reported renewal workflow.

A successful Page identity check is not sufficient proof that the token grants the right to publish content. Keep `pages_manage_posts` in the existing account help along with the other required Facebook scopes; Page task authorization is a separate concern. Correct the missing grant by renewing the User credential and rediscovering/saving the identity-bound Page token, not by weakening authorization, bypassing preflight or changing the upload algorithm. Log only the fixed operation name and available numeric HTTP/Graph error metadata at the Facebook publishing-service boundary for identity and photo failures. Preserve original exceptions and unknown-outcome semantics. Do not infer the original numeric error from the user-facing message alone.

## ADR-116 — Reuse Inline Notifications for Per-Account Publication Feedback

**Status:** Accepted, implemented and tested; successful dismissal/appearance live verified.

Use `InlineNotificationWidget` as the base for PublishStatus, with shared severity appearance, plain-text rendering, a single restartable dismissal timer and X button. Aggregate the result lines of one publication request in a single box. Clean success expires under the existing ten-second policy; progress is persistent and not manually dismissible, while failures and warnings persist until user dismissal or reset. Do not duplicate timer/visual machinery or alter the separate global notification policy. New progress must cancel stale timers. Explicit error/warning severity is passed by preparation/retry callers. Use lowercase `set_text()` for this component; do not rename unrelated Qt APIs.

## ADR-117 — Keep Notification Dismissal Separate from Publication State

**Status:** Accepted, implemented and tested; completed-result reset live verified.

Dismissing feedback must not mutate remote content, publication history or retry eligibility. New Post is a separate explicit draft-reset action: when idle, clear the editor and status and invalidate previous selective retry while preserving account selection. Block it while publishing or WordPress preparation is active. Preserve confirmed failure versus uncertain outcome, independent destination results and assisted-retry dependencies. Persistent warning text must not convert a remote success into a failed publication.

## ADR-118 — Retain Facebook-Assisted Instagram Until Independent Hosting Is Designed

**Status:** Accepted current limitation; assisted workflow live verified.

The current desktop composition uses a successfully published Facebook photo receipt and a validated hosted image URL to publish one image on Instagram. An Instagram-only selection is rejected before publication; do not create an unselected Facebook post implicitly. The existing image URL provider abstraction is the extension boundary for future independent hosting. Design hosting, credentials, public media lifetime, cleanup and uncertain-outcome handling before changing this dependency. The successful combined test does not establish a general Instagram-only or carousel publishing capability.

## January 1, 2027 — Decisions and verification handoff (Documentation 029)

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