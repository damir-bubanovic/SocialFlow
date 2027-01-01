# SocialFlow --- Development Guide

> **Current checkpoint — January 1, 2027 (Documentation 029):** WordPress publishing (including rich formatting), Facebook Page text/single-image/multiple-image publishing and Facebook-assisted single-image Instagram publishing are live verified in the developer's Linux Mint checkout. Missing Facebook publishing permission was resolved by renewing the authorized token; sanitized publishing diagnostics and styled, dismissible per-account publishing feedback are implemented. **9,817 offline tests passed in 48.56s.** Code commit 0d5e962 is synchronized with origin on refactor/code-maintainability; Documentation 029 is prepared and its commit/push is pending. The January 1 section at the end of this document is authoritative; older dated checkpoints and original planning sections are historical.

**Historical handoff (October 31, 2026):** Section 38 records an earlier source snapshot and WordPress verification handoff; see Section 49 for the current workflow. Earlier checkpoint counts are historical.


## 1. Purpose

This document describes how to set up, develop, test, and verify
SocialFlow.

It should contain the commands and procedures needed by a developer
working on the project.

Update this document whenever the development workflow changes.

------------------------------------------------------------------------

## 2. Supported Development Platforms

SocialFlow targets:

-   Linux
-   Windows

The initial development environment is Linux Mint.

Platform-specific instructions will be added as they become necessary.

------------------------------------------------------------------------

## 3. Python

SocialFlow is developed in Python.

Initial development version:

``` text
Python 3.12
```

The project currently uses Python 3.12.3 on the primary Linux
development environment.

The minimum supported Python version will be formalized before release.

------------------------------------------------------------------------

## 4. IDE

The primary development IDE is PyCharm.

IDE-specific files are local development files and are not committed to
Git.

The project must not depend on PyCharm in order to build, test, or run.

------------------------------------------------------------------------

## 5. Repository

Remote repository:

``` text
https://github.com/damir-bubanovic/SocialFlow.git
```

Primary branch:

``` text
main
```

Normal development work should be performed from the local Git
repository and pushed after the relevant implementation and verification
steps are complete.

------------------------------------------------------------------------

## 6. Virtual Environment

SocialFlow uses a project-local Python virtual environment.

Expected directory:

``` text
.venv/
```

The virtual environment is excluded from Git.

### Linux

Create the environment:

``` bash
python3 -m venv .venv
```

Activate it:

``` bash
source .venv/bin/activate
```

### Windows

Create the environment:

``` powershell
py -m venv .venv
```

Activate it in PowerShell:

``` powershell
.\.venv\Scripts\Activate.ps1
```

The terminal prompt should normally indicate that `.venv` is active.

------------------------------------------------------------------------

## 7. Dependencies

Project dependencies are defined in the tracked `pyproject.toml`.

Do not treat the local `.venv` directory as the dependency definition.

Install SocialFlow in editable mode with development dependencies from
the project root:

``` bash
python -m pip install -e ".[dev]"
```

The current runtime dependencies are PySide6, Pillow, keyring, and QtAwesome (pinned to 1.4.2 in pyproject.toml; QtPy is transitive). The current
development dependencies are pytest and pytest-qt. JSON account persistence
uses Python's standard library and therefore adds no additional runtime
dependency.

Additional dependencies should only be added when implementation
requires them.

------------------------------------------------------------------------

## 8. Core and Planned Dependencies

Current technologies:

-   PySide6 / Qt 6 --- desktop user interface
-   QtAwesome 1.4.2 --- centralized icon rendering (QtPy transitive)
-   Pillow --- image processing
-   keyring --- OS-backed WordPress application-password storage
-   Python `urllib.request` --- WordPress HTTPS verification (standard library)
-   pytest --- automated testing
-   pytest-qt --- Qt testing where appropriate

Planned when implementation requires them:

-   SQLAlchemy --- broader relational database access
-   HTTPX --- live HTTP/API communication

Dependencies should only be added when the implementation actually
requires them.

Do not install libraries merely because they may be useful later.

------------------------------------------------------------------------

## 9. Project Structure

The intended source layout begins with:

``` text
SocialFlow/
├── src/
│   └── socialflow/
├── tests/
├── ARCHITECTURE.md
├── DECISIONS.md
├── DEVELOPMENT.md
├── FEATURES.md
├── README.md
└── .gitignore
```

Additional directories should be introduced incrementally as
functionality is implemented.

See `ARCHITECTURE.md` for the architectural organization of application
code.

### Code Organization

SocialFlow favors a predictable, hierarchical project structure with
small, focused modules and classes.

Code should be placed according to its responsibility so developers can
quickly determine where functionality belongs.

Development should favor:

-   meaningful file, class, method, and directory names;
-   small modules with clear responsibilities;
-   reusable components for genuinely shared behavior;
-   deliberate object-oriented design where it improves structure and
    testability;
-   separation of UI, application logic, integrations, persistence, and
    shared services.

Avoid generic catch-all modules such as `utils.py`, `helpers.py`, or
`misc.py` for unrelated functionality.

The full directory hierarchy should not be created in advance.
Directories and modules should be introduced incrementally as
implementation requires them. ---

## 10. Running SocialFlow

With the virtual environment activated and dependencies installed, run
SocialFlow from the project root with:

``` bash
python -m socialflow
```

The module entry point is `src/socialflow/__main__.py`. Application
creation and startup behavior live in `src/socialflow/main.py`.

------------------------------------------------------------------------

## 11. Testing

Testing is part of normal SocialFlow development.

The primary test framework is:

``` text
pytest
```

Qt-specific tests may use:

``` text
pytest-qt
```

The testing infrastructure is installed and active.

Run the complete **offline** suite with a fresh temporary data home:

```bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" \
LOCALAPPDATA="$test_data_home" \
QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short
```

The autouse fixture in `tests/conftest.py` also isolates application data and replaces keyring operations with a per-test in-memory store. Do not include the local live-test tree in offline testing. The environment prefix applies before collection; it is not a network sandbox. See the December 19 handoff for current test and Git procedures.

Run a single test file by passing its path under the same protected environment:

```bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" LOCALAPPDATA="$test_data_home" QT_QPA_PLATFORM=offscreen python -m pytest tests/ui/test_main_window.py -q --tb=short
```

Run multiple focused test files by passing each path to pytest with the same environment protection.

A feature is not considered complete until its relevant tests pass.

Bug fixes should include regression tests where practical.

------------------------------------------------------------------------

## 12. External API Testing

The normal automated test suite should not require live Facebook,
Instagram, or WordPress services.

Platform integrations should be designed so external communication can
be mocked, faked, or otherwise isolated during normal automated testing.

Real external API verification may be performed separately when
required.

Tests must never contain production credentials or committed access
tokens.

------------------------------------------------------------------------

## 13. Quality Checks

The project will establish automated quality checks as the Python
application foundation is created.

The final development workflow should include appropriate checks for:

-   automated tests;
-   code formatting;
-   linting;
-   type checking where adopted.

The exact tools and commands will be documented only after they are
selected and configured.

A quality tool should not be added without a clear project purpose.

------------------------------------------------------------------------

## 14. Standard Feature Workflow

Development should normally follow this sequence:

1.  Confirm the requirement in `FEATURES.md`.
2.  Review relevant architecture and decisions.
3.  Design the smallest appropriate implementation.
4.  Implement the feature.
5.  Add or update automated tests.
6.  Run the relevant tests.
7.  Fix failures.
8.  Run the required broader quality checks.
9.  Review the changes.
10. Update project documentation when necessary.
11. Commit the completed logical change.
12. Push it to GitHub.

Do not mark a feature complete simply because it appears to work
manually.

------------------------------------------------------------------------

## 15. Git Workflow

Before committing a completed development section, inspect the working
tree:

``` bash
git status
```

Review the changes when appropriate:

``` bash
git diff
```

Stage only the intended files.

Example:

``` bash
git add <files>
```

Commit with a concise message describing the completed logical change:

``` bash
git commit -m "<commit message>"
```

Push the current tracked branch:

``` bash
git push
```

The AI assistant should provide an appropriate commit message after the
feature or logical development section has been implemented and
verified.

The user normally performs the commit and push.

------------------------------------------------------------------------

## 16. Commit Guidelines

Commits should represent meaningful, verified units of work.

Prefer messages that describe the purpose of the change.

Examples of the intended style:

``` text
docs: add initial project architecture
feat: add application startup window
test: add image validation tests
fix: preserve Croatian characters in post content
```

Do not create commits solely to hide unfinished or failing work.

Do not push knowingly failing completed-feature commits to `main`.

------------------------------------------------------------------------

## 17. Documentation Workflow

The primary project documentation has separate responsibilities.

### `README.md`

Public introduction to SocialFlow.

### `FEATURES.md`

Functional requirements and project roadmap.

### `ARCHITECTURE.md`

Current technical architecture.

### `DECISIONS.md`

Significant technical and development decisions and their reasoning.

### `DEVELOPMENT.md`

Developer setup, commands, testing, and workflow.

### `AGENTS.md`

Local instructions for AI coding agents.

`AGENTS.md` is intentionally not committed to the public repository.

Documentation should be updated when implementation changes make
existing documentation inaccurate.

------------------------------------------------------------------------

## 18. Secrets and Credentials

Never commit sensitive information.

Examples include:

-   Facebook/Meta credentials;
-   Instagram/Meta credentials;
-   WordPress credentials;
-   OAuth tokens;
-   access tokens;
-   refresh tokens;
-   API secrets;
-   email-service passwords or tokens;
-   private keys.

Secrets must not be placed directly in source code.

They must also be excluded from:

-   tests committed to Git;
-   application logs;
-   error-report emails;
-   screenshots or sample configuration committed to the repository.

Use placeholders in documentation and example configuration.

------------------------------------------------------------------------

## 19. Local Runtime Data

Runtime data should not be committed.

Configured accounts are currently stored outside the repository as
`accounts.json` in the platform application-data directory:

``` text
Linux:   $XDG_DATA_HOME/socialflow/accounts.json
         or ~/.local/share/socialflow/accounts.json
Windows: %LOCALAPPDATA%\SocialFlow\accounts.json
```

Tests that construct `MainContent` isolate `XDG_DATA_HOME` to a pytest temporary
directory so automated tests do not touch a developer's real account data.

Examples of runtime data include:

-   SQLite application databases;
-   logs;
-   caches;
-   temporary files;
-   downloaded content;
-   `publications.json` local publication history;
-   generated image variants;
-   authentication tokens;
-   local user configuration where inappropriate for source control.

Relevant paths and extensions should be protected through `.gitignore`.

------------------------------------------------------------------------

## 20. Unicode and File Encoding

Project text files should use UTF-8.

SocialFlow must correctly handle Croatian and English content.

Important Croatian characters include:

``` text
č ć ž š đ
Č Ć Ž Š Đ
```

Developers should avoid conversions or file encodings that can corrupt
Unicode content.

Tests currently cover Unicode/Croatian preservation through account serialization and JSON persistence. Additional future workflows must add equivalent coverage as they are implemented.

------------------------------------------------------------------------

## 21. Linux Development

Linux Mint is the initial development platform.

Current project location on the primary development machine:

``` text
~/Software/SocialFlow
```

This path is machine-specific and must not be assumed by application
code.

Linux-specific setup, packaging, and verification commands will be added
as those parts of the project are implemented.

------------------------------------------------------------------------

## 22. Windows Development

Windows is a required target platform.

Windows-specific development and testing instructions will be added when
the Windows environment is established.

Application code must avoid assumptions about:

-   Unix-only filesystem paths;
-   Linux-only commands;
-   path separators;
-   Linux-specific credential storage;
-   Linux-specific process behavior.

Use cross-platform Python and Qt facilities where practical.

------------------------------------------------------------------------

## 23. Database Development

The current persistence implementation uses JSON-backed account and publication
repositories described in the Local Runtime Data section. They intentionally
require no database setup or general migration command. `JsonPublicationRepository`
contains a focused compatibility migration that assigns and persists IDs for
legacy publication records that predate stable `PublicationId` values.

SQLite with SQLAlchemy remains planned for the broader relational data layer,
but that database layer has not yet been implemented or added as a dependency.
When it is introduced, document:

-   database initialization commands;
-   schema-management strategy;
-   migration commands if migrations are adopted;
-   development reset procedures where safe;
-   testing database behavior.

Production/user data must not be committed to Git.

------------------------------------------------------------------------

## 24. Logging During Development

Application logging is configured in `src/socialflow/infrastructure/logging_config.py`
and initialized by `create_application()` in `src/socialflow/main.py`.
Logs are UTF-8 rotating files in `data_directory() / "logs" / "socialflow.log"`
(2 MiB per file, three backups). The data directory follows the existing
platform-specific Linux/Windows path logic. Startup tolerates filesystem
`OSError` from log setup with a generic warning. Never commit runtime logs.

Development logs should provide enough information to diagnose failures
without exposing secrets.

Runtime log files are not source files and should remain outside Git.

------------------------------------------------------------------------

## 25. Error Reporting During Development

Production error email reporting will be implemented as a dedicated
application service.

Development and automated tests must not accidentally send real
production error emails.

Testing should use a fake, mock, or otherwise controlled delivery
mechanism.

------------------------------------------------------------------------

## 26. Building and Packaging

The final packaging technology has not yet been selected.

SocialFlow must eventually produce distributable applications for:

-   Linux;
-   Windows.

The packaging decision will be made after the application foundation and
core dependencies are sufficiently stable.

Once selected, exact build commands and release procedures will be
documented here.

------------------------------------------------------------------------

## 27. Release Verification

Before a production release, development documentation should provide a
repeatable verification process covering at least:

-   complete automated tests;
-   formatting/linting/type checks that have been adopted;
-   Linux build;
-   Windows build;
-   application startup;
-   database behavior;
-   image processing;
-   authentication handling;
-   supported platform integrations;
-   logging;
-   production error reporting;
-   credential/security review.

Release procedures will be expanded as SocialFlow approaches its first
distributable version.

------------------------------------------------------------------------

## 28. Current Implementation Checkpoint

The latest user-reported green project checkpoint includes WordPress connection
configuration persistence, secure application-password storage and cleanup,
authenticated REST API connection verification, background Qt verification, and
responsive main-window shutdown, in addition to the earlier features.

The earlier checkpoint includes account CRUD/persistence, the
post editor, account-targeted publishing orchestration, image selection and
preview, destination-specific image preparation with cleanup, the generic tag
selection/retrieval/creation workflow, and local publication history with stable
identity, rule-based paragraph/post language detection, mixed-language UI
indicators, and publishing failure reporting. Only publishers that return
successfully can produce local publication records; live adapters are absent.
Successful publications can be persisted to `publications.json`,
listed by account, selected from the recent-post UI, and loaded back into the
editor. Legacy history without IDs is migrated in place. The developer reported **1081 passing tests** at the historical Phase 21.9.21 publishing-recovery checkpoint; the latest Phase 21.9.30 result is **1188 passing**. This is not a live API test.

Useful focused test commands include:

``` bash
pytest tests/ui/test_tag_selector.py
pytest tests/ui/test_post_editor.py tests/ui/test_posts_page.py
pytest tests/application/test_image_preparation_service.py
pytest tests/application/test_list_recent_publications.py
pytest tests/infrastructure/test_json_publication_repository.py
pytest tests/ui/test_recent_posts_list.py tests/ui/test_recent_posts_panel.py
pytest
```

The application can be launched from the activated project environment with:

``` bash
python -m socialflow
```

Live Facebook/Instagram integrations and live WordPress verification against
a real site remain outstanding. WordPress REST API connection verification and
text/image publishing are implemented. The current runtime composes
`WordPressPublisher` for WordPress accounts, `UnconfiguredPublisher` for
Facebook/Instagram, and `RoutingTagProvider` with a WordPress tag provider and null fallback. Unconfigured publishing
must fail visibly and must not be recorded as a successful publication. Platform API work should begin by implementing
adapters behind the existing application contracts rather than placing API
logic in UI classes. Local publication history
must not be described as remote synchronization: remote recent-post retrieval and text editing now exist for WordPress only, but they remain separate from local publication history.
The current publication JSON serializer also does not yet persist images or tags.

------------------------------------------------------------------------

## 29. Current Publishing Safety Regression Checks

Use these focused tests after changes to publisher configuration, publishing
status, or the Posts UI:

```bash
python -m pytest tests/application/test_unconfigured_publisher.py -v
python -m pytest tests/application/test_publish_post.py -v
python -m pytest tests/ui/test_publish_status.py tests/ui/test_posts_page.py tests/ui/test_main_content.py -v
python -m pytest -q
```

The latest developer-reported full-suite checkpoint is 1188 passing tests after Phase 21.9.30. This is not evidence of successful publishing against a live
WordPress server. Never substitute
`NullPublisher` in the production composition root to simulate success.

------------------------------------------------------------------------

## 30. WordPress Connection and Shutdown Regression Checks

WordPress account configuration (`site_url`, `username`) is persisted in account
JSON; application passwords are stored through the operating-system keyring.
The current verifier uses HTTPS `urllib` and the WordPress REST API current-user
endpoint. Its 10-second default socket timeout is not a guaranteed whole-request
deadline. WordPress text/image publishing is implemented through a separate REST client and publisher; live-server validation remains pending.

Run focused tests after changing WordPress connection settings, credentials,
verification, worker/controller signals, or shutdown:

```bash
python -m pytest tests/domain/connections -v
python -m pytest tests/application/test_save_wordpress_credentials.py tests/application/test_delete_wordpress_credentials.py -v
python -m pytest tests/infrastructure/wordpress -v
python -m pytest tests/ui/test_account_form.py tests/ui/test_accounts_page.py -v
python -m pytest tests/ui/test_wordpress_verification_worker.py tests/ui/test_wordpress_verification_controller.py -v
python -m pytest tests/ui/test_main_content.py tests/ui/test_main_window.py -v
python -m pytest -q
git diff --check
```

The normal test suite uses fake or mocked HTTP and credential dependencies; it
must not require a live WordPress site or real application passwords. On Linux
and Windows, separately verify that the configured OS keyring backend works.
Do not commit `AGENTS.md`, runtime credentials, or other local secrets.

------------------------------------------------------------------------

## 30A. WordPress Publishing and Media Cleanup Regression Checks

The production composition root (`src/socialflow/ui/main_content.py`) routes
WordPress accounts to `WordPressPublisher` with `UrllibWordPressPostClient` and
the shared OS keyring store. Facebook and Instagram still use
`UnconfiguredPublisher`. WordPress post creation supports text and prepared
images; media uploads generate Gutenberg image blocks. WordPress tag listing, confirmed creation of missing tags, and new-post tag assignment are implemented; remote-post retrieval and text editing use separate services. Editing existing remote tag assignments is implemented; remote images and other metadata remain pending.

After changing WordPress publishing, media handling, image preparation, or
publisher routing, run:

```bash
python -m pytest -q tests/infrastructure/wordpress/
python -m pytest -q tests/application/test_image_preparation_service.py
python -m pytest -q tests/application/test_publish_post.py
python -m pytest -q tests/ui/test_main_content.py
python -m pytest -q
git diff --check
```

Regression coverage includes preserving the original image-processing error
when partial-file deletion fails, continuing cleanup of remaining files,
reverse-order deletion of previously uploaded WordPress media on upload failure,
and logging media deletion failures. Post-creation failures do not trigger media
rollback. Do not use real credentials or a live WordPress site in the normal
pytest suite; live integration testing is a separate manual/controlled step.

**Historical test reporting:** The developer reported 1081 passing tests after Phase 21.9.21.
Documentation maintenance does not itself execute the full test suite.

WordPress publishing is invoked through the Posts page's Qt background
`PublishingController`/`PublishingWorker`. WordPress connection verification
uses its own worker/controller. The main window defers closing while either
operation is active.

------------------------------------------------------------------------

## 31. Keep This Document Practical

`DEVELOPMENT.md` should describe commands and workflows that actually
exist.

When tools or commands are introduced:

1.  Configure them in the project.
2.  Verify that they work.
3.  Add their exact usage here.

Avoid documenting speculative commands or development processes that
have not yet been established.

## 32. Background Publishing and Retry Regression Checks

After changes to publishing concurrency, progress, retry state, or worker
shutdown, run:

```bash
python -m pytest -q tests/application/test_build_retry_request.py
python -m pytest -q tests/application/test_publish_post.py
python -m pytest -q tests/ui/test_publishing_worker.py tests/ui/test_publishing_controller.py
python -m pytest -q tests/ui/test_posts_page.py tests/ui/test_main_window.py
python -m pytest -q
```

The retry request includes failed accounts only; changing text, publishing
language, accounts, images, or tags invalidates retry state. Background
publishing must not block the UI, overlap with itself, or cause the main
window to close before worker cleanup.

## 33. Publishing Diagnostics and Startup Regression Checks

After changes to classification, status formatting, persistent logging,
or startup behavior, run:

```bash
python -m pytest -q tests/application/test_error_classifier.py
python -m pytest -q tests/ui/test_publishing_error_formatter.py tests/ui/test_publish_status.py
python -m pytest -q tests/infrastructure/test_logging_config.py tests/test_main.py
python -m pytest -q
git diff --check
```

The startup tests cover log file creation, safe handling of log-directory
`OSError`, safe constructor diagnostics, and nonzero return values from
`run()` on startup failures. The logging tests cover repeated initialization
and switching directories. Publishing logs intentionally omit post text and
raw publishing exception messages.

**Open review items:** avoid duplicate startup log entries, examine resource
cleanup on startup failure, and ensure useful fallback diagnostics if file
logging cannot initialize. Production email reporting is not implemented.

## 33A. Phase 19 WordPress Remote Post Regression Checks

The application composes WordPress tag listing/creation, remote-post retrieval,
and remote-post text/tag updating in `src/socialflow/ui/main_content.py`.
Remote posts appear in a dedicated panel and are not the same records as
locally persisted publication history.

Run focused tests after changing WordPress post retrieval, editing, REST
adapters, or the Posts page:

```bash
python -m pytest tests/infrastructure/wordpress/test_urllib_wordpress_post_client.py -q
python -m pytest tests/infrastructure/wordpress/test_wordpress_post_retriever.py tests/infrastructure/wordpress/test_wordpress_post_provider.py tests/infrastructure/wordpress/test_wordpress_post_updater.py -q
python -m pytest tests/application/test_list_remote_posts.py tests/application/publishing/test_update_remote_post.py -q
python -m pytest tests/ui/test_remote_post_loading_worker.py tests/ui/test_remote_post_loading_controller.py -q
python -m pytest tests/ui/test_remote_post_updating_worker.py tests/ui/test_remote_post_updating_controller.py -q
python -m pytest tests/ui/test_remote_posts_panel.py tests/ui/test_remote_posts_panel_editing.py tests/ui/test_posts_page_remote_post_editing.py -q
python -m pytest -q
```

For WordPress tags, run:

```bash
python -m pytest tests/infrastructure/wordpress/test_wordpress_tag_provider.py tests/infrastructure/wordpress/test_wordpress_tag_client.py tests/infrastructure/wordpress/test_urllib_wordpress_tag_client.py -q
python -m pytest tests/application/test_routing_tag_provider.py tests/application/test_tag_services.py -q
```

The latest developer-reported full-suite checkpoint is **1188 passing tests** after Phase 21.9.30. These documents
were updated from the project ZIP and were not accompanied by a fresh test
execution.

### Manual smoke-test scope

With a controlled WordPress test account, verify authenticated remote-post
listing, account switching, selecting and editing text, successful save and
refresh, and a failed save that preserves the editor text. Verify that a
different WordPress account cannot update a post from an earlier selection.
Do not use production credentials in automated tests.

### Git documentation checkpoint

Keep `AGENTS.md` local and unstaged. After replacing the five public Markdown
files, review the diff before committing:

```bash
git diff --check
git diff -- README.md FEATURES.md ARCHITECTURE.md DECISIONS.md DEVELOPMENT.md
```

Commit only with explicit approval.

## 34. WordPress Tag Workflow Regression Checks (Phases 21.2–21.9.14)

WordPress publishing now resolves selected tags to remote IDs. Missing tags
are prepared and explicitly confirmed before creation. The UI coordinates
preparation, confirmation, creation, and publishing with separate Qt workers.
Run focused checks after changing the workflow:

```bash
python -m pytest tests/infrastructure/wordpress/test_wordpress_tag_resolver.py -v
python -m pytest tests/infrastructure/wordpress/test_wordpress_tag_name_normalizer.py -v
python -m pytest tests/ui/test_wordpress_tag_workflow.py -v
python -m pytest tests/ui/test_wordpress_tag_preparation_controller.py -v
python -m pytest tests/ui/test_wordpress_tag_creation_controller.py -v
python -m pytest tests/infrastructure/wordpress/test_wordpress_publisher.py -v
python -m pytest -q
```

These tests use controlled fakes/mocks; they do not prove live WordPress tag
creation or assignment.

## 35. Publishing Recovery and Window Lifecycle Checks (Phases 21.9.15–21.9.21)

Publishing worker/controller tests cover safe unexpected-error handling,
traceback logging, thread cleanup, idempotent shutdown, and restart after
failure. Posts-page tests cover stale retry-state clearing and a successful
second attempt after a worker exception. Main-window tests cover closing
after publishing success or failure and repeated close requests.

```bash
python -m pytest tests/ui/test_publishing_worker.py -v
python -m pytest tests/ui/test_publishing_controller.py -v
python -m pytest tests/ui/test_posts_page.py -v
python -m pytest tests/ui/test_main_window.py -v
python -m pytest -q
git diff --check
```

**Historical checkpoint:** The developer reported **1081 passing tests** after
Phase 21.9.21 and pushed those changes; a later result is documented in Section 37. Documentation editing does not count as
a test run. Keep `AGENTS.md` local-only; never stage or push it.

## 36. Remote WordPress Tag Editing Regression Checks (Phases 21.9.22–21.9.30)

The current WordPress remote-post editor supports changing content and tag
assignments. `RemoteTagSelector` displays names; REST updates use numeric IDs.
Do not conflate this selector with the new-post publishing `TagSelector`.

Relevant code:

- `src/socialflow/domain/post/remote_tag.py`
- `src/socialflow/domain/post/remote_post.py`
- `src/socialflow/application/tags/remote_tag_provider.py`
- `src/socialflow/application/tags/list_remote_tags.py`
- `src/socialflow/infrastructure/wordpress/wordpress_tag_provider.py`
- `src/socialflow/infrastructure/wordpress/wordpress_post_updater.py`
- `src/socialflow/infrastructure/wordpress/urllib_wordpress_post_client.py`
- `src/socialflow/ui/posts/remote_tag_selector.py`
- `src/socialflow/ui/posts/remote_posts_panel.py`
- `src/socialflow/ui/posts/posts_page.py`
- `src/socialflow/ui/workers/remote_tag_loading_worker.py`
- `src/socialflow/ui/workers/remote_tag_loading_controller.py`

Relevant tests include:

- `tests/domain/test_remote_tag.py`
- `tests/application/tags/test_list_remote_tags.py`
- `tests/infrastructure/wordpress/test_wordpress_post_parser.py`
- `tests/infrastructure/wordpress/test_wordpress_post_updater.py`
- `tests/infrastructure/wordpress/test_wordpress_tag_provider.py`
- `tests/ui/test_remote_tag_selector.py`
- `tests/ui/test_remote_posts_panel_editing.py`
- `tests/ui/test_remote_tag_loading_controller.py`
- `tests/ui/test_posts_page.py`
- `tests/ui/test_posts_page_remote_post_editing.py`

Run targeted UI checks:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/ui/test_remote_tag_selector.py tests/ui/test_remote_posts_panel_editing.py tests/ui/test_remote_tag_loading_controller.py tests/ui/test_posts_page.py -q
```

Run the complete suite:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

Regression scope: text-only saves omit tags; tag-only/combined saves send IDs;
empty tuples clear tags; checkbox changes update Save state; unknown IDs
remain selectable; delayed/failed catalog loads preserve assigned IDs;
account switching clears stale names; failed updates restore editing.

**Historical developer-reported full-suite checkpoint:** **1,188 passing tests**
after Phase 21.9.30, followed by a Git commit/push. The documentation update
did not rerun tests. Live WordPress integration remains unverified.

## 37. Qt Callback Lifecycle Regression Checks (Phases 21.9.31–21.9.59)

Later Phase 21.9 work strengthened asynchronous ownership and shutdown
behavior without expanding live platform coverage. In particular, the
publishing controller, WordPress tag-preparation controller, WordPress
tag-creation controller, and remote-post-loading controller forward worker
results/errors through guarded Qt slots. Do not reconnect worker signals
directly to public `.emit` methods: queued notifications could bypass
`_shutting_down` after a synchronous shutdown.

The three WordPress/remote loading controller suites each verify that
queued success and error signals are suppressed after shutdown and that
normal successful results precede `finished`. Publishing controller tests
also cover shutdown, callback ordering, request boundaries, and reuse.
PostsPage tests cover stale account callbacks, media-picker lifecycles,
publishing/retry state, and WordPress preparation cancellation/recovery.

Run these focused checks when changing those boundaries:

```bash
python -m pytest -q tests/ui/test_publishing_controller.py tests/ui/test_publishing_worker.py
python -m pytest -q tests/ui/test_wordpress_tag_preparation_controller.py tests/ui/test_wordpress_tag_creation_controller.py
python -m pytest -q tests/ui/test_remote_post_loading_controller.py tests/ui/test_posts_page.py
python -m pytest -q
git diff --check
```

For headless Linux Qt runs, prefix pytest with
`QT_QPA_PLATFORM=offscreen` if needed. Test doubles do not replace
live-site WordPress integration tests. Do not stage or commit `AGENTS.md`.

**Latest developer-reported full-suite checkpoint:** **1,478 tests passed** after Phase 21.9.59 (October 26, 2026). This documentation review did not execute pytest. The uploaded archive contains the three new remote-post-loading controller tests and the guarded-slot implementation.

## 38. October 31, 2026 — WordPress Categories Completion and Handoff

**Source snapshot:** `SocialFlow_Python Pycharm(20261031-223824).zip` (400 archive entries). This is the current development baseline; older ZIP names and counts in this document are historical. The developer reported a passing complete pytest suite and committed/pushed the Phase 21.9.72D2-C2 implementation. No tests were rerun for this documentation edit.

### Recent implementation sequence

1. WordPress featured image, excerpt, and title retrieval/editing; enforce WordPress-only required title when publishing.
2. Move to Trash, Restore as Draft, and asynchronous concurrency/lifecycle protections.
3. Accounts master/detail, saved-password eye toggle, explicit New/Edit modes, and platform selection placeholder.
4. Posts UI split into Create Post, My Posts, Trash; compact composer, two-column remote editor, and title-first recent-post presentation.
5. Phase 21.9.72: WordPress category domain/API/provider, hierarchical selection and creation UI, asynchronous loading/creation, Create Post publishing integration, My Posts category retrieval and editing, and account-aware lifecycle guards.
6. Phase 21.9.72D2-C2: category-aware update pipeline; `None` versus explicit empty tuple; save signals, category selector locking, stale callback rejection, catalog success/error handling, and regression tests for loading order, empty catalogs, failed saves, and account changes.

### Run and test

From the repository root with `.venv` activated:

```bash
python -m socialflow
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

Useful targeted UI checks for category editing:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q \
  tests/ui/test_posts_page.py \
  tests/ui/test_remote_posts_panel.py \
  tests/ui/test_remote_posts_panel_editing.py \
  tests/ui/test_remote_category_selector.py
```

Do not set `QT_QPA_PLATFORM=offscreen` for ordinary interactive desktop use. Continue to batch related tests into one pytest invocation. Test outcomes must be reported by the developer; never infer a new passing count from the existence of tests.

### Next session: live verification before WordPress sign-off

- Use a disposable post and the existing live WordPress test account; never include application passwords in source, tests, documentation, or logs.
- Confirm category list and hierarchy in Create Post; create a category with an optional parent; publish a draft with multiple categories and inspect WordPress results.
- Load the same post in My Posts; verify selected category IDs/names; change and clear assignments; inspect persisted WordPress behavior (including its default-category rules).
- Confirm unchanged title/content/excerpt/tags/featured media where those fields were not edited.
- Smoke-test account switching, failure recovery, Trash and Restore. Keep the recent-post limit; do not introduce pagination.
- If defects occur: use exact current source, implement focused fixes and batched regression tests, run the full suite, then commit/push a logical milestone.
- If all live checks pass: record WordPress sign-off and choose Facebook or Instagram for the next integration.

### Documentation and Git policy

These Markdown files were prepared at the end-of-day documentation checkpoint. Public files: `README.md`, `FEATURES.md`, `DEVELOPMENT.md`, `DECISIONS.md`, `ARCHITECTURE.md`. **`AGENTS.md` is local-only and must not be staged, committed, pushed, or distributed publicly.** After copying updated public files into the repository, review `git diff --check` and `git status`, then commit/push only the intended documentation files.

## 39. November 1, 2026 — Approved Architecture Refactor Handoff

### Verified/reported baseline

Developer confirmed six live WordPress checks: category loading, multi-category publishing, category editing, category clearing, Trash, and Restore as Draft. Developer also reported the complete pytest suite passed (no exact test count supplied). This documentation update did not run pytest or verify Git status. The October 31 live-verification instructions above are retained as history, not as the current next task.

### Next work: plan and execute feature-first modular refactoring

**Do not begin Instagram/Facebook feature implementation yet.** First inspect the latest complete source snapshot and map imports, ownership, Qt signal/thread lifecycles, and existing tests. Design is approved; implementation has not begun. Preliminary estimate: **35–55 hours**, excluding platform feature work. Treat target paths in `ARCHITECTURE.md` as a design, not existing paths.

1. Inventory existing modules and dependencies; capture baseline pytest results and `git status`.
2. Establish shared `core/contracts`, cross-cutting concerns, module boundaries, and a migration compatibility plan.
3. Move Accounts and Posts feature-specific models/requests/services/views/controllers/components/workers in small cohesive batches; do not move everything at once.
4. Encapsulate WordPress under `modules/wordpress/` behind stable contracts, retaining current REST semantics and all lifecycle guards.
5. Introduce platform capability declarations and registration without implementing Instagram/Facebook. Keep placeholders conceptual until needed.
6. Update imports and tests in the same batch as each move; check circular dependencies, Qt ownership, cancellation/stale callbacks, and account isolation.
7. Run targeted tests after each batch and the full suite at stable milestones; perform post-migration live WordPress smoke tests, then document and sign off.

**Non-negotiable invariants:** WordPress title required only for WordPress publishing; small recent-post retrieval (5–10), no pagination; `categories=None` omits update field while `categories=()` explicitly clears; preserve ID-based categories, account-scoped catalog readiness, stale-result protection, Trash/Restore, saved credentials handling, and UI responsiveness. Shared business logic must not depend on PySide6 or concrete platform HTTP clients.

**Working style:** exact current PyCharm paths, `Find` / `Replace with` copy-paste blocks (no ZIPs or patch downloads), multiple tests per batch with one pytest command, explicit Git commit/push checkpoints, and public docs at the end of coding day. Never commit `AGENTS.md` or secrets.

```bash
python -m socialflow
QT_QPA_PLATFORM=offscreen python -m pytest -q
git status
```

Before source changes, ask for a current snapshot if necessary; do not assume this proposal has already been implemented. Review Git status before any commit; only commit changed files intentionally.

---

## November 1, 2026 — Source and Tests Migration Plan (Latest Approved Plan)

The previously approved feature-first, Laravel-inspired refactor **must also reorganize `tests/`**. The supplied November 1 ZIP contains 180 Python files under `tests/` (including package initializer files). This is a baseline inventory, not a pytest test-case count.

### Target layout and ownership

```text
tests/
├── conftest.py                 # Only truly shared fixtures
├── core/                       # Shared contracts/services
├── modules/
│   ├── accounts/
│   ├── posts/
│   │   ├── controllers/
│   │   ├── services/
│   │   ├── views/
│   │   ├── components/
│   │   └── workers/
│   ├── wordpress/
│   │   ├── api/
│   │   ├── services/
│   │   └── categories/
│   ├── instagram/              # Future, only when tests exist
│   └── facebook/               # Future, only when tests exist
├── infrastructure/
├── integration/                # Cross-module flows and lifecycles
└── fixtures/                   # Reusable data/builders if needed
```

This is a **conceptual** layout, not a mandate to create every directory. Mirror feature ownership rather than blindly duplicating every source subfolder. Tests for common Qt widgets or truly shared infrastructure may live outside a platform module.

### Required batch workflow

1. Inspect the actual uploaded source, `tests/`, `pyproject.toml`, and pytest configuration; record `git status` and the baseline collected test count. Do not assume all tests are passing without a fresh run.
2. Inventory current test-to-source mappings, `conftest.py` fixture scopes, test helper imports, package initializers, mocks, and Qt lifecycle cleanup.
3. Define module boundaries and dependency direction before moving source files.
4. Migrate **one cohesive feature slice and its tests together**, update imports/fixture paths, and run focused tests.
5. Run `QT_QPA_PLATFORM=offscreen python -m pytest -q` at major milestones, compare test collection against the baseline, and investigate missing/deselected tests even if pytest reports green.
6. Preserve asynchronous stale-account guards, worker lifetime safety, WordPress behavior, no-pagination recent-post policy, and category update semantics.
7. Commit/push only after the developer confirms a stable milestone; keep `AGENTS.md` and credentials out of Git.
8. At completion, run full pytest and controlled live WordPress smoke checks; update public docs at the end of the coding day.

Useful commands:

```bash
git status
QT_QPA_PLATFORM=offscreen python -m pytest --collect-only -q
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

**Planning estimate:** 35–55 hours application structure + 6–12 hours tests = **41–67 engineering hours** overall. Estimates are provisional and exclude Instagram/Facebook feature implementation. No source or test moves have been performed by this documentation update.

---

## 40. November 1, 2026 — Completed Refactor and Current Workflow

**The feature-first source and mirrored-test migration is complete.** Earlier sections labeled *approved target*, *implementation pending*, or *no source/test moves performed* describe the pre-migration plan and are superseded by this checkpoint.

### Where to make changes

- Accounts: `src/socialflow/modules/accounts/`, tests in `tests/modules/accounts/`.
- Posts and shared publishing/tag contracts: `src/socialflow/modules/posts/`, tests in `tests/modules/posts/`.
- WordPress HTTP/API and adapters: `src/socialflow/modules/wordpress/`, tests in `tests/modules/wordpress/`.
- Cross-feature integration tests: `tests/integration/`.
- Composition: `src/socialflow/ui/main_content.py`.
- Shared credential/clock contracts: `src/socialflow/application/`; implementations and logging/storage support: `src/socialflow/infrastructure/`.

Keep Posts independent of WordPress implementation modules and Accounts independent of Posts/WordPress. WordPress can implement Posts contracts and use Accounts contracts; preserve existing architecture guard tests. Avoid moving legitimate shared infrastructure merely to eliminate cross-feature import counts.

### Validation commands

From the project root with the virtual environment active:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q
git diff --check
git status -sb
```

The working checkout was reported to pass **2,151 tests** with **zero forbidden feature dependencies**. A manual GUI smoke test also passed. These results are reported from the developer's checkout; the documentation archive was not independently executed.

### Documentation and merge workflow

1. Copy the updated Markdown documents into the repository, inspect `git diff -- README.md ARCHITECTURE.md DEVELOPMENT.md FEATURES.md DECISIONS.md`.
2. Run the full test suite and `git diff --check` again.
3. Commit and push the documentation changes on `refactor/feature-first-architecture`; **exclude `AGENTS.md`**, credentials, local test secrets, and generated files.
4. Confirm the target branch is `main` and both branches are up to date before merging. Merge only after clean verification.

Earlier 41–67-hour figures are superseded *planning estimates*, not measured elapsed effort.

---

## 41. November 4, 2026 — Facebook Publishing Handoff

### Current baseline

- Repository: `https://github.com/damir-bubanovic/SocialFlow`
- Working branch: `feature/facebook-pages-integration`
- Latest commit: `f233571` — `test(facebook): verify text publishing integration and error classification`
- Previous milestone: `2af2717` — `feat(facebook): register Page publisher in application runtime`
- Remote: `origin/feature/facebook-pages-integration`, synchronized at the last Git verification
- Working tree: clean at the last Git verification
- Full suite: **2,598 passed in 7.08 seconds** on the developer's Linux Mint / Python virtual environment

### Completed work

**Phase 22.4D — Runtime Publisher Registration:** `src/socialflow/ui/main_content.py` composes `FacebookPublishingService` with the existing `FacebookGraphClient` and registers an account factory for `PublishingDestination.FACEBOOK` in `PublisherRouter`. Existing WordPress and Instagram fallback behavior was preserved. `FacebookPublisher` now raises `PublisherNotConfiguredError` for incomplete Page settings. Tests cover separate account publishers and MainContent wiring. Commit `2af2717`.

**Phase 22.4E — Text Publishing End-to-End Verification:** `tests/integration/test_facebook_text_publishing.py` uses real `PublishPost`, `PublisherRouter`, `FacebookPublisher`, `FacebookPublishingService`, and `FacebookGraphClient` with mocked credential storage and HTTP transport. Three tests verify the outgoing URL/body/Bearer header and successful result; a 400 OAuth rejection with permanent classification; and a 503 response with transient classification. `src/socialflow/modules/posts/services/error_classifier.py` now uses `FacebookApiError.is_transient`; `tests/modules/posts/services/test_error_classifier.py` includes both classifications. Commit `f233571`.

### Commands and next work

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q tests/integration/test_facebook_text_publishing.py
QT_QPA_PLATFORM=offscreen python -m pytest -q tests/modules/posts/services/test_error_classifier.py
QT_QPA_PLATFORM=offscreen python -m pytest -q
git diff --check
git status -sb
```

Next: **Phase 22.5 — Facebook Publishing GUI Integration and Validation**. Inspect the current Posts UI, publishing controller, result formatter, and MainContent composition before adding tests or changing production code. Use small file-specific edits and focused tests; run the full suite before any commit. Do not claim live Facebook publishing has been verified. Never stage credentials or local-only `AGENTS.md`.

The tests and Git status above are **developer-reported verification of the working checkout**, not tests executed by this documentation edit.

## November 9, 2026 — Session Closure and Next-Conversation Handoff

### Verified checkpoint

- Repository: `https://github.com/damir-bubanovic/SocialFlow`
- Branch: `feature/facebook-pages-integration`
- Latest pushed commit: `77aafc4` —
  `fix(posts): preserve remote publishing success on persistence failure`
- Git status after push: synchronized with origin; clean working tree.
- Full developer-run suite: `QT_QPA_PLATFORM=offscreen python -m pytest -q`
  → **2,905 passed in 7.88 seconds**.
- Phase 22.9C: complete, committed, and pushed. Seven regression tests were added
  for persistence warnings, retry safety, and simultaneous local failures.

### Current implementation and limitations

Facebook Page account setup, credential management, Page discovery and connection
verification, Graph API client, text/photo/multiple-photo publishing, application/GUI
integration, and publication-persistence reliability are implemented and covered by
offline tests. No live Facebook API publication has been verified. Instagram and
Facebook tag publishing are not implemented.

The developer regained access to a Facebook account on November 9, 2026, after
several years. Attempts to create `SocialFlow Test Page` (category `Software`) failed
with a generic Facebook Page-policy error. Support Inbox showed no violations and
Account Status showed no restrictions. The developer plans to stay logged into the
existing browser session and retry Page creation around November 11. This is a
troubleshooting plan, not a guaranteed Facebook waiting period.

### Safe end-of-session workflow

1. Review the updated tracked Markdown files against the current source tree;
   keep historical checkpoints clearly labeled as historical.
2. Do **not** commit local-only `AGENTS.md`, tokens, secrets, or generated credentials.
3. After developer approval, commit and push the documentation on
   `feature/facebook-pages-integration`.
4. After separate approval, merge the feature branch into `main`, run the full
   headless suite, verify Git status, and push `main`.
5. For the next conversation, create a **new refactoring branch from updated `main`**;
   inspect the actual code and tests before selecting a refactoring scope. Preserve
   WordPress and Facebook behavior and the feature-first dependency boundaries.

### Useful commands

```bash
git status -sb
git diff --check
QT_QPA_PLATFORM=offscreen python -m pytest -q
```

**Next conversation brief:** Facebook Pages is code-complete/offline-tested but not
live-verified. Resume Page creation and live API testing when Facebook allows it.
Separately plan a small, test-first refactoring phase on a new branch; do not assume
any refactoring changes have already been made.

---

## 39. November 11, 2026 — Instagram Development and Git Handoff

**Authoritative review input:** uploaded archive
`SocialFlow_Python Pycharm(20261111-210824).zip`, supplemented by subsequent
developer-provided terminal verification. The ZIP was supplied before the
successful commit/push; Git state below comes from the later terminal output.

- Branch: `feature/instagram-integration`.
- Latest pushed commit: `fd24e47967c60734f2400fe1ed1b28084e093152`.
- Commit message: `feat(instagram): integrate configurable image hosting providers`.
- Commit contents: 13 files, 1,735 insertions and 1 deletion.
- GitHub push advanced the feature branch from `65d47ef` to `fd24e47`.
- Final `git status`: clean; `git rev-parse HEAD` and
  `git rev-parse origin/feature/instagram-integration` were identical.
- Developer-reported full suite: **3,381 passed in 8.34s**.
- `tests/ui/test_main_content.py`: **49 passed**.
- `python -m compileall -q` and `git diff --check`: clean at the
  last coding verification.

### Reproduce verification

From the project root with `.venv` active:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q
QT_QPA_PLATFORM=offscreen python -m pytest -q tests/ui/test_main_content.py
python -m compileall -q src/socialflow/ui/main_content.py tests/ui/test_main_content.py
git diff --check
git branch --show-current
git status --short
```

Do not assume these commands were rerun during this documentation update.

### Instagram provider testing and runtime

Relevant tests:

- `tests/modules/instagram/adapters/test_instagram_publisher.py`
- `tests/modules/instagram/services/test_instagram_publishing_service.py`
- `tests/modules/instagram/services/test_instagram_image_provider_config.py`
- `tests/modules/instagram/services/test_instagram_image_provider_factory.py`
- `tests/modules/instagram/services/test_instagram_image_url_provider.py`
- `tests/ui/test_main_content.py`

`MainContent` creates `InstagramPublishingService` from its Instagram Graph
client and uses `_resolve_instagram_image_provider()` in the account-specific
publisher factory. The resolver returns `None` for `UNCONFIGURED`; it delegates
other categories to the provider factory. No hosting backend is registered by
default. Tests use mocks for registered providers and Graph API boundaries.

### Working procedure for the next phase

Continue with small test-first increments, exact file paths and FIND →
REPLACE/INSERT instructions, focused pytest before the full suite, and
reviewed Git staging before commits. Do not commit/push without explicit
authorization. Keep credentials and local-only `AGENTS.md` out of public Git.
Phase 25.7 (concrete hosting or its security/configuration groundwork) has
**not started**. Live Meta verification is not established by mocked tests.

---

## 40. November 26, 2026 — Notification Milestone and Next Session (Historical)

- Source snapshot: `SocialFlow_Python Pycharm(20261126-194622).zip`.
- Branch: `feature/instagram-integration`.
- Code commit: `fc0c17eeade59e4d4148e78b139ec3b93d9a8e5b` — `feat: add unified application-wide notification system`.
- Push advanced `a9c8581` to `fc0c17e`; local and remote hashes matched, working tree clean before documentation edits.
- Commit: 98 files changed, 19,465 insertions, 4,434 deletions (includes test relocation and restructuring, not solely new implementation).
- Developer-reported final regression: `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short` — **4,616 passed in 13.12s**; `git diff --check` and staged whitespace check clean. Desktop launch and manual verification reported successful. No live publishing was required for this check.
- Documentation review does not constitute a new pytest run or independent live API verification.

### Completed development sequence

The AccountsPage restructuring (R1–R10) preceded notification completion (N1–N6). The refactoring preserved the public AccountsPage import and original test collection (3,619 tests at the refactoring baseline). Subsequent work added credential revision tracking, context/presentation ownership and concurrency coverage. N1 completed verification feedback, N2 Facebook discovery errors, N3 account operations, N4 publishing lifecycle, N5 remote WordPress operations and N6 final listener lifecycle/security/regression review. These are closed milestones, not pending steps.

- Shared immutable `Notification` model with INFO, PROGRESS, SUCCESS, WARNING and ERROR severities; bounded in-memory manager, queued Qt bridge and dismissible application-wide status-bar display.
- Accounts add/update/remove outcomes, credential storage and cleanup failures, WordPress/Facebook/Instagram verification outcomes and Facebook Page discovery errors.
- Publishing preparation failures, start/progress, aggregate success/partial failure/failure/warnings and interruption; local history persistence and resource cleanup warnings remain distinct from remote publishing success.
- WordPress category creation, tag retrieval/preparation/creation, remote posts/media/Trash retrieval, remote post update, trash and restore feedback. Inline feedback remains available; errors use fixed non-sensitive wording.
- Credential mutation revision tracking and verification context ownership prevent stale results from being accepted or displayed after relevant account/credential changes; historical accepted notifications are not retroactively erased.
- AccountsPage production and tests reorganized by responsibility and provider; existing public import preserved. Legacy empty/cache-only packages removed after dependency scan and backup.

### Cleanup and regression

The developer scanned 608 Python files for 12 obsolete namespaces before cleanup; zero references were found. This was an AST import/literal check, not proof against all dynamic imports. Sixteen directories were removed after content validation and backup: four old application feature folders, three old domain feature folders, three old UI feature folders, three empty application test packages, `tests/domain/connections`, and the two obsolete domain parent packages. Full regression remained 4,616 tests. Empty `__init__.py` files may appear as R100 renames in Git because their contents are identical; this is not a migration of domain logic. Shared application credentials, notifications, time, core, infrastructure, modules and UI remain legitimate. No further cleanup or refactoring is required for this milestone.

### Reproduce the baseline

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short
git diff --check
python -m socialflow
```

Relevant tests: `tests/application/test_notification.py`, `test_notification_manager.py`, `test_revision_tracking_credential_store.py`, `test_credential_revision_listeners.py`, `test_credential_acceptance_ordering.py` (all under tests/application); `tests/ui/test_notification_bridge.py`, `test_notification_widget.py`, `test_credential_revision_bridge.py`, `test_main_window.py`, `test_main_content.py`; `tests/modules/accounts/views/accounts_page/`; `tests/modules/posts/views/test_post_operation_notifications.py` and existing publishing/remote-operation tests.

### Next session

1. Resume Instagram integration at the concrete hosting decision (historically Phase 25.7). The provider interface, configuration enum, factory and runtime resolution are already implemented; do not rebuild them.
2. Inspect `modules/instagram/services/instagram_image_url_provider.py`, `instagram_image_provider_config.py`, `instagram_image_provider_factory.py`, `modules/instagram/adapters/instagram_publisher.py`, `modules/instagram/services/instagram_publishing_service.py` and `ui/main_content.py` under `src/socialflow/`, plus their tests. Confirm the hosting strategy with the developer before implementation.
3. Plan actual public HTTPS hosting, credential/configuration handling, upload failure behavior and resource lifetime/cleanup; implement only the agreed backend in test-first increments. Default `UNCONFIGURED` must remain safe. No vendor or hosting strategy has been selected here.
4. Perform controlled live Meta verification when credentials, hosting and permissions are available. Facebook live Page publication is separately pending. Do not equate mocked transport tests with live success.
5. Defer dedicated architecture refinement until Instagram integration is complete. Do not reopen completed notification work or perform unrelated refactoring. No merge to `main` without explicit approval.

Use the latest source, exact paths and unique FIND/REPLACE/INSERT snippets; for larger mechanical changes use complete guarded terminal Python scripts or downloadable scripts when requested. Back up before destructive changes, validate before applying, and wait for actual test results. Group related tests rather than multiplying tiny phases. Keep Markdown updates until the end of the coding day. Stage only reviewed files; AGENTS.md is local-only.

---

## 42. December 4, 2026 — Current Development Handoff (Historical — superseded by December 15)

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

### Reproduce and resume

From the project root in the active `.venv` on Linux Mint:

```bash
QT_QPA_PLATFORM=offscreen pytest -q --tb=short
QT_QPA_PLATFORM=offscreen pytest tests/modules/facebook -q --tb=short
QT_QPA_PLATFORM=offscreen pytest tests/modules/facebook/services/test_facebook_image_validator.py tests/modules/facebook/services/test_facebook_image_validator_bytes.py -q --tb=short
git diff --check
git status --short
git branch --show-current
git log -1 --oneline
```

Next inspect `src/socialflow/modules/posts/services/image_processor.py`, `destination_image_processor.py` and corresponding tests under `tests/modules/posts/services/`. Review direct entry-point validation, conversion and resize behavior, decoding and concurrency before modifying code. Then inspect `image_preparation_service.py`, `prepared_image.py`, `publish_post.py` and GUI image selector in the subsequent phases. Preserve existing behavior unless a specific defect and test justify change. Do not restart completed provider or credential work.

Use test-first RED/GREEN batches, exact paths and unique FIND/REPLACE anchors; group relevant regressions and wait for actual output. Full regression and clean diff are required before a meaningful checkpoint commit. Use terminal commands for simple file operations and PyCharm for manual code edits. No commit, push or merge without approval. Public documentation updates occur on explicit request; `AGENTS.md` is local-only.

### Documentation-only commit procedure

After replacing the root Markdown files, inspect `git status --short`, `git diff --check` and the documentation diff. Verify `AGENTS.md` is not tracked (`git ls-files -- AGENTS.md` should be empty). Stage only `README.md FEATURES.md DEVELOPMENT.md ARCHITECTURE.md DECISIONS.md`; inspect the staged diff and file list. Commit and push only after explicit approval. Do not use `git add .` for this update. No source changes are required by the documentation update.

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

## 43. December 15, 2026 — Refactoring development handoff (Historical — superseded by December 16)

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

### Terminal-first development workflow

The developer explicitly changed the workflow for refactoring: use a single copy/paste terminal block per cohesive batch instead of manual PyCharm FIND/REPLACE instructions. Inspect the latest available source directly; do not ask for files already available. Prefer concise implementation-focused responses. Scripts must validate branch, expected source and all replacement counts before writing; stop on mismatch; avoid partial writes where practical; never overwrite unrelated user edits. Show targeted tests, full regression at suitable checkpoints, `git diff --check`, `git diff --stat` and `git status --short`. Wait for developer output before advancing. Never automatically commit, push or merge. Preserve all existing behavioral coverage (6,797 baseline cases); test organization may change only with equivalent coverage and explained count changes.

### Historical resume point: R1-4 (completed; do not repeat)

Run the following read-only audit from the repository root with `.venv` active. This command was proposed but not executed before session closure. No dependency installation or network access required.

```bash
python - <<'PY'
import ast
from pathlib import Path
files, classes, methods = [], [], []
for path in sorted(Path('src/socialflow').rglob('*.py')):
    source = path.read_text(encoding='utf-8')
    tree = ast.parse(source)
    files.append((len(source.splitlines()), str(path)))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes.append((node.end_lineno-node.lineno+1, f'{path}:{node.lineno} {node.name}'))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append((node.end_lineno-node.lineno+1, f'{path}:{node.lineno} {node.name}'))
print('Python files:', len(files), 'Lines:', sum(n for n, _ in files))
print('Classes:', len(classes), 'Functions/methods:', len(methods))
for title, rows in [('FILES', files), ('CLASSES', classes), ('FUNCTIONS/METHODS', methods)]:
    print('\n===', title, '===')
    for size, name in sorted(rows, reverse=True)[:20]:
        print(f'{size:5}  {name}')
for title, rows, limit in [('Files', files, 500), ('Classes', classes, 300), ('Methods', methods, 100), ('Methods', methods, 200)]:
    print(f'{title} over {limit} lines:', sum(n > limit for n, _ in rows))
PY
git status --short
git diff --check
```

Continue with complexity, duplication and dependency-cycle analysis. Full regression: `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short`. Environment: Linux Mint, Python 3.12.3, PySide6 6.11.2, Pillow 12.3.0, keyring 25.7.0, pytest 9.1.1, pytest-qt 4.5.0.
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

---

## 44. December 16, 2026 — Current development and verification handoff (Historical — superseded by December 17)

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

### Commit and change inventory

Developer-reported comparison from `ea647b3` through `838b86c`: 46 commits (documentation 023 plus 45 refactoring commits), 202 changed files, 52,577 insertions and 38,165 deletions. Production: 79 files, +8,176/−6,126. Tests: 118 files, +44,026/−32,024. The five public Markdown files account for the remaining changed paths. The current documentation update is not included in those figures.

| Checkpoint | Commit |
|---|---|
| Seven composition extractions | `efe85b3` through `28dab24` |
| Navigation | `ee6babf` |
| Posts coordinators, contracts and page wiring | `2a0c3a4` through `1ffd4c3` |
| Accounts operations and verification | `8b921e8` through `1c72960` |
| HTTPS infrastructure | `e53f6ed` |
| Graph contracts and WordPress capabilities | `c5d79ba` |
| Verification lifecycle | `9892594` |
| Graph outcomes and publishing orchestration | `b30e8d2` |
| Test reorganization | `f12c918` through `838b86c` |

R5 publishing decomposition had independent coverage for planner, executor, history recorder and Graph outcome classification. R6 reorganized PostsPage, MainContent, JSON publication repository, image preparation, image processor, assisted publishing, PublishPost, remote editing panel, WordPress HTTP post client, publication image storage, PostEditor, Instagram publishing service, MainWindow and PublishingController tests.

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

### Offline regression command

From the repository root with the existing virtual environment active:

```bash
export QT_QPA_PLATFORM=offscreen
log_file=$(mktemp /tmp/socialflow-regression-XXXXXX.log)
timeout --kill-after=15s 120s python -m pytest --ignore=tests/wordpress_live_test -v --tb=short -o faulthandler_timeout=25 > "$log_file" 2>&1
status=$?
tail -n 25 "$log_file"
printf 'Exit status: %s\nLog: %s\n' "$status" "$log_file"
```

Exit status must be zero and the expected suite must complete. Do not treat a timeout as a pass. One earlier full run appeared to stall; subsequent complete bounded runs passed, and the cause of the stall was not established. The ignored local live-test tree is deliberately excluded. Run the application for manual GUI checks with `python -m socialflow` in a normal desktop environment (unset the offscreen override first). Do not run live tests as part of the ordinary offline suite.

### Pending live verification and deferred scope

- Earlier Linux startup/GUI smoke evidence (before refactoring): SecretService keyring available, WordPress and Facebook accounts displayed, local history and three remote WordPress posts loaded, empty Trash, PNG/WebP selection and previews observed. This does not certify the refactored application.
- WordPress tag retrieval previously showed a generic failure. Rejection of `X-WP-TotalPages: 0` for an empty catalog is a hypothesis, not a confirmed cause; no fix has been made. Reproduce and inspect sanitized diagnostics before changing code.
- Settings navigation displays Accounts rather than a dedicated Settings page. Dedicated Settings UI remains deferred.
- Instagram account creation and live publication remain pending. The implemented runtime uses a Facebook-backed single-image workflow; no standalone upload/hosting, carousel, video, Instagram tag publishing or additional hosting backend is approved. A successful Facebook publication is not rolled back because Instagram fails. Never automatically retry an unconfirmed final publication.
- Live WordPress, Facebook and Instagram permissions, API acceptance and destination behavior still require verification. Windows validation and packaging remain pending.
- Scoped security review is not a security guarantee. Concurrent hostile filesystem changes, ancestor symlinks, legacy permissions, Windows ACLs, cross-process locking, directory fsync and durable remote reconciliation remain limits or deferred topics.

### Controlled live verification (proposed next checkpoints)

| Checkpoint | Scope |
|---|---|
| LT-1 | Start desktop normally on Linux Mint; inspect navigation, startup logs, account and history display, image previews, shutdown. |
| LT-2 | Verify existing WordPress/Facebook accounts; configure and verify the intended Instagram professional account and permissions using the UI/keyring. |
| LT-3 | WordPress: retrieve posts/tags/categories/media and Trash; diagnose the reported tag issue; approve and verify a designated test post, metadata, edit, trash and restore. |
| LT-4 | Facebook: verify target Page identity and permissions; approve test text/single-image/album cases within implemented limits; check destination and history. |
| LT-5 | Facebook-assisted Instagram: one image and exactly one Facebook account with Instagram; verify Facebook receipt, hosted URL and Instagram outcome against both destinations. |
| LT-6 | Multi-account outcomes and failure recovery; confirm partial success, dependency-aware retry and unconfirmed-outcome guidance without duplicate publication. |
| LT-7 | Local history, image ownership/cleanup, credentials, restart and safe shutdown; verify persisted metadata and sanitized logs. |
| LT-8 | Reproduce and fix confirmed issues incrementally, add regression tests, run bounded full offline regression, record live outcomes and request integration approval. |

Start with read-only checks and designated test destinations. Never print tokens, application passwords, signed media URLs or raw sensitive responses. Obtain explicit developer approval before creating remote content or performing destructive actions; verify remote state before retrying uncertain requests. No live result is claimed by this plan.

### Git integration and release gates

The developer's remote ancestry audit found every fetched remote branch incorporated in `origin/refactor/code-maintainability`:

- `origin/main` at `d1d9150`
- `origin/feature/facebook-pages-integration`
- `origin/feature/instagram-integration`
- `origin/refactor/feature-first-architecture`
- `origin/refactor/code-maintainability`

No remote branch was reported outside that ancestry. There is no need to merge each feature branch individually. The earlier local Facebook alignment branch is represented in main's merge history. Main has not yet been advanced. Keep old branches until integration and verification are complete. Update and push the five public Markdown files to the existing refactor branch first; keep `AGENTS.md` and `tests/wordpress_live_test/` local-only. Re-fetch and recheck ancestry before a developer-approved integration into main. Prefer a fast-forward or normal reviewed merge when history permits; no force push, branch deletion or automatic merge.

Recommended next sequence: finish documentation commit/push, perform controlled live verification on the synchronized refactor branch, fix and regress any confirmed defects, obtain explicit integration approval, then merge and validate main. If the developer elects to integrate first, that is a separate explicit decision; main must not be described as live-verified until the live gates pass.

------------------------------------------------------------------------

## 45. December 17, 2026 — UI feature closure and development handoff (Historical — superseded by December 18)

### Verified checkpoint

- Code: `ae984d2d7b062a39c1f88183e72843dd3788134e` (`feat(ui): finalize publish icons and notification color handling`).
- Branch: `refactor/code-maintainability`. Developer-reported push advanced origin from Documentation 024 (`82e25bc`) to `ae984d2`; subsequent fetch, status and full SHA comparisons confirmed a clean working tree and matching local/remote HEAD. This documentation revision is not yet committed or pushed.
- Latest offline regression: **8,521 passed in 19.50s**, versus 8,103 at the pre-UI refactoring checkpoint (+418 collected cases, including parametrization). All seven final Linux desktop visual checks were developer-confirmed.
- Source evidence: the December 17 archive `SocialFlow_Python Pycharm(2).zip` (1,086,109 bytes; 794 entries; CRC clean) contains 787 Python files: 353 under `src/` and 434 under `tests/`, including 391 `test_*.py` files (390 outside the local live-test tree). It includes six root Markdown documents and `pyproject.toml`. Archive counts are filesystem inventory, not verified Git tracking counts.
- This update reviews the supplied source and developer-reported terminal/GUI results; it does not rerun tests, independently query GitHub, perform a live publication, or certify Windows/release packaging.

### UI initiative — completed implementation

| Phase | Result | Reported full-suite checkpoint |
|---|---|---:|
| UI-1 / UI-1A / UI-1B | Central icon infrastructure, mirrored icon/widget packages and tests; initial SVG prototype later replaced | — |
| UI-2 | QtAwesome migration; reusable WordPress password visibility button, state icons and regression tests | 8,150 |
| UI-3 | Shared action-button helper; six Accounts control icons with exact label/icon/size tests | 8,257 |
| UI-4 | Centered primary navigation tabs and notification Dismiss icon, provider test consolidation, native selection/keyboard tests | 8,341 |
| UI-5 | 13 Posts action controls, including dynamically created image Remove buttons, with integration tests | 8,474 |
| UI-6 | Publish icon, severity-aware Dismiss icon, disabled-state tests, palette diagnostics and seven GUI checks | 8,521 |

The UI initiative is closed as a visual feature. Runtime theme refresh was intentionally deferred after the palette diagnostic; no dedicated Settings implementation or new published content is part of this milestone.

### Code commit history — synchronized before Documentation 025

| Commit | Purpose |
|---|---|
| `45784cf` | Initial reusable SVG icon provider and tests |
| `c7e8c93` | Organize icons/widgets into packages |
| `88b0908` | Reusable password visibility button and tests |
| `716d60a` | Adopt QtAwesome and integrate WordPress password visibility |
| `c124b92` | Reusable action button icons and Accounts integration |
| `b707ad7` | Centered navigation icons and notification action icon |
| `86d3f00` | Posts action icon integration and tests |
| `ae984d2` | Publish icon and notification foreground colors; disabled-state coverage |

The developer pushed these eight code commits before requesting Documentation 025. The previous Documentation 024 commit is `82e25bc`. The branch is synchronized at the code checkpoint; main was not merged by this operation. The last documented main commit (`d1d9150`) and ancestry audit are historical; re-fetch before integration.

### Environment and commands

Linux Mint, PyCharm, Python 3.12.3 and the project-local `.venv` remain the development environment. The tracked runtime dependencies are Pillow, PySide6, keyring and `QtAwesome==1.4.2`. QtPy 2.4.3 was installed transitively; do not declare a separate direct dependency unless needed. The developer reported `python -m pip check` clean after installation.

From the repository root:

```bash
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pip check
unset QT_QPA_PLATFORM
python -m socialflow
```

Use `python -m pytest` (not bare `pytest`); the latter produced `ModuleNotFoundError: No module named 'tests'` during UI collection, resolved by invoking the module from the root. QtAwesome's optional `qta-browser` is available for exploring icon identifiers; production references remain centralized in the provider.

Targeted icon and widget regression:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short tests/ui/icons/ tests/ui/widgets/ tests/ui/test_navigation.py tests/ui/test_notification_widget.py
```

Feature regression:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short tests/ui/ tests/modules/accounts/ tests/modules/posts/
```

Full offline checkpoint (explicitly exclude local live tests):

```bash
QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short
```

Expected current baseline: 8,521 passing cases. If a run stalls, use the bounded diagnostic procedure in Section 44; timeouts are not passes. The reported December 17 full suite used `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short`; the supplied pytest configuration excludes the live-test directory via `norecursedirs`.

Latest targeted evidence: UI-5 button icons 13 passed, UI/Posts regression 2,893 passed; UI-6 targeted selection 407 passed after color changes, provider/helper suite 357 passed after disabled-mode coverage; final full regression 8,521 passed in 19.50s. Developer confirmed 7/7 GUI checks (navigation, account actions, password toggle, Posts actions, enabled/disabled Publish, disabled controls, Dismiss contrast). These are recorded checks, not new executions.

### Documentation 025 synchronization procedure

Replace the six root Markdown documents with the reviewed files. Do not change Python files for this documentation step. Before staging, check that the branch and code HEAD match the checkpoint, inspect the diff, and confirm `AGENTS.md` and `tests/wordpress_live_test/` remain local-only.

```bash
git status -sb
git rev-parse HEAD
git --no-pager diff --check
git --no-pager diff --stat
git ls-files -- AGENTS.md tests/wordpress_live_test/
git check-ignore AGENTS.md tests/wordpress_live_test/
```

The `git ls-files` output should be empty. Review the public documentation diff and obtain developer authorization before the documentation commit. Stage only:

```bash
git add README.md FEATURES.md ARCHITECTURE.md DECISIONS.md DEVELOPMENT.md
git diff --cached --check
git --no-pager diff --cached --stat
git diff --cached --name-only
```

Expected staged paths: the five public Markdown files. Proposed commit message: `docs: update project documentation 025`. After a developer-approved commit, push only `refactor/code-maintainability`, fetch, and confirm matching local/remote SHA. No main merge or old branch deletion until explicit integration approval and live gates. Documentation 025 is not itself a live verification result.

### Live readiness and remaining limits

- Linux Mint desktop startup via `python -m socialflow` succeeded and the final icon GUI checks passed. The developer reported that the WordPress test site and admin login were accessible, and WordPress connection feedback was observed earlier in the app. Facebook and Instagram browser sessions were available. Browser login alone does not establish app credentials, required permissions, or destination identity; no current end-to-end remote publishing result is claimed.
- LT-1 has partial current evidence (startup and visual UI checks). Finish the remaining read-only startup/log, account/history/image and clean shutdown checks as needed on the synchronized checkpoint; then proceed to LT-2 account verification. Do not repeat completed refactoring or icon work.
- The reported WordPress tag retrieval failure remains unresolved. Empty catalog handling of `X-WP-TotalPages: 0` is an unconfirmed hypothesis; reproduce with sanitized diagnostics before changing code.
- The Settings tab has an icon but there is no dedicated Settings page. `MainContent._show_selected_page` handles Posts and Accounts only, so selecting Settings does not switch to a new page.
- Existing palette-based icons do not automatically refresh on runtime application palette changes. New icons use the current palette; restart after a system theme change if needed, provided Qt detects the new palette. A dedicated theme manager and dynamic icon refresh are deferred. Windows runtime, DPI/style differences and packaging/license-notice verification remain open.
- No new provider capability, credential storage format, API permissions, publication behavior or remote mutation is implied by visual icon changes. Preserve independent outcomes and never automatically retry an unconfirmed final publication.
- The earlier transport/storage/security boundaries and deferred limitations remain in force; offline tests are not a security guarantee or live provider sign-off.

### Controlled live verification — resume sequence

| Checkpoint | Scope |
|---|---|
| LT-1 | Complete remaining Linux desktop smoke checks: startup diagnostics, navigation, account/history display, image previews, safe shutdown; startup and icon appearance already reported green. |
| LT-2 | Read-only verification of WordPress and Facebook accounts; configure and verify the intended Instagram professional account and permissions using the UI/keyring. |
| LT-3 | WordPress posts/tags/categories/media and Trash retrieval; reproduce tag issue; after approval, designated test post, metadata, edit, trash and restore. |
| LT-4 | Facebook Page identity and permissions; after approval, text/single-image/2–10-image album publication; inspect destination and receipts. |
| LT-5 | Facebook-assisted Instagram: single image and exactly one Facebook account with Instagram; verify receipt, hosted media availability and outcome at both destinations. |
| LT-6 | Multi-account outcomes and recovery; verify partial success, dependency-aware retry and safe uncertain-outcome handling without duplicates. |
| LT-7 | Local history, image ownership/cleanup, credential persistence, restart and safe shutdown; inspect sanitized logs. |
| LT-8 | Fix confirmed issues incrementally, add regression tests, run bounded offline regression, record live outcomes and request integration approval. |

Use designated test destinations and read-only checks first. Obtain explicit developer approval before creating remote content or destructive operations, and verify remote state before retrying uncertain requests. Never expose tokens, application passwords, signed media URLs or raw sensitive responses. Main integration requires a fresh remote ancestry audit and explicit approval; do not force-push, delete branches or claim main is live-verified.

## 46. December 18, 2026 — Account UX and credential lifecycle development handoff (Documentation 026) (Historical — superseded by December 19)

### Verified checkpoint

- Branch: `refactor/code-maintainability`; code commit `dfc5f29` — `feat(accounts): improve credential management and reusable UI feedback`.
- Developer-reported push advanced `72d3b49` to `dfc5f29`. Subsequent fetch, status and abbreviated SHA checks confirmed matching local/remote HEAD and a clean working tree. Commit scope: 74 files changed, 4,529 insertions and 475 deletions (including the generalized conversion service and its renamed test). Documentation 026 is prepared after this code commit; its own commit/push is pending.
- Full offline regression: **8,752 passed in 23.40s** with `tests/wordpress_live_test/` excluded; +231 collected cases compared with the Documentation 025 baseline of 8,521. The developer reported clean staged diff checks and no tracked local-only files.
- Source evidence: `SocialFlow_Python Pycharm(3).zip`, 1,125,043 bytes, 808 entries, CRC clean; 801 Python files (361 under `src/`, 440 under `tests/`), including 397 `test_*.py` files (396 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. Archive inventory is not a Git tracked-file count.
- This documentation review uses the supplied source and developer-reported tests, GUI checks and Git evidence. It does not rerun tests, independently query GitHub, perform a remote mutation, or certify Windows/release packaging.

### Implementation and reported regression checkpoints

All counts below are developer-reported historical grouped runs during this change; they overlap and must not be added together. The full offline suite is the acceptance baseline.

| Development slice | Reported passing cases |
|---|---:|
| Reusable field help / styled tooltip and WordPress field integration | 1,960 |
| Facebook Page verification, publishing preflight and related publishing/feedback regressions | 2,570 |
| Inline/global notifications and dismissal with Accounts integration | 2,052 |
| Facebook credential persistence, cleanup repository, services, Accounts views and main-content integration | 1,937 |
| Sensitive copy-button lifecycle regression and credential startup tests | 44 |
| Final combined UI/icons/widgets, account repositories/services/views and main-content credential suite | 2,455 |
| Final full offline regression | **8,752** |

The broad run initially exposed a Qt teardown `AttributeError` in `SensitiveTextCopyButton.eventFilter` when `_secret_input` was no longer initialized/available. Guards using `getattr` and Shiboken object validity checks fixed the issue; the developer reran the focused suites (44 passed) and combined suites (2,455 passed) before full regression. Preserve the lifecycle tests; a teardown error is a test failure even when assertions passed. The Facebook integration mocks now explicitly return a matching Page identity for successful GET preflight before POST; tests cover both preflight rejection (no write) and POST rejection/uncertainty after good preflight. Multiple-photo cleanup tests retain successful preflight so they actually reach the upload failure being exercised.

### Environment and commands

Linux Mint, PyCharm, Python 3.12.3, project-local `.venv`; no dependency changes in this code checkpoint. Use `python -m socialflow` in a normal desktop environment (unset the offscreen setting for GUI). `pyproject.toml` declares Pillow, PySide6, keyring and QtAwesome; do not install extra tooltip/clipboard/notification packages for this feature.

```bash
cd ~/Software/SocialFlow
source .venv/bin/activate
unset QT_QPA_PLATFORM
python -m socialflow
```

Targeted regression (shared UI and Accounts):

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short tests/ui/icons tests/ui/widgets tests/ui/test_notification_dismissal.py tests/ui/test_notification_widget.py tests/ui/test_main_window_notifications.py tests/modules/accounts/views
```

Credential and Facebook publishing boundary checks:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short tests/modules/accounts/repositories tests/modules/accounts/services tests/ui/test_main_content_credentials.py
QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short tests/modules/facebook tests/modules/posts/components/test_publishing_error_formatter.py tests/modules/posts/services/test_error_classifier.py tests/modules/posts/controllers/test_publishing_coordinator.py tests/modules/posts/views/test_posts_page_publishing.py tests/integration/test_facebook*publishing*.py
```

Full offline checkpoint, explicitly excluding local-only live tests:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short
```

Expected checkpoint: 8,752 passing collected cases. Test counts may differ with intentional changes; investigate failures/teardown warnings, hangs, unexpected collection losses or local-live-test inclusion. Use a valid `.venv` and `python -m pytest` from the repository root; do not treat offscreen tests as live verification.

### Desktop acceptance and safe live account testing

1. Hover and click WordPress/Facebook help icons. Confirm short vs detailed guidance and compact secondary hint; verify keyboard/accessibility behavior where needed.
2. Open an existing Facebook account. Confirm saved Page label and metadata without asserting it is a new discovery result. Confirm saved User token loads masked; eye reveals, copy button enabled only while revealed and nonblank, 1.5s checkmark after copy; remask and avoid pasting token into logs/chat. Clipboard exposure is user-controlled; it is not automatically erased.
3. For renewal, use a valid User token from your registered Meta app; check actual token type/validity in Meta tools, select Discover Pages, choose the intended Page and explicitly save. Page token and User token are separate. Do not expose app secrets or assume permanent tokens; no automated renewal or expiry countdown exists. Use Verify connection for saved Page access. Do not revoke working credentials merely to test error messaging without approval and a recovery plan.
4. Check success/info and warning/error messages dismiss automatically after their respective timeouts; manual X clears immediately; progress does not time out. Replacing/clearing messages does not cancel network work. Confirm stale verification feedback does not survive account selection or credential revision changes.
5. On rejected Page access, no write should occur for that account; offline tests cover this and sanitized reconnect/permissions guidance. A connection check may succeed but publication fail for a permission or later revocation. Test real publication only after developer approval, use a designated test destination, inspect result/remote state before retrying uncertain outcomes.

### Documentation 026 synchronization procedure

Replace only the six root Markdown documents with the reviewed files; no Python or local data changes. Code checkpoint `dfc5f29` was already pushed. Check branch, HEAD, scope and diff before staging. Keep `AGENTS.md` and `tests/wordpress_live_test/` local-only.

```bash
git branch --show-current
git rev-parse --short HEAD
git status --short
git --no-pager diff --check
git --no-pager diff --stat
git ls-files -- AGENTS.md tests/wordpress_live_test/
git check-ignore AGENTS.md tests/wordpress_live_test/
```

Expected branch `refactor/code-maintainability`, HEAD `dfc5f29` if no other work occurred, five public modified Markdown paths, no output from `git ls-files`. `git check-ignore` should identify the two local-only paths. Stop if unexpected paths are staged/modified or local-only files are tracked. Never use `git add -f` on these files.

```bash
git add README.md FEATURES.md ARCHITECTURE.md DEVELOPMENT.md DECISIONS.md
git diff --cached --check
git --no-pager diff --cached --stat
git --no-pager diff --cached --name-status
```

Expected staged paths: the five public docs only. After developer review/approval:

```bash
git commit -m "docs: update project documentation 026"
git push origin refactor/code-maintainability
git fetch origin
git status
git rev-parse --short HEAD
git rev-parse --short origin/refactor/code-maintainability
git log -1 --oneline
```

Record the actual documentation commit ID after synchronization; do not predict it. No main integration or branch deletion is authorized by this documentation checkpoint.

### Live readiness and remaining limits

- WordPress and Facebook account setup/connection verification were developer-reported successful in the live test environment. The developer also confirmed the revised tooltips, notifications, saved Page display, and restored masked Facebook User token with reveal/copy behavior in the Linux desktop app. These are connection/UI checks, not end-to-end live publication results. No credentials, account-specific identifiers or raw provider responses are recorded here.
- Facebook access checks run on user-requested Verify connection and as a read-only preflight immediately before Facebook publishing. There is no background token-expiration calendar, proactive days-before-expiry notification, automatic token refresh, or guaranteed permanent token. A successful Page identity check is not proof every publishing permission is available or will remain valid. Discovery validates the User token independently; a saved User token can still be expired even when the Page token works.
- The current field help covers WordPress credentials and Facebook discovery/renewal for an already registered Meta app. A full app-registration/use-case/permission-review walkthrough and Instagram-specific field help are not completed. Meta UI, token types, lifetimes and permission requirements may vary; consult the provider's tools/documentation and verify the actual token type and validity rather than assume the tokens are interchangeable. No app secret is needed in the SocialFlow account form.
- The prior WordPress tag retrieval issue remains unresolved; reproduce with sanitized diagnostics before changing code. The empty-catalog header hypothesis is not verified. Instagram professional account configuration/permissions and hosted-media/publication checks remain outstanding. No new live published content is evidenced.
- Settings still has no dedicated page. Runtime theme refresh, cross-platform runtime/DPI verification, packaging and license notices remain deferred. The established storage, network and publication-outcome safety boundaries remain in force; offline tests are not live-provider sign-off.

### Controlled live verification — resume sequence

| Checkpoint | Scope/status |
|---|---|
| LT-1 | Linux desktop startup, icons and revised account controls have been checked. Finish any outstanding navigation/history/image preview, sanitized diagnostics and safe-shutdown checks. |
| LT-2 | WordPress/Facebook connection checks reported successful; repeat only as needed for changed credentials. Configure/verify the intended Instagram professional account and required access; record read-only results separately from publishing. |
| LT-3 | WordPress posts/tags/categories/media and Trash retrieval; reproduce tag issue. With explicit approval, publish a designated test post, verify metadata, edit, trash and restore. |
| LT-4 | Facebook identity/permissions; with explicit approval, text, single-image and 2–10-image album publication; inspect destination and receipts, including behavior when access is rejected. |
| LT-5 | Facebook-assisted Instagram: one image and exactly one Facebook account with Instagram; verify receipt, hosted media availability and both destinations. |
| LT-6 | Multi-account partial success, dependency-aware retry and safe unconfirmed-outcome handling. Never retry a potentially completed remote publication until its destination state is verified. |
| LT-7 | Local history, image ownership/cleanup, credential persistence, restart and safe shutdown; inspect sanitized logs. Facebook restoration checks are partially completed. |
| LT-8 | Fix confirmed defects incrementally, add regression tests, run bounded offline regression, record live outcomes and request integration approval. |

Use designated test destinations and read-only checks first. Obtain explicit developer approval before creating remote content or destructive operations. Never expose tokens, passwords, signed media URLs or raw sensitive responses. Main integration requires a fresh remote ancestry audit and explicit approval; do not force-push, delete branches or claim main is live-verified.

------------------------------------------------------------------------

## 47. December 19, 2026 — Instagram account validation, protected testing and Git handoff (Documentation 027) (Historical — superseded by December 28)

### Verified development checkpoint

- Working branch: `refactor/code-maintainability`. The latest code and Documentation 027 are prepared for review and commit; no new commit SHA, push, clean working-tree state or remote synchronization is claimed.
- Developer-reported final offline regression: **8,954 passed in 42.51s**, excluding `tests/wordpress_live_test/`, with isolated data directories and headless Qt. `git diff --check` returned no output. The account-view regression passed **1,639 tests in 10.24s** after the final validation fix.
- Comparison: Documentation 026 recorded 8,752 collected passing cases; this checkpoint records 202 more. The pre-final-review milestone was 8,946 passed in 42.57s; the validation fix added eight cases.
- Source evidence: the December 19 archive `SocialFlow_Python Pycharm(6).zip` (1,174,089 bytes; 827 entries; CRC clean) contained 820 Python files (372 under `src/`, 448 under `tests/`), including 404 `test_*.py` files (403 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. All Python source in that archive parsed successfully. The final validation fix and its existing-test adjustment were made locally after this archive; their regression results are developer-reported. Archive counts are not Git tracked-file counts.
- This update uses the reviewed source and developer-reported test and GUI evidence; it does not independently rerun the full suite, query the current remote branch, perform a remote mutation, or certify Windows/release packaging.

### Current development workflow

Linux Mint, PyCharm, Python 3.12.3, project-local `.venv`. The application is started with `python -m socialflow`; no offscreen override should be used for normal GUI startup. The developer edits files manually from exact FIND/REPLACE instructions, using terminal commands for file operations, tests and Git. No runtime dependency change was needed.

### Completed work in this checkpoint

- Instagram live read-only verification and account help/display, masked token reveal/copy, auth/permission recovery feedback and pre-publication identity checks.
- Discovery service/parser/model, reusable worker/controller infrastructure, contextual UI coordinator, saved label, independent discovery User-token storage/loading and recoverable cleanup.
- Test isolation after an earlier test-data interference incident: ordinary tests must not use the real app data directory or OS-keyring entries. The developer recovered the three real account configurations and confirmed their connections. This does not claim all historical data were recovered.
- CR-1 code review: reject invalid target Instagram IDs before metadata or credential mutation when a publishing token is supplied. Regression cases cover empty, nondecimal, path-like and non-ASCII numerical IDs in creation and Facebook conversion. Existing conversion-cleanup failure test data now supplies a valid Instagram configuration. The final full suite passed.

### Protected test workflow (mandatory)

Close the live desktop app for the full regression. Use the existing virtual environment; never put real credentials in tests. Run from repository root:

```bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" \
LOCALAPPDATA="$test_data_home" \
QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short
```

For focused regressions, use the same environment prefix and explicitly name the relevant path(s), for example `tests/modules/accounts/views`. A fresh temporary directory is recommended for each run. The root test fixture isolates state per test and patches the keyring API; the external prefix protects early storage resolution. Test isolation is not a general network block. Never include the local WordPress live-test tree in offline collection. Do not launch the live GUI with these temporary environment variables.

### Pre-push review and documentation workflow

1. Confirm the branch, current HEAD and actual changed/new files with `git branch --show-current`, `git log -3 --oneline` and `git status --short`. The most recent recorded predecessor in Documentation 026 is not proof of current HEAD.
2. Run `git diff --check`; inspect Git diff and all intended new source/test files. The reviewed archive is not the remote Git diff. Do not stage unrelated changes or private data.
3. Check that the local-only agent instructions and live tests are not tracked/are ignored: `git ls-files -- AGENTS.md tests/wordpress_live_test/` must return no paths, and `git check-ignore -v AGENTS.md tests/wordpress_live_test/wordpress_credentials.py` should confirm exclusions. Stop if that is not true. The live-test credentials file must never be published; do not include it in shared project exports. Rotate any real credentials exposed outside their intended private storage.
4. Review the five public Documentation 027 Markdown files and local-only AGENTS.md. Stage intended code/tests and the five public docs explicitly, preferably in separate logical code and documentation commits. Do not use blanket or force staging. Inspect `git diff --cached --check`, `git diff --cached --stat`, and `git diff --cached --name-only` before each developer-approved commit.
5. Push only the reviewed `refactor/code-maintainability` branch after approval. Fetch and verify local/remote HEAD hashes and working-tree status. Record actual commit IDs and synchronization evidence; do not invent them. Main integration, branch deletion and force pushes are outside this checkpoint.

### Live gates and deferred work

- The developer verified WordPress, Facebook and Instagram account connections in the Linux desktop application, including after restarting. Instagram's existing manual configuration, saved-account label and masked publishing token were observed working. The discovery User-token input was empty because the developer had never supplied one; this is expected behavior and is not a failed credential restore.
- Discovery, separate User-token persistence and restoration have automated coverage. A live discovery/selection/save/restart round-trip with an actual User token is not evidenced. The developer elected to proceed with the code/documentation checkpoint without requiring that live gate or a new live publication first.
- Successful connection verification is read-only identity/access evidence, not proof of all publishing permissions or future token validity. Credential errors are surfaced during explicit verification, discovery or publishing; no background expiration scheduler, proactive days-before-expiry notification, automatic refresh or permanent-token guarantee is implemented.
- Current Instagram publishing is single-image, through the existing configured hosting boundary (Facebook-assisted in the current desktop composition). Confirm a successful Facebook receipt and hosted media before attempting assisted Instagram publication. No new live publication, edit or destructive provider operation is evidenced by this checkpoint.
- Discovery is bounded to one response batch (default 25 Pages, configurable up to 100 through the service); pagination is not implemented. A discarded discovery request may leave a global progress notification visible until dismissed/replaced. Its late account results are rejected, and controls are restored when the worker finishes.
- The previously reported WordPress tag retrieval issue remains open; reproduce with sanitized diagnostics before changes. Settings, runtime theme refresh, cross-platform runtime/DPI checks, packaging and license notices remain deferred. Do not equate this development checkpoint with release readiness or a merge to main.

------------------------------------------------------------------------

## 48. December 28, 2026 — Rich-text and preview milestone development handoff (Documentation 028) (Historical — superseded by January 1, 2027)

### Environment and protected test procedure

Linux Mint, Python 3.12.3, PySide6/Qt, project-local virtual environment. No new dependency or packaging requirement in this milestone. Start the regular desktop GUI with:

~~~bash
python -m socialflow
~~~

From the project root (with virtual environment active), run the offline suite with isolated data directories:

~~~bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" LOCALAPPDATA="$test_data_home" QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short
~~~

The test fixture isolates app paths and keyring; it is not a network sandbox. Keep live-test files and actual runtime data out of regular tests, shared archives and Git. Do not run uncontrolled provider writes. For focused tests, use the same environment variables and explicit offline paths.

### Developer-reported verification milestones

Counts are results of overlapping test selections, not additive case counts. The full suite is the authoritative collection count.

| Checkpoint | Selected passing cases |
|---|---:|
| Empty WordPress tag/category responses | 131 |
| Compact selectors and retry integration | 118 |
| Startup/window behavior | 51 |
| Rich-text model and storage | 49 |
| Editor/language foundation | 75 |
| Formatting toolbar plus icons (final toolbar checkpoint) | 757 |
| HTML parser and model | 46 |
| Formatting and parser | 127 |
| Inline renderer and formatting | 138 |
| HTML and inline renderer | 186 |
| Gutenberg renderer and HTML renderer | 90 |
| WordPress publisher integration | 200 |
| Plain projection and parser | 151 |
| Facebook adapter and plain renderer | 99 |
| Instagram adapter and caption validator | 222 |
| Facebook-assisted Instagram | 165 |
| Editor capture/restore/history | 90 |
| Rich editor and retry integration | 171 |
| Language preferences and highlighter | 60 |
| JSON preferences repository | 113 |
| Settings integration | 71 |
| Text font catalog and settings | 22 |
| Language highlighter and rich editor regression | 152 |
| Language appearance publication integration | 301 |
| Full suite before RT6 previews | 9,744 |
| Preview service and WordPress adapter | 201 |
| Preview dialog and service | 37 |
| Preview integration | 105 |
| Local preview validation | 54 |
| Shared thumbnail loader and selector | 102 |
| Image gallery and related preview tests | 71 |
| **Final full isolated offline regression** | **9,811** |

The initial empty category test, Qt format lifetime assertion, manual font priority test and raw HTML block-state equality issue were corrected in their respective stages. Qt layout format ranges must remain alive while inspecting their formats; copy the character format or retain the owner. Establish the baseline after initial language detection when testing raw HTML equality, since Qt serializes its block user state. Test persistent manual styles separately from visual overlays. One stale Instagram mock lacked source text/rich_text; the fixture was brought into line with the actual projection contract. The full run is green.

### Git and documentation workflow

The code commit was pushed after the staged check and review. A first authentication attempt failed; the subsequent push succeeded. Never put tokens in commands, documentation, source, logs or chat. The post-push fetch confirmed matching local and origin hashes. The 89-file code commit is distinct from Documentation 028. Stage only the five public Markdown files for this documentation update; local agent instructions and live tests must remain untracked. Review git diff --cached --check, staged paths, status and tracking before committing; push the same feature branch and confirm matching hashes. Do not merge main without explicit approval.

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

## 49. January 1, 2027 — Live testing, diagnostics, feedback and Git handoff (Documentation 029)

### Developer workflow

The project remains in user-led live testing, on Linux Mint, Python 3.12.3, PyCharm and the project-local virtual environment. From the project root:

```bash
source .venv/bin/activate
python -m socialflow
```

### Facebook permission resolution and safe diagnostics

The existing account help already names `pages_show_list`, `pages_read_engagement` and `pages_manage_posts`; an existing account-view test checks the latter. The user must grant the required permissions to the intended Page and have permission to create Page content. `CREATE_CONTENT` is a Page-level task, not a token-scope checkbox. Read-only Verify connection checks Page access/identity; it does not establish that all publishing permissions were granted. Changing the Explorer selection alone cannot update a credential already stored in the application. Renew the User token, authorize the intended Page, rediscover/select it and save the updated Page credential through the existing account workflow. Keep credentials identity-bound and separate; never print them or raw provider responses.

The Facebook publishing service now logs a fixed operation label and numeric HTTP status, Graph code and subcode (when available) for caught `FacebookApiError` failures in pre-publication `GET /me` and photo publication `POST /PAGE_ID/photos`. The literal `PAGE_ID` is a placeholder, not a real identifier. The logging is diagnostic only; the original error propagation and published-photo unknown-outcome conversion remain unchanged. No token, Page ID, file path, caption, URL or raw provider response is emitted by these new messages. Text/feed and other operations did not receive additional diagnostic logging in this milestone.

To inspect only the new diagnostic records on Linux, without dumping whole logs:

```bash
grep "Facebook diagnostic:" \
  "${XDG_DATA_HOME:-$HOME/.local/share}/socialflow/logs/socialflow.log" \
  | tail -n 10
```

The existing Facebook error formatter maps confirmed Graph codes 10 and 200 to insufficient Page permissions; verify the actual failure location and numeric metadata before changing behavior. If a failure leaves the outcome unconfirmed, check the destination first; never blindly retry. Do not copy tokens or raw Explorer/debugger results into issue reports or documentation.

### Protected regression commands

All ordinary tests must use an isolated application-data directory and exclude the local live-test tree. Fixtures isolate data/keyring state, not the network; use fake transports and never real credentials for offline tests.

```bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" \
LOCALAPPDATA="$test_data_home" \
QT_QPA_PLATFORM=offscreen \
python -m pytest \
--ignore=tests/wordpress_live_test \
-q --tb=short
```

Focused publishing feedback regression:

```bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" \
LOCALAPPDATA="$test_data_home" \
QT_QPA_PLATFORM=offscreen \
python -m pytest \
tests/modules/posts/components/test_publish_status.py \
tests/modules/posts/views/test_posts_page_publishing.py \
tests/modules/posts/views/test_posts_page_history.py \
tests/modules/posts/views/test_posts_page_retry.py \
tests/modules/posts/views/test_posts_page_tags.py \
tests/modules/posts/controllers/ \
tests/ui/widgets/test_inline_notification.py \
tests/ui/test_notification_dismissal.py \
tests/ui/test_wordpress_tag_workflow.py \
-q --tb=short
```

The six new component tests exercise automatic clean-success dismissal, previous-timer cancellation by new progress, persistent failed outcomes, shared green appearance/X dismissal for a two-account result, grey progress/no X and persistent red error appearance/manual dismissal. The existing `test_posts_page_shows_status_after_publish` also verifies New Post clears status and stops the timer. Existing tests cover warning/uncertain result classification, retry eligibility, tag preparation and notification safety. No new provider simulation/live credential dependency was introduced.

### Git and documentation workflow

Use the feature branch only. The code commit contains exactly the following seven reviewed Python files:

- `src/socialflow/modules/facebook/services/facebook_publishing_service.py`
- `src/socialflow/modules/posts/components/publish_status.py`
- `src/socialflow/modules/posts/controllers/publishing_coordinator.py`
- `src/socialflow/modules/posts/controllers/wordpress_tag_preparation_coordinator.py`
- `src/socialflow/modules/posts/views/posts_page.py`
- `tests/modules/posts/components/test_publish_status.py`
- `tests/modules/posts/views/test_posts_page_publishing.py`

For the separate Documentation 029 commit, stage only the five public root Markdown files: README.md, FEATURES.md, ARCHITECTURE.md, DEVELOPMENT.md and DECISIONS.md. The local agent handoff and live-test tree must remain ignored and untracked. Check `git ls-files -- AGENTS.md tests/wordpress_live_test/` (no output), `git check-ignore -v AGENTS.md tests/wordpress_live_test/`, `git diff --cached --check`, staged names and branch status before committing. After developer approval, commit `docs: update project documentation 029`, push `refactor/code-maintainability`, fetch and verify local/origin hashes and clean status. No blanket add, force-add, force-push, automatic merge or branch deletion. Never put secrets in commands, logs or docs.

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