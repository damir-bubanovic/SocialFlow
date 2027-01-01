# SocialFlow --- Features

> **Current checkpoint — January 1, 2027 (Documentation 029):** WordPress publishing (including rich formatting), Facebook Page text/single-image/multiple-image publishing and Facebook-assisted single-image Instagram publishing are live verified in the developer's Linux Mint checkout. Missing Facebook publishing permission was resolved by renewing the authorized token; sanitized publishing diagnostics and styled, dismissible per-account publishing feedback are implemented. **9,817 offline tests passed in 48.56s.** Code commit 0d5e962 is synchronized with origin on refactor/code-maintainability; Documentation 029 is prepared and its commit/push is pending. The January 1 section at the end of this document is authoritative; older dated checkpoints and original planning sections are historical.

**Historical status (October 31, 2026):** Section 28 records the earlier WordPress feature milestone; see Section 56 for current live verification. Earlier unchecked items are retained as historical phase snapshots.


## 1. Project Goal

SocialFlow is a cross-platform desktop application for creating,
managing, publishing, and updating content across multiple online
platforms from a single interface.

The initial supported platforms are:

-   Facebook
-   Instagram
-   WordPress

SocialFlow must run on:

-   Linux
-   Windows

The application will be developed in Python.

------------------------------------------------------------------------

## 2. Development Status

The project is developed incrementally. The dated historical checklists and original planning sections below record earlier milestones; the January 1 feature section (Section 56) is authoritative for the current implementation and remaining validation.

Feature status will use the following markers:

-   `[ ]` Not implemented
-   `[~]` In progress
-   `[x]` Implemented and tested

A feature is not considered complete until its relevant automated tests
pass.

------------------------------------------------------------------------

## 3. Application Foundation

-   [x] Create the initial Python project structure.
-   [x] Configure the Python virtual environment and dependencies.
-   [x] Implement the PySide6 / Qt desktop application foundation.
-   [ ] Implement application configuration management.
-   [x] Implement local account data storage using UTF-8 JSON in the platform-specific application data directory.
-   [~] Implement secure storage for credentials and access tokens; WordPress application passwords use OS-backed keyring storage, while other platform credentials remain pending.
-   [x] Initialize persistent rotating UTF-8 application logs at startup, with platform-specific storage and handler lifecycle tests.
-   [x] Implement automated testing infrastructure.
-   [ ] Implement development quality checks.
-   [~] Support Unicode throughout the application; account serialization and persistence are covered, while remaining future workflows still require verification.
-   [~] Support Croatian characters, including č, ć, ž, š, đ and their
    uppercase equivalents; account persistence is verified and remaining future workflows still require coverage.
-   [~] Support English content; manual language selection exists and remaining publishing/storage workflows are still in development.

------------------------------------------------------------------------

## 4. Account and Platform Connections

SocialFlow must allow users to configure and manage connections to
supported publishing platforms.

### Local account management

-   [x] Represent configured publishing accounts independently from platform types.
-   [x] Add, list, update, and remove configured accounts.
-   [x] Reject invalid and duplicate account entries.
-   [x] Persist configured accounts across application restarts.
-   [x] Store account data as readable UTF-8 JSON in a platform-specific application data directory.
-   [x] Keep the account form empty until an account is explicitly selected.
-   [x] Clear selection/form state after successful add, update, and remove operations.
-   [x] Synchronize account changes into the Posts page without restarting the application.

### Facebook

-   [ ] Connect SocialFlow to Facebook through the supported Meta APIs.
-   [ ] Authenticate and securely store the required authorization
    information.
-   [ ] Retrieve Facebook pages/accounts available to the authenticated
    user.
-   [ ] Allow the user to select the Facebook page used for publishing.
-   [ ] Detect and report expired or invalid authorization.

### Instagram

-   [ ] Connect SocialFlow to Instagram through the supported Meta APIs.
-   [ ] Authenticate and securely store the required authorization
    information.
-   [ ] Retrieve supported Instagram accounts available to the user.
-   [ ] Allow the user to select the Instagram account used for
    publishing.
-   [ ] Detect and report expired or invalid authorization.

### WordPress

-   [~] Integrate WordPress through its REST API; verification, text/image/tag publishing, tag listing/creation with confirmation for missing tags, recent-post retrieval, and remote text/tag editing are implemented. Broader remote editing and live-site validation remain pending.
-   [x] Configure and persist the WordPress HTTPS site URL and username per account.
-   [x] Store WordPress application passwords in the OS credential store, not account JSON.
-   [x] Use stable account UUID-based credential keys and clean up secrets when accounts are removed or converted away from WordPress.
-   [x] Verify WordPress credentials with the authenticated REST API user endpoint.
-   [x] Report connected, invalid-credentials, unreachable, and error outcomes in the Accounts UI.
-   [x] Run verification in a background Qt worker and prevent concurrent checks.
-   [x] Defer main-window closing while verification runs and close automatically after thread cleanup.
-   [x] Route configured WordPress accounts to `WordPressPublisher` in the desktop runtime.
-   [x] Create WordPress posts with text through the authenticated HTTPS REST API.
-   [x] Upload prepared images to WordPress media and append Gutenberg image blocks.
-   [x] Validate HTTPS site URL, required text, prepared images, and available credentials before publishing.
-   [x] Resolve selected WordPress tags to remote IDs and assign them to new posts; reject missing or ambiguous matches at publishing time.
-   [x] Attempt reverse-order media cleanup after an upload failure; log deletion errors and preserve the original upload error.
-   [x] Preserve uploaded media if WordPress post creation subsequently fails (current deliberate behavior, not a remote rollback).
-   [x] Retrieve recent remote WordPress posts through authenticated REST API requests and a Qt background worker.
-   [x] Update existing remote WordPress post text through authenticated REST API requests and a Qt background worker.
-   [~] Integrate remote WordPress tags and metadata; listing, confirmed creation of missing tags, assignment on new posts, and editing existing remote tag assignments are implemented; remote media and other metadata editing remain pending.
-   [ ] Verify publishing against a live WordPress installation.

------------------------------------------------------------------------

## 5. Post Creation

-   [x] Provide a common post editor.
-   [x] Allow text content to be entered and edited.
-   [x] Allow images to be attached to posts.
-   [x] Allow applicable tags to be selected and carried by the post model; live platform metadata remains pending.
-   [x] Allow the user to choose one or more configured publishing accounts; each account retains its platform destination.
-   [~] Allow publishing to one configured account through the application publishing pipeline; WordPress is wired to a real REST publisher, while Facebook/Instagram remain unconfigured.
-   [~] Allow one publishing action to target multiple configured accounts; WordPress can publish while unconfigured Facebook/Instagram destinations report independent failures.
-   [x] Display the publishing result separately for each destination.
-   [x] Handle partial publishing failures when one destination succeeds
    and another fails.
-   [ ] Prevent accidental duplicate publishing where practical.

------------------------------------------------------------------------

## 6. Text Content

-   [x] Support Croatian text in the current editor and publishing pipeline.
-   [x] Support English text in the current editor and publishing pipeline.
-   [ ] Preserve Unicode characters during editing, storage,
    synchronization, and publishing.
-   [ ] Respect platform-specific text limitations.
-   [ ] Validate content before publishing when a destination has
    specific requirements.

### Language Detection and Identification

-   [x] Apply rule-based Croatian/English detection to post paragraphs,
    including unknown results when evidence is insufficient.
-   [x] Display the currently selected language clearly in the post editor.
-   [x] Allow manual Croatian/English publishing-language selection independently of automatic content-language detection.
-   [x] Visually distinguish detected Croatian and English paragraphs using
    colored underlines, and show overall English/Croatian/mixed/unknown status.
-   [x] Use an explicit language indicator such as `HR` or `EN` so
    language is not communicated by color or typography alone.
-   [x] Use colored paragraph underlines and editor borders as additional
    language cues; text labels remain available.
-   [x] Represent uncertain or unclassified content as unknown rather than
    forcing a language classification.
-   [ ] Preserve the selected or detected language with the relevant
    local post information where required.

------------------------------------------------------------------------

## 7. Image Management

-   [x] Select supported images from the local computer (`.jpg`, `.jpeg`, `.png`, `.webp`).
-   [x] Preview selected images before publishing and allow individual removal or clearing.
-   [x] Read image dimensions and format through Pillow-backed image processing.
-   [x] Validate selected image files before they enter the post.
-   [x] Apply destination image profiles before publishing.
-   [x] Resize images when they exceed configured destination dimensions.
-   [x] Enforce configured destination aspect-ratio limits where applicable.
-   [x] Convert prepared output to the configured destination format.
-   [x] Generate destination-specific prepared image files without modifying the source image.
-   [x] Carry prepared-image metadata separately from the source `ImageAttachment`.
-   [x] Clean up temporary prepared image files after each publish attempt.
-   [x] Attempt cleanup of every partially prepared file after a processing error, even if one deletion fails.
-   [x] Preserve the original processing error and log failed partial-file deletions.
-   [x] Reserve unique output filenames without overwriting existing prepared images.
-   [~] Display image-selection/validation errors in the editor; broader publishing/preparation error presentation remains to be expanded.
-   [ ] Verify live platform image requirements against official APIs before production integration.

------------------------------------------------------------------------

## 8. Tags and Platform Metadata

SocialFlow will provide a common interface for tags and similar metadata
while respecting the capabilities of each destination platform.

-   [~] Retrieve existing tags through `TagProvider`/`ListTags`; authenticated WordPress retrieval is implemented, with a null fallback for other platforms.
-   [x] Display available tags in the post editor.
-   [x] Allow existing tags to be selected and deselected.
-   [x] Allow manually entered tags to become part of the composed `Post`.
-   [~] Create tags through `CreateTag`; WordPress accounts use `WordPressTagProvider` for remote creation, while unsupported destinations use `NullTagProvider`.
-   [x] Merge available tags from multiple selected accounts without duplicates.
-   [x] Refresh available tags when account selection changes.
-   [x] Disable new-tag creation when no publishing account is selected.
-   [~] Implement destination-specific tag providers; WordPress listing/creation and new-post tag assignment exist, while other platforms and remote-post tag editing remain pending.
-   [ ] Keep remote/local tag information synchronized where practical.
-   [ ] Handle platform differences instead of assuming all platforms implement tags identically.

------------------------------------------------------------------------

## 9. Recent Posts

-   [x] Record successful local publications with account, post, timestamp, and a stable `PublicationId`.
-   [x] Persist local publication history in UTF-8 `publications.json` storage.
-   [x] Migrate legacy publication-history records that do not yet contain an ID and persist the generated ID.
-   [x] Display up to the latest 5 locally recorded publications for the first selected configured account.
-   [x] Clearly identify the publication timestamp, platform, account, and post text in the recent-post list.
-   [x] Refresh local history after account selection changes and successful publish operations.
-   [x] Select a local historical publication and load its post into the editor.
-   [x] Restore text, selected language, images, and tags from an in-memory historical `Post` when loading it into the editor.
-   [~] Preserve publication history across restarts; ID/account/text/language/timestamp are persisted, while images and tags are not yet serialized in publication history.
-   [~] Retrieve recent posts from connected remote destinations; WordPress is implemented, Facebook/Instagram are pending.
-   [~] Refresh the remote-post list; WordPress loads on account selection and refreshes after successful edits, while other platforms are pending.

------------------------------------------------------------------------

## 10. Updating Existing Posts

-   [x] Load editable content from a selected locally recorded publication.
-   [~] Edit supported text fields; WordPress remote post content editing is implemented.
-   [ ] Edit supported images where the destination API permits it.
-   [ ] Edit supported tags or metadata.
-   [~] Send supported changes back to the original platform; WordPress text updates are implemented.
-   [~] Refresh the remote WordPress post list after a successful update; synchronization with local publication history remains pending.
-   [ ] Clearly report fields that cannot be changed because of platform
    API restrictions.
-   [x] Report WordPress remote-update failures and restore the editing controls without discarding the edited text.

------------------------------------------------------------------------

## 11. Synchronization

-   [ ] Synchronize supported account/page/site information.
-   [ ] Synchronize recent posts.
-   [ ] Synchronize tags and supported metadata.
-   [ ] Track the relationship between local data and remote platform
    objects.
-   [ ] Handle remote content that has been deleted.
-   [ ] Handle authorization expiration.
-   [ ] Handle temporary network failures.
-   [ ] Avoid silently overwriting conflicting or unexpected remote
    changes.

------------------------------------------------------------------------

## 12. Error Handling

-   [~] Handle application errors without unnecessarily terminating SocialFlow; per-account exceptions are isolated, logging filesystem errors do not prevent startup, and top-level startup failures return a nonzero exit code. Broader runtime exception handling remains pending.
-   [x] Display safe, categorized publishing failure messages for each account in the Posts UI.
-   [x] Record publishing failures with account/destination and exception type in application logs without including raw publishing exception messages or post text.
-   [x] Classify publishing errors as transient, permanent, or unknown; classification does not automatically control retry eligibility.
-   [~] Handle network and API failures; WordPress connection verification categorizes unreachable/error responses, while other operations remain pending.
-   [~] Handle authentication failures; WordPress connection verification reports invalid or missing credentials, while other platforms remain pending.
-   [ ] Handle platform rate limits where applicable.
-   [ ] Avoid exposing passwords, API secrets, access tokens, or other
    sensitive credentials in user-visible errors or logs.

------------------------------------------------------------------------

## 13. Error Email Notifications

-   [ ] Allow an error-report recipient email address to be configured.
-   [ ] Send notifications for important production/runtime errors.
-   [ ] Include useful diagnostic information in error notifications.
-   [ ] Never include passwords, access tokens, API secrets, or other
    sensitive credentials in error emails.
-   [ ] Prevent repeated identical failures from producing uncontrolled
    volumes of email.

------------------------------------------------------------------------

## 14. Logging and Audit

-   [x] Configure persistent UTF-8 rotating logs (2 MiB, three backups) at startup; prevent duplicate handlers and close replaced handlers.
-   [ ] Log important application operations.
-   [ ] Log publishing attempts and their results.
-   [ ] Log update attempts and their results.
-   [ ] Log synchronization failures.
-   [ ] Log unexpected errors and exceptions.
-   [ ] Keep sensitive authentication information out of logs.
-   [ ] Provide enough information to diagnose production problems.

------------------------------------------------------------------------

## 15. Testing

Testing is part of feature development rather than a final project
phase.

-   [x] Configure pytest and pytest-qt.
-   [x] Add unit tests for implemented application logic.
-   [x] Add tests for the implemented image-processing and preparation behavior.
-   [x] Add mocked/fake HTTP tests for the implemented WordPress verification, publishing, and media operations; future platform integrations still need tests.
-   [x] Add tests for the implemented JSON/storage behavior.
-   [x] Add UI tests for the implemented PySide6 workflows.
-   [~] Add tests for important failure scenarios; unconfigured publishing, partial results, WordPress upload/cleanup failures, and image-preparation exception preservation are covered; future integrations need coverage.
-   [~] Add regression tests for completed publishing safety and UI changes;
    continue for future fixes.
-   [x] Run relevant tests while developing each implemented feature.
-   [~] Run the full pytest suite at feature checkpoints; additional quality
    tooling is not yet configured.

No feature should be marked complete until its relevant tests pass.

------------------------------------------------------------------------

## 16. Security

-   [ ] Never store passwords or API secrets directly in source code.
-   [ ] Never commit credentials or access tokens to Git.
-   [~] Store sensitive credentials securely; WordPress application passwords use OS keyring, other platforms pending.
-   [ ] Protect locally stored authentication information.
-   [ ] Avoid sensitive information in logs.
-   [ ] Avoid sensitive information in error-report emails.
-   [ ] Validate data received from remote services.
-   [ ] Validate user-controlled input where necessary.

------------------------------------------------------------------------

## 17. Linux Support

-   [x] Develop and test SocialFlow on Linux.
-   [~] Support Linux Mint as the primary development environment; distributable-build verification remains pending.
-   [ ] Produce a distributable Linux application.
-   [ ] Verify application behavior outside the development environment.

------------------------------------------------------------------------

## 18. Windows Support

-   [ ] Support SocialFlow on Windows.
-   [ ] Test platform-specific behavior on Windows.
-   [ ] Produce a distributable Windows application.
-   [ ] Provide a practical Windows installation/distribution method.
-   [ ] Verify application behavior outside the development environment.

------------------------------------------------------------------------

## 19. Documentation

-   [x] Maintain the public README.
-   [x] Maintain the feature roadmap.
-   [x] Maintain architecture documentation.
-   [x] Record significant architecture and technology decisions.
-   [x] Maintain development/setup instructions.
-   [x] Keep documentation synchronized at development checkpoints; continue updating it as implementation evolves.

------------------------------------------------------------------------

## 20. Release Readiness

Before SocialFlow is considered ready for a production release:

-   [ ] All required features for the release are implemented.
-   [ ] Relevant automated tests pass.
-   [ ] Full test suite passes.
-   [ ] Quality checks pass.
-   [ ] Linux build is tested.
-   [ ] Windows build is tested.
-   [ ] Authentication and credential handling are reviewed.
-   [ ] Application logging is reviewed.
-   [ ] Production error reporting is tested.
-   [ ] Platform integrations are tested against their supported APIs.
-   [ ] Documentation is up to date.
-   [ ] No credentials, tokens, private user data, or development
    artifacts are included in the repository or application package.

------------------------------------------------------------------------


### Current language and publishing-safety checkpoint

-   [x] Classify full posts as English, Croatian, mixed, or unknown using
    paragraph-level language detection.
-   [x] Show an explicit detected-content label (`EN`, `HR`, `HR + EN`, `?`)
    with accessible descriptions; manual publishing-language selection is separate.
-   [x] Preserve mixed-language text, paragraph breaks, and Croatian characters
    as one intact post per selected destination; do not translate or split.
-   [x] Use `UnconfiguredPublisher` for Facebook/Instagram, while routing configured WordPress accounts to the live REST publisher; never report unconfigured attempts as successful external publishing.
-   [x] Avoid writing failed unconfigured attempts into successful local history.
-   [x] Display per-account failure reasons and cover the full UI-to-repository
    failure path with tests.
-   [~] Implement authenticated live publisher adapters: WordPress post/media publishing is implemented with mocked API tests; Facebook and Instagram remain pending, and live WordPress testing is outstanding.

**Historical test checkpoint:** The developer reported **1081 passing tests** after Phase 21.9.21. This documentation update does not rerun tests. Mocked HTTP tests do not prove live WordPress behavior.
------------------------------------------------------------------------

## 21. Scope Management

New functionality should not be added simply because it may be useful.

A new feature should first be:

1.  Discussed.
2.  Added to this document if accepted.
3.  Designed where architectural changes are required.
4.  Implemented.
5.  Tested.
6.  Marked complete only after verification.

This document represents the agreed functional scope and roadmap for
SocialFlow.

## 22. Background Publishing, Retry, and Startup Reliability (Implemented)

-   [x] Execute publishing in a Qt worker/controller instead of blocking the Posts UI.
-   [x] Report per-account progress and final results through Qt signals.
-   [x] Prevent overlapping publish requests while a worker is active.
-   [x] Defer main-window closing until active publishing/verification workers finish.
-   [x] Isolate individual account failures, including unexpected publisher exceptions.
-   [x] Build a retry request containing only accounts that failed in the previous attempt.
-   [x] Disable **Retry Failed** when there are no failed accounts or after retry succeeds.
-   [x] Invalidate retry state when draft text, language, accounts, images, or tags change.
-   [x] Format transient/permanent/unknown failures into safe user-facing messages.
-   [x] Log safe per-account technical diagnostics.
-   [x] Handle persistent-log setup `OSError` without aborting application startup.
-   [x] Log main-window initialization failures and propagate the original exception.
-   [x] Return nonzero from `run()` when application creation or window display fails.
-   [ ] Review duplicate diagnostics for main-window construction failures.
-   [ ] Review startup resource cleanup and fallback logging behavior.
-   [ ] Add production email error notifications and configuration.

**Remaining product work:** Facebook/Instagram adapters, live WordPress
validation, remote image/metadata editing,
publication-history image/tag serialization, production-grade credential/backend
checks, and Linux/Windows packaging remain separate tasks. Publishing error classification does **not**
automatically limit manual retry to transient errors.

## 23. WordPress Remote Posts and Editing (Phase 19)

-   [x] Introduce typed remote-post models, REST retrieval/parser components, and application use cases.
-   [x] Retrieve recent WordPress posts asynchronously and display them in a dedicated panel separate from local history.
-   [x] Track the WordPress account associated with loaded remote posts.
-   [x] Discard stale remote-load results after account changes.
-   [x] Select a remote post and edit its text content in a dedicated editor.
-   [x] Reject empty or unchanged content and prevent overlapping updates.
-   [x] Update the selected remote post through the account's credentials and remote ID.
-   [x] Refresh remote posts after a successful save.
-   [x] Preserve edited text and restore controls after failed updates.
-   [x] Guard against cross-account updates, stale completions, and new starts during shutdown.
-   [x] Test success/error signal ordering, worker cleanup, and QThread shutdown paths.
-   [x] Support editing existing remote WordPress tag assignments by name, retaining numeric IDs in the API payload.
-   [ ] Support editing remote images or other metadata.
-   [ ] Verify retrieval and editing against a live WordPress site.

**Historical Phase 19 full-suite checkpoint:** 905 passing tests. **Latest developer-reported checkpoint:** 1188 passing tests after Phase 21.9.30.

## 24. WordPress Tag Confirmation and Assignment (Phases 21.2–21.9.14)

-   [x] Resolve selected WordPress tags to remote numeric IDs when creating posts.
-   [x] Normalize Unicode tag names consistently for lookup, duplicate detection, and creation.
-   [x] Detect missing tags and prepare a creation plan before publishing.
-   [x] Require explicit user confirmation before creating missing WordPress tags.
-   [x] Cancel publishing when missing-tag creation is declined or preparation fails.
-   [x] Create approved tags through a Qt worker/controller before publishing.
-   [x] Validate returned tag IDs and names and reject ambiguous remote matches.
-   [x] Prevent duplicate publish requests during tag preparation or creation.
-   [x] Cover successful, rejected, duplicate, and error workflows with automated tests.
-   [ ] Verify tag lookup, creation, and post assignment against a live WordPress site.
-   [x] Support editing tags on existing remote WordPress posts.

## 25. Publishing Lifecycle and Recovery (Phases 21.9.15–21.9.21)

-   [x] Log unexpected worker exceptions with traceback while displaying safe UI errors.
-   [x] Forward publishing progress and completion through the Qt controller.
-   [x] Clean up worker threads on success, failure, and shutdown.
-   [x] Reject starts after shutdown and prevent overlapping operations.
-   [x] Allow publishing again after ordinary and unexpected failures.
-   [x] Make controller shutdown idempotent and test repeated shutdown paths.
-   [x] Defer main-window closing during active publishing and complete closing after success or failure.
-   [x] Ignore repeated close requests until publishing finishes, without duplicate page shutdown.
-   [x] Clear stale Posts-page retry state after unexpected worker errors.
-   [x] Verify that a subsequent publish can succeed after an unexpected worker error.

**Historical Phase 21.9.21 checkpoint:** **1081 passing tests**
(October 22, 2026). This is not a fresh test run or live integration result.

## 26. WordPress Remote Post Tag Editing (Phases 21.9.22–21.9.30)

-   [x] Parse and retain existing WordPress post tag IDs in the remote post models.
-   [x] Allow text-only updates without sending a `tags` field; allow tag-only and combined text/tag updates.
-   [x] Validate positive integer tag IDs in the update use case's WordPress adapter and REST client.
-   [x] Add an immutable `RemoteTag` carrying WordPress numeric ID and display name.
-   [x] Retrieve account-scoped remote tag catalogs through `RemoteTagProvider` and `ListRemoteTags`.
-   [x] Load remote tag catalogs asynchronously with dedicated Qt worker/controller lifecycle handling.
-   [x] Replace the legacy numeric tag input with `RemoteTagSelector` checkboxes displaying names.
-   [x] Preserve assigned IDs not present in the catalog as selectable **Unknown WordPress tag (ID N)** entries.
-   [x] Detect tag changes by ID membership rather than order; allow clearing all assigned tags.
-   [x] Keep the new-post publishing `TagSelector` independent of remote-post editing.
-   [x] Clear the previous account's tag names immediately on account switch; reject stale asynchronous responses.
-   [x] Preserve assigned tag IDs when catalog loading is delayed or fails.
-   [x] Disable editing during a remote update; restore controls and unsaved changes after failure.
-   [x] Cover checkbox interactions, save signals, late loading, unavailable catalogs, and account switching with automated tests.
-   [ ] Verify remote tag editing against a live WordPress installation.
-   [ ] Support remote image and other metadata editing.

**Latest developer-reported full-suite result:** **1,188 tests passing** after Phase 21.9.30, followed by a Git commit/push. This documentation synchronization did not rerun pytest. Network tests with fakes/mocks do not constitute live WordPress verification.

## 27. Qt Callback Ownership and Shutdown Safety (Phases 21.9.31–21.9.59)

- [x] Guard remote post loading, saving, and remote tag-loading callbacks against
  stale account selections and superseded operations.
- [x] Guard featured-media picker callbacks and reopening/worker-ordering
  behavior against stale results.
- [x] Guard general tag-loading and WordPress tag-creation callbacks across
  cancellation, shutdown, and account changes.
- [x] Suppress queued publishing worker progress, results, and errors after
  controller shutdown.
- [x] Verify publishing request boundaries, controller reuse, idempotent
  shutdown, worker signal lifecycle, and completion-callback ordering.
- [x] Verify PostsPage retry state and request ownership across success,
  failure, WordPress tag preparation, cancellation, and fresh requests.
- [x] Suppress queued WordPress tag-preparation plan/error signals after
  controller shutdown while preserving normal plan-before-finished ordering.
- [x] Suppress queued WordPress tag-creation result/error signals after
  controller shutdown while preserving normal result-before-finished ordering.
- [x] Suppress queued remote-post-loading result/error signals after
  controller shutdown while preserving normal posts-before-finished ordering.
- [ ] Validate these workflows against a live WordPress installation.

**Latest developer-reported full-suite checkpoint:** **1,478 tests passed** after Phase 21.9.59 (October 26, 2026). This documentation review did not execute pytest. The uploaded archive contains the three new remote-post-loading controller tests and the guarded-slot implementation.

## 28. WordPress Posts, Accounts, and Categories — Current Checkpoint (October 31, 2026)

This section supersedes outdated pending checkboxes in earlier historical sections; earlier phase-specific descriptions are retained for traceability.

### Completed and automated-test covered

- [x] Accounts master/detail redesign, explicit New/Edit account modes, platform placeholder, and saved WordPress password visibility toggle.
- [x] Posts sub-tabs: **Create Post**, **My Posts**, and **Trash**; two-column composer and remote-post editing layout.
- [x] Require a nonblank WordPress title for WordPress publishing; leave other destinations' title policy independent.
- [x] WordPress post retrieval/editing for title, content, excerpt, status, tag IDs, featured media, and category IDs.
- [x] WordPress Move to Trash and Restore as Draft with async concurrency and stale-account guards.
- [x] Retrieve existing WordPress categories as account-scoped `RemoteCategory` records with numeric IDs, names, and parent relationships.
- [x] Hierarchical multi-select `RemoteCategorySelector` and confirmed `WordPressCategoryDialog` with optional parent.
- [x] Create missing categories asynchronously, refresh the catalog, and select newly created categories when the request is still current.
- [x] Include selected category IDs in WordPress new-post publishing.
- [x] Retrieve and preserve category IDs for recent/trashed WordPress posts.
- [x] Edit My Posts categories by membership, including clearing assignments, without unintentionally changing other fields.
- [x] Remote update semantics: `categories=None` omits the REST field; `categories=()` explicitly requests no categories; nonempty tuples set IDs. Validate positive integers, rejecting booleans.
- [x] Enable My Posts category editing only after successful catalog loading for the same account as loaded posts; a valid empty catalog counts as loaded.
- [x] Reject stale asynchronous responses and revoke editability during account changes, loading failures, post-update operations, and shutdown.
- [x] Restore editing permissions after failed saves only when the account/loading state still permits them.
- [x] Preserve the product decision to retrieve only a small recent-post set (about 5–10); no historical pagination.
- [x] Developer-reported full automated suite passed and code was committed/pushed following Phase 21.9.72D2-C2.

### Not yet verified or implemented

- [ ] Perform controlled live-site checks for WordPress category creation, assignment on publishing, editing, clearing, and persistence.
- [ ] Run a final integrated live smoke test for WordPress publishing, editing, Trash/Restore, account changes, and related metadata.
- [ ] Resolve any defects revealed by live verification and formally close the WordPress milestone.
- [ ] Implement Facebook publishing/authentication using supported Meta APIs.
- [ ] Implement Instagram publishing/authentication using supported Meta APIs.
- [ ] Complete packaging, Windows end-to-end verification, and production error-email notifications.

**Evidence boundary:** The full-suite result and Git push are developer-reported; the documentation pass did not execute tests. The desktop app was reported to launch successfully. Earlier live WordPress authentication/REST checks succeeded, but the final Categories workflow has not been reported as fully live-verified. Historical test counts in sections above are snapshots, not the current total.

## 29. November 1, 2026 — Live WordPress Verification and Refactor Scope

### Developer-reported verification

- [x] Live WordPress category catalog loads in Create Post.
- [x] Publish a disposable post with multiple categories; verify saved title/content and assignments.
- [x] Edit existing category assignments and confirm persistence.
- [x] Clear category assignments and confirm WordPress behavior (including potential default category).
- [x] Move the test post to Trash and verify it appears there.
- [x] Restore the test post as Draft.
- [x] Developer reported the complete headless pytest suite passed; numeric count not provided.

These checks close the **tested WordPress functional milestone**; they do not establish exhaustive failure recovery, account switching, Windows packaging, or production readiness. The earlier pending live-verification checklist is historical and superseded for the six cases above.

### Approved next development work (NOT YET IMPLEMENTED)

- [ ] Refactor to feature-first, Laravel-inspired Python modules, preserving domain/UI/infrastructure boundaries.
- [ ] Group feature-specific requests, views, controllers, services, workers, and components under feature modules.
- [ ] Extract platform contracts, capability declarations, and registration; migrate WordPress behind its adapter without behavior changes.
- [ ] Keep Instagram and Facebook as **future** independent modules; do not implement or claim API support as part of the refactor.
- [ ] Preserve all existing tests, add architecture/migration regression checks, and re-run full suite at milestones.
- [ ] Verify WordPress live behavior again after structural migration.

Scope: refactoring only, preliminary **35–55 engineering hours**, excluding actual Meta integration development.

---

## November 1, 2026 — Mirrored Test Refactoring Scope (Approved, Not Implemented)

- [ ] Audit and inventory the current test tree (180 `.py` files, including `tests/__init__.py`, in the supplied November 1 archive; counts may change).
- [ ] Organize unit/component tests by feature under `tests/modules/accounts/`, `posts/`, and `wordpress/`, with additional directories only as needed.
- [ ] Prepare the same conventions for future Instagram and Facebook tests; **do not implement those platforms** during structural refactoring.
- [ ] Keep cross-feature integration tests in `tests/integration/`, shared framework tests in `tests/core/`, and infrastructure tests in `tests/infrastructure/` when warranted.
- [ ] Preserve pytest discovery, existing test names/intent, fixtures, parametrization, mocks, monkeypatching, Qt event-loop/thread cleanup, and coverage of account switching.
- [ ] Move tests in the same batches as their corresponding source modules; run focused pytest and full-suite gates.
- [ ] Update imports and fixture scopes without changing behavior; avoid duplicated fixtures and unnecessary directories.
- [ ] Re-run controlled live WordPress smoke checks after the migration.

**Revised provisional refactor budget: 41–67 engineering hours total**, including 6–12 additional hours for the test tree. Actual Meta platform implementation is not included. Prior 35–55-hour estimates refer only to the application refactor.

---

## 30. November 1, 2026 — Feature-First Refactor Completed

The previously listed feature-first refactoring and mirrored-test tasks are **complete**, superseding the unchecked planning lists in Sections 29 and the mirrored-test scope above. They remain for historical traceability rather than representing outstanding work.

- [x] Reorganize Accounts, Posts, and WordPress source into `src/socialflow/modules/`.
- [x] Organize their tests under `tests/modules/accounts/`, `posts/`, and `wordpress/`.
- [x] Retain cross-feature integration coverage under `tests/integration/`.
- [x] Decouple Posts from WordPress implementation through Posts-owned contracts and WordPress adapters.
- [x] Add/enforce architecture boundaries; final audit reported zero forbidden dependencies.
- [x] Run full automated suite; developer reported **2,151 passed**.
- [x] Perform application GUI smoke test; developer reported the app launches and works/looks correct.
- [ ] Review, commit, and push updated public documentation.
- [ ] Merge the refactoring branch into `main` after final checks.

**Scope unchanged:** WordPress capabilities remain the implemented platform functionality. Instagram and Facebook integrations are still future features; this structural refactor did not add their API implementations. The prior 41–67-hour estimate was a planning budget, not tracked actual time. A successful GUI smoke test does not replace every possible live WordPress or failure-recovery test.

---

## 45. Facebook Pages Integration — Current Feature Status (November 4, 2026)

This section supersedes historical references to Facebook as entirely future work.

### Completed and tested

- [x] Facebook Page account model/configuration and JSON persistence.
- [x] Facebook Page token credential-key and storage/retrieval/deletion services.
- [x] Versioned Facebook Graph API client, HTTP transport contracts, structured API errors, and HTTP request hardening.
- [x] Facebook Page discovery service, parsing, validation, and integration tests.
- [x] Accounts GUI Page configuration and discovery integration.
- [x] Graph API form-encoded POST support and Facebook Page text publishing service.
- [x] `FacebookPublisher` adapter and account-specific `PublisherRouter` runtime registration (Phase 22.4D).
- [x] Missing/incomplete Facebook Page configuration produces `PublisherNotConfiguredError`.
- [x] Text publishing integration tests: success, permanent OAuth rejection, and transient HTTP 503 (Phase 22.4E).
- [x] Facebook API error classification based on `FacebookApiError.is_transient`.

### Remaining / not yet verified

- [ ] Phase 22.5: audit and verify Facebook account selection, publishing progress, success feedback, and error presentation in the Posts GUI.
- [ ] Controlled live Facebook Page text publication and API permission/token verification.
- [ ] Facebook image publishing and tag publishing (currently explicitly rejected by the text-only publisher).
- [ ] Instagram integration.

**Verification:** Full pytest suite **2,598 passed** on November 4, 2026, as reported from the developer's checkout. Phase 22.4D commit `2af2717` and Phase 22.4E commit `f233571` were pushed to `origin/feature/facebook-pages-integration`. The working tree was clean. Do not infer live API success from mocked tests.

## November 9, 2026 — Current Facebook Feature Status

This checklist **supersedes historical Facebook/Instagram status entries above**.

- [x] Facebook Page configuration, persistence, credential services, and Accounts GUI.
- [x] Facebook Page discovery and connection-verification implementation.
- [x] Facebook Graph API transport, structured errors, and account-specific publisher wiring.
- [x] Facebook Page text-only publishing with mocked-transport integration coverage.
- [x] Facebook Page single-photo publishing and prepared-image pipeline tests.
- [x] Facebook Page multiple-photo publishing (2–10 photos) and integration tests.
- [x] Publishing result/progress integration, error classification, and selective retry behavior.
- [x] Remote-success/local-history-failure separation, safe GUI warning, and combined
  persistence/cleanup-error preservation (Phase 22.9C).
- [x] Full automated suite: **2,905 passed** on November 9, 2026 (developer-reported).
- [ ] **Live** Facebook Page creation, API access/token verification, and end-to-end posting.
- [ ] Live checks of text, single-photo, and multiple-photo posts appearing on the Page.
- [ ] Facebook tag publishing (outside the completed scope).
- [ ] Instagram integration.
- [ ] Distribution/packaging and broader production-readiness verification.

**Scope note:** Offline tests do not establish Meta permissions, token validity, live
API behavior, or production readiness. Page creation is currently blocked by a generic
Facebook error; Account Status displays no restrictions. The next planned development
session is a separate refactoring effort, after documentation and an authorized merge.

---

## 47. Instagram Integration and Configurable Image Hosting — November 11, 2026

This section supersedes earlier historical descriptions of Instagram as
entirely unimplemented.

### Implemented and covered by offline tests

- [x] Instagram account configuration and account-scoped credential keys.
- [x] Secure Instagram access-token save/retrieve/delete and account conversion
      cleanup integration.
- [x] Instagram Graph API transport/client, structured errors, and connection
      verification.
- [x] Instagram image-container creation, status polling, and publish service.
- [x] `InstagramPublisher` adapter for a single-image post; unsupported tags,
      invalid image counts, and inconsistent prepared images are rejected.
- [x] Public HTTPS image URL provider interface and provider selection model.
- [x] Factory registration/lookup for external-hosting and self-hosted categories.
- [x] `MainContent` account-specific Instagram publisher registration.
- [x] Safe default with no provider, unavailable-backend rejection, registered
      provider injection, and no Graph API request when hosting is missing.
- [x] Regression tests for provider configuration, factory behavior, adapter,
      and MainContent runtime wiring.

### Not implemented or not verified

- [ ] Concrete external-hosting image upload backend.
- [ ] Concrete self-hosted image upload backend.
- [ ] End-user provider configuration and real backend registration.
- [ ] Live Instagram image publication and end-to-end Meta permissions check.
- [ ] Instagram multi-image/carousel, video, and tag publishing.
- [ ] Live Facebook Page publication (separate pending verification).

**Current default:** `UNCONFIGURED`; Instagram publishing is blocked rather
than claiming a usable image URL. Test baseline **3,381 passed**, November 11,
2026, on `feature/instagram-integration`, pushed commit `fd24e47`.
Next proposed phase: **25.7** (hosting implementation choice).

---

## 48. Unified Notifications and Account Safety — November 26, 2026 (Historical)

This current checklist supersedes older pending notification and Instagram-foundation entries.

- [x] Shared immutable `Notification` model with INFO, PROGRESS, SUCCESS, WARNING and ERROR severities; bounded in-memory manager, queued Qt bridge and dismissible application-wide status-bar display.
- [x] Accounts add/update/remove outcomes, credential storage and cleanup failures, WordPress/Facebook/Instagram verification outcomes and Facebook Page discovery errors.
- [x] Publishing preparation failures, start/progress, aggregate success/partial failure/failure/warnings and interruption; local history persistence and resource cleanup warnings remain distinct from remote publishing success.
- [x] WordPress category creation, tag retrieval/preparation/creation, remote posts/media/Trash retrieval, remote post update, trash and restore feedback. Inline feedback remains available; errors use fixed non-sensitive wording.
- [x] Credential mutation revision tracking and verification context ownership prevent stale results from being accepted or displayed after relevant account/credential changes; historical accepted notifications are not retroactively erased.
- [x] AccountsPage production and tests reorganized by responsibility and provider; existing public import preserved. Legacy empty/cache-only packages removed after dependency scan and backup.

### Remaining scope

- [ ] Select and implement a concrete Instagram hosting backend and its configuration.
- [ ] Controlled live Instagram and Facebook publishing/permissions verification.
- [ ] Instagram carousel/video/tag publishing and Facebook tag publishing (not part of this milestone).
- [ ] Dedicated architectural refinement after Instagram integration.
- [ ] Distribution and broader production-readiness verification.

- Source snapshot: `SocialFlow_Python Pycharm(20261126-194622).zip`.
- Branch: `feature/instagram-integration`.
- Code commit: `fc0c17eeade59e4d4148e78b139ec3b93d9a8e5b` — `feat: add unified application-wide notification system`.
- Push advanced `a9c8581` to `fc0c17e`; local and remote hashes matched, working tree clean before documentation edits.
- Commit: 98 files changed, 19,465 insertions, 4,434 deletions (includes test relocation and restructuring, not solely new implementation).
- Developer-reported final regression: `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short` — **4,616 passed in 13.12s**; `git diff --check` and staged whitespace check clean. Desktop launch and manual verification reported successful. No live publishing was required for this check.
- Documentation review does not constitute a new pytest run or independent live API verification.

---

## 49. December 4, 2026 — Assisted Instagram and Image Safety (Historical — superseded by December 15)

### Implemented and offline-tested

- [x] Facebook photo publication receipts carry account, Page and photo identity; Facebook photo URL retrieval supports trusted signed CDN URLs.
- [x] Facebook-backed Instagram provider, context-aware factory and runtime composition. Default runtime configuration is `FACEBOOK_BACKED`; the standalone configuration model still defaults to `UNCONFIGURED`.
- [x] Assisted publishing requires one image and exactly one selected Facebook account when Instagram is selected. Facebook publishes first; Instagram uses its receipt and hosted image URL. Facebook success is preserved if Instagram fails. Results retain original account order.
- [x] Dependency-aware retry selection; no automatic repeat of a successful Facebook publication to satisfy an Instagram retry.
- [x] Instagram identity-bound credential keys, verified legacy migration, journaled identity replacement and recovery, pending-cleanup guards and public account coordinator interfaces.
- [x] Duplicate account rejection, operation-scoped routing/configuration snapshot and protected progress callbacks.
- [x] Remote media ID and album limit validation; Facebook albums use two to ten images.
- [x] Unconfirmed final publication outcomes distinguished from ordinary failures; excluded from Retry Failed, with explicit destination-check guidance.
- [x] ImageAttachment and PreparedImage field type validation; positive integer dimensions; finite positive aspect ratio bounds and supported output formats.
- [x] Defensive copying and validation of destination profile mappings; default profile coverage for every publishing destination.
- [x] Posts and Facebook content validation checks format, structural integrity, pixel decoding and Pillow pixel safety threshold; Facebook byte validation rejects invalid argument types and unsupported extensions.

### Boundaries

- [ ] Live Meta acceptance of Facebook-hosted signed URLs and required permissions. No external online hosting vendor is selected or required by the implemented assisted path.
- [ ] Instagram-only unpublished Facebook upload and cleanup workflow; not implemented or approved for this checkpoint.
- [ ] Persistent reconciliation of unconfirmed publications; current retry protection is operation/UI scoped, not durable duplicate prevention.
- [ ] Remaining processing, filesystem ownership, cleanup and concurrency audits.

A successful offline test suite does not establish live platform compatibility. Facebook CDN URLs can expire; Facebook may recompress images. Do not promise Instagram publication or independent Instagram retry from a prior receipt.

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

## 50. December 15, 2026 — Feature completion and deferred verification (Historical — superseded by December 16)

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

---

## 51. December 16, 2026 — Current feature readiness and live gates (Historical — superseded by December 17)

### Verified checkpoint

- Repository: [SocialFlow](https://github.com/damir-bubanovic/SocialFlow).
- Refactoring baseline: `ea647b3ec91f3bc37cc647e8ca6576db1ad9e09f`, on `feature/instagram-integration`. Baseline offline regression: 6,797 passed in 17.95s.
- Latest code checkpoint: `838b86cd7322a503e2b812e53a26a1530f89bb90` — `refactor(tests): split PublishingController tests by responsibility`.
- Branch: `refactor/code-maintainability`, tracking `origin/refactor/code-maintainability`; successful push and matching local/remote HEAD reported. Working tree clean before this documentation update.
- Final offline regression: **8,103 passed in 19.12s**, 1,306 more cases than baseline. Architecture/composition selection: 112 passed in 1.11s. Python 3.12.3; dependency check and Git diff checks passed.
- The supplied `SocialFlow_Python Pycharm(2).zip` was inspected: 1,060,444 bytes, 782 entries, CRC check passed; 775 Python files, including 347 production modules and 387 test modules (386 tracked plus one ignored local live-test module); six root Markdown documents. A ZIP is not independent proof of Git ancestry.
- All test results and Git state above are developer-reported terminal evidence. Documentation editing does not rerun tests, perform a live API request, merge branches or publish a release.

### Current feature readiness

| Area | Implementation | Remaining verification |
|---|---|---|
| Desktop foundation and notifications | Implemented and offline-tested | Post-refactor startup, UI and shutdown smoke |
| Accounts and keyring | WordPress, Facebook, Instagram configuration and guarded verification implemented | Live credentials, identity and permissions |
| WordPress publishing | Text, images, tag confirmation, categories and metadata implemented | Controlled post creation and tag diagnostics |
| WordPress remote workflows | Recent posts, remote editing, tags/categories, media, trash/restore implemented | Controlled retrieval, edit and lifecycle testing |
| Facebook Pages | Text, single image and 2–10-image album publication implemented | Live test Page publication and receipts |
| Instagram | Facebook-backed single-image assisted publishing implemented | Configure account; verify live CDN/Graph workflow |
| Multi-account publishing | Independent results, progress, dependency-aware retry, cleanup and uncertain outcome safeguards implemented | Controlled outcomes and recovery |
| Local history | Stable IDs, image/tag/WordPress metadata, atomic JSON persistence and migration implemented | Restart and persisted-history inspection |
| Platform support | Linux development/offline suite green | Windows runtime, credentials, packaging and release verification |

No feature expansion was required to close the refactoring. Release signoff remains open.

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

------------------------------------------------------------------------

## 52. December 17, 2026 — Visual feature completion and live readiness (Historical — superseded by December 18)

### Verified checkpoint

- Code: `ae984d2d7b062a39c1f88183e72843dd3788134e` (`feat(ui): finalize publish icons and notification color handling`).
- Branch: `refactor/code-maintainability`. Developer-reported push advanced origin from Documentation 024 (`82e25bc`) to `ae984d2`; subsequent fetch, status and full SHA comparisons confirmed a clean working tree and matching local/remote HEAD. This documentation revision is not yet committed or pushed.
- Latest offline regression: **8,521 passed in 19.50s**, versus 8,103 at the pre-UI refactoring checkpoint (+418 collected cases, including parametrization). All seven final Linux desktop visual checks were developer-confirmed.
- Source evidence: the December 17 archive `SocialFlow_Python Pycharm(2).zip` (1,086,109 bytes; 794 entries; CRC clean) contains 787 Python files: 353 under `src/` and 434 under `tests/`, including 391 `test_*.py` files (390 outside the local live-test tree). It includes six root Markdown documents and `pyproject.toml`. Archive counts are filesystem inventory, not verified Git tracking counts.
- This update reviews the supplied source and developer-reported terminal/GUI results; it does not rerun tests, independently query GitHub, perform a live publication, or certify Windows/release packaging.

### Completed icon feature — scope and acceptance

| Area | Completed visual behavior |
|---|---|
| Sensitive credentials | WordPress application-password field has a compact icon-only visibility toggle: crossed eye when masked, open eye when visible. Initially masked; tooltip names the action; loading/clearing or leaving WordPress resets visibility. |
| Accounts | Discover Pages, Create account, New account, Save changes, Remove account, Verify connection use icon + existing label (redundant textual plus removed). |
| Primary navigation | Posts, Accounts, Settings have icons immediately left of their labels, centered as groups in expanded tabs; existing selection behavior retained. Settings is still a placeholder, not a new feature page. |
| Posts composer | New Post, Retry Failed, Add category, Add tag, Clear tags, Add images, Clear images, dynamically created Remove, and Publish use action icons with labels. |
| Remote WordPress posts | Browse WordPress Media, Save changes, Move to Trash have labeled action icons. |
| WordPress Trash | Refresh Trash and Restore as Draft have labeled action icons. |
| Notifications | Dismiss uses an X icon and label, colored to match each of the five notification severities. |
| Disabled controls | QtAwesome normal/disabled rendering is distinguished in the tested palette and tested for all 21 semantic icons. |

The scope contains six Accounts action buttons, 14 Posts action button roles (13 plus Publish), three primary navigation tabs, the WordPress password visibility button and notification Dismiss. These are visual enhancements, not changes to external API publishing behavior. Existing Facebook and Instagram credential fields do not gain new toggles in this phase.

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

## 53. December 18, 2026 — User guidance, Facebook account persistence and notifications (Documentation 026) (Historical — superseded by December 19)

### Verified checkpoint

- Branch: `refactor/code-maintainability`; code commit `dfc5f29` — `feat(accounts): improve credential management and reusable UI feedback`.
- Developer-reported push advanced `72d3b49` to `dfc5f29`. Subsequent fetch, status and abbreviated SHA checks confirmed matching local/remote HEAD and a clean working tree. Commit scope: 74 files changed, 4,529 insertions and 475 deletions (including the generalized conversion service and its renamed test). Documentation 026 is prepared after this code commit; its own commit/push is pending.
- Full offline regression: **8,752 passed in 23.40s** with `tests/wordpress_live_test/` excluded; +231 collected cases compared with the Documentation 025 baseline of 8,521. The developer reported clean staged diff checks and no tracked local-only files.
- Source evidence: `SocialFlow_Python Pycharm(3).zip`, 1,125,043 bytes, 808 entries, CRC clean; 801 Python files (361 under `src/`, 440 under `tests/`), including 397 `test_*.py` files (396 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. Archive inventory is not a Git tracked-file count.
- This documentation review uses the supplied source and developer-reported tests, GUI checks and Git evidence. It does not rerun tests, independently query GitHub, perform a remote mutation, or certify Windows/release packaging.

### Implemented and offline-tested

| Area | Current behavior |
|---|---|
| Account guidance | Shared Name and Platform help; WordPress site URL, username and application-password help; Facebook User access token, Page selection, Page ID and Page name help. Short hover explanation and smaller italic “Click for details.” hint; clickable detailed read-only dialog, optional trusted feature-defined HTTPS documentation link. |
| WordPress | Explains base URL and subdirectory, login username (not display name), generated application password from the same user profile, HTTPS and least-required privileges. Earlier password visibility control remains available. |
| Facebook Page selection | Existing complete configuration shows disabled saved selection (`Saved: <Page name>` or ID fallback) until fresh discovery. Page ID/name metadata survives restart. A saved label is not a new discovery result; changing the Page ID invalidates a selected discovery credential. |
| Facebook User access token | Persist independently from Page access token on explicit create/save; restore actual stored value masked on account load; reset on account/platform change and remask on discovery. Eye button toggles visibility; copy enabled only for nonblank, enabled, revealed text. Copy puts the actual token on the system clipboard and shows a checkmark for 1.5 seconds. |
| Credential semantics | User token is for Page discovery; Page token retrieved through discovery is for publication and verification. Existing Page key remains compatible. Saving blank User token leaves prior token untouched; an old account without that token does not show invented bullet text. Failure to save the optional User token warns without rolling back an otherwise saved account/Page credential. |
| Verification and renewal | Verify connection reads the saved Page token; access rejection produces actionable reconnect/discover/select/save guidance. Restoring/saving a User token is not verification. No automatic token extension or expiry reminder is implemented. |
| Publishing | Check Page access with a read-only identity request before text, single-photo or album writes. Stop that account's publication on a failed check; surface sanitized access/permissions guidance in the result and aggregate feedback. Assisted Instagram still depends on a successful Facebook receipt; uncertain final outcomes remain excluded from automatic retry. |
| Notification appearance | Central severity icon/color mapping used by global NotificationWidget and inline AccountStatus; success uses checkmark, error/warning/info/progress have distinct icons. Both provide clear dismissal controls. |
| Notification lifetime | Success/info 10s; warning/error 20s; progress has no automatic expiry. Manual dismissal cancels timeout; replacing a message restarts its own timer; inline dismissal clears verification ownership. Hiding messages does not cancel operations or erase publication results. |
| Credential cleanup | Removal handles both Facebook keys; conversion away from Facebook or Instagram journals obsolete provider credentials in normal composition. Recovery rechecks persisted accounts and preserves active credentials. No plaintext secrets in metadata/journal. |

The persisted User token is intentionally recoverable as the exact stored token (after existing whitespace normalization), not a one-way hash. Store it via the OS credential backend, not account JSON, source control or a database of plaintext secrets. Masking protects against accidental on-screen exposure only; the clipboard may be managed/retained by the desktop or other apps. No automatic clipboard clearing is implemented. WordPress and Facebook use the shared visibility button; the new copy control is integrated into the Facebook User token field, not every sensitive field. Instagram-specific help/copy controls are not claimed.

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

## 54. December 19, 2026 — Instagram account management, discovery and connection safety (Documentation 027) (Historical — superseded by December 28)

### Verified development checkpoint

- Working branch: `refactor/code-maintainability`. The latest code and Documentation 027 are prepared for review and commit; no new commit SHA, push, clean working-tree state or remote synchronization is claimed.
- Developer-reported final offline regression: **8,954 passed in 42.51s**, excluding `tests/wordpress_live_test/`, with isolated data directories and headless Qt. `git diff --check` returned no output. The account-view regression passed **1,639 tests in 10.24s** after the final validation fix.
- Comparison: Documentation 026 recorded 8,752 collected passing cases; this checkpoint records 202 more. The pre-final-review milestone was 8,946 passed in 42.57s; the validation fix added eight cases.
- Source evidence: the December 19 archive `SocialFlow_Python Pycharm(6).zip` (1,174,089 bytes; 827 entries; CRC clean) contained 820 Python files (372 under `src/`, 448 under `tests/`), including 404 `test_*.py` files (403 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. All Python source in that archive parsed successfully. The final validation fix and its existing-test adjustment were made locally after this archive; their regression results are developer-reported. Archive counts are not Git tracked-file counts.
- This update uses the reviewed source and developer-reported test and GUI evidence; it does not independently rerun the full suite, query the current remote branch, perform a remote mutation, or certify Windows/release packaging.

### Implemented and offline-tested

| Area | Behavior at this checkpoint |
|---|---|
| Account help | Instagram User token, Account selection, Instagram User ID, username and publishing Access token use the shared field-help controls. The help distinguishes the two token roles and documents optional discovery and persistence. Facebook instructions were also refined. |
| Manual Instagram setup | Professional-account identity and publishing credential can be entered manually. A missing discovery User token is acceptable. Incomplete account metadata without a publishing token is still supported; verification requires a complete identity and a usable publishing credential. |
| Account discovery | Use a Meta User token to obtain a bounded list of accessible Facebook Pages that have a linked Instagram account. Background discovery can populate ID, username and publishing token only after explicit selection. Results from an obsolete form context are ignored. |
| Saved account display | Matching persisted Instagram metadata shows a disabled `Saved: <username>` (ID fallback) choice until new discovery results are available. Editing the identity/name removes the saved-label claim when no longer matching; a new account starts with a selection prompt. |
| Publishing access token | Identity-bound keyring storage; actual value restored masked. Eye and copy controls use the shared enabled/revealed/nonblank policy. Replacing the Instagram ID invalidates a bound token; a replacement is required for identity changes. |
| Optional discovery User token | Independent per-account keyring key, stored on explicit creation/update, restored masked. Blank or unchanged input retains a previously stored User token. Saving a new User token can warn independently of successful account/publishing-credential persistence. No token is fabricated for an older manual account. |
| Verification | A read-only identity lookup checks the configured Instagram ID using its publishing access token; a successful reply must match the identity. Expired/invalid token or rejected permissions produce actionable renewal guidance. |
| Publishing safety | Instagram adapter checks identity before hosted-media URL resolution and Instagram container creation. Existing bounded polling, final outcome uncertainty and dependency-aware retry rules remain. The User token is not substituted for the publishing token automatically. |
| Credential lifecycle | Removal and conversion away from Instagram include legacy, identity-bound and discovery keys where applicable; normal composition journals cleanup before metadata mutations, preserving active credentials on recovery. Legacy fallback deletion is not crash-atomic. |
| Final validation | Creation and conversion with a nonblank publishing token reject incomplete/invalid Instagram IDs before repository changes, token writes, or obsolete credential deletion. Existing Instagram updates still require a valid ID; identity replacement requires a new token. |
| Protected tests | Each offline test receives its own temporary data home and fake in-memory keyring operations. Live tests are explicitly excluded. Eight final-review regression cases confirm rejected creation/conversion preserves the account and credentials. |

### Developer-confirmed and deferred

- The developer verified WordPress, Facebook and Instagram account connections in the Linux desktop application, including after restarting. Instagram's existing manual configuration, saved-account label and masked publishing token were observed working. The discovery User-token input was empty because the developer had never supplied one; this is expected behavior and is not a failed credential restore.
- Discovery, separate User-token persistence and restoration have automated coverage. A live discovery/selection/save/restart round-trip with an actual User token is not evidenced. The developer elected to proceed with the code/documentation checkpoint without requiring that live gate or a new live publication first.
- Successful connection verification is read-only identity/access evidence, not proof of all publishing permissions or future token validity. Credential errors are surfaced during explicit verification, discovery or publishing; no background expiration scheduler, proactive days-before-expiry notification, automatic refresh or permanent-token guarantee is implemented.
- Current Instagram publishing is single-image, through the existing configured hosting boundary (Facebook-assisted in the current desktop composition). Confirm a successful Facebook receipt and hosted media before attempting assisted Instagram publication. No new live publication, edit or destructive provider operation is evidenced by this checkpoint.
- Discovery is bounded to one response batch (default 25 Pages, configurable up to 100 through the service); pagination is not implemented. A discarded discovery request may leave a global progress notification visible until dismissed/replaced. Its late account results are rejected, and controls are restored when the worker finishes.
- The previously reported WordPress tag retrieval issue remains open; reproduce with sanitized diagnostics before changes. Settings, runtime theme refresh, cross-platform runtime/DPI checks, packaging and license notices remain deferred. Do not equate this development checkpoint with release readiness or a merge to main.

------------------------------------------------------------------------

## 55. December 28, 2026 — Composer, rich-text publishing, language appearance and preview readiness (Documentation 028) (Historical — superseded by January 1, 2027)

### Implemented and tested

- [x] Accept empty first-page WordPress tag/category collections, including a zero total-page header on an empty response. Preserve pagination validation on inconsistent or malformed nonempty responses.
- [x] Compact checkable tag and hierarchical category selectors; selected-name summaries instead of redundant counts; clear actions; category name and parent creation workflow; consistent downward arrow and spacing. Selection changes continue to invalidate stale retry context as appropriate.
- [x] Maximized startup and independently scrollable composer editing column; retain publishing controls. Linux desktop confirmation, not a cross-platform DPI certification.
- [x] Rich-text composer with character formatting, font family/size, heading/paragraph styles, alignment, lists, text/highlight colors, links, undo/redo and clear formatting. Pasted rich formatting is not accepted automatically.
- [x] Optional versioned rich-text document with matching plain text; backwards-compatible local history serialization, safe restoration and selective retry behavior.
- [x] Allowlisted HTML parser/formatting and renderers; WordPress native Gutenberg paragraph, heading and list blocks when possible, Custom HTML fallback where needed. Preserve original plain-text behavior for legacy posts.
- [x] Facebook and Instagram plain-text projections preserve readable text, links and list structure rather than send styled HTML. Instagram checks the converted caption against 2,200 characters before external write operations.
- [x] Settings page: English/Croatian font preferences, underline/font/both modes, live preview, defaults and explicit save. Versioned private local storage, startup fallback and notification; unsuitable or unavailable fonts handled. Manual formatting takes precedence and automatic language overlays remain editor-only.
- [x] Read-only all-destination preview, independent of account selection, disabled while publishing or when there is no content/title. WordPress title and converted text, plain-text conversion note, Instagram caption count and error; warnings for missing WordPress title/content, Facebook missing text/images or >10 images, and Instagram image count other than one.
- [x] Bounded shared local thumbnail decoding; horizontal read-only gallery preserves attachment order and aspect ratio, hides for empty attachments and handles unreadable/missing images. All selected originals shown even when a destination's image-count validation warns. No image crop/encoding or actual upload preview.

### Acceptance and follow-up

Local preview checks content only, not remote authentication, publication permissions, hosted media availability, full publisher validation or final rendering. No change to prior platform integration limits. Facebook and Instagram cannot preserve the editor's visual rich formatting through the implemented plain-text publishing routes; do not promise cross-site font or theme fidelity. WordPress title remains destination-specific. The existing remote WordPress editor/lifecycle workflow has not been redesigned as part of this composer milestone.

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

## 56. January 1, 2027 — Live publication verification and publishing notification lifecycle (Documentation 029)

### Completed scope

- [x] Reauthorize the Facebook Page with the necessary publishing scope through the existing discovery/save flow; verify the connection and publish text, a single image with caption, and multiple images.
- [x] Publish one image and caption via the existing Facebook-assisted Instagram flow with Facebook and Instagram both selected; verify both destinations.
- [x] Distinguish the intentionally unsupported Instagram-only selection from provider failure; no independent hosting implementation.
- [x] Add sanitized Facebook pre-publication identity and photo-upload error diagnostics; preserve error/outcome semantics and existing credential handling.
- [x] Reuse shared notification styling, icons and dismissal controls for per-account publication results, with one result box and one dismiss button.
- [x] Cancel stale dismissal when a new message replaces the old one; hide empty/dismissed result widgets and clear results on New Post when idle.
- [x] Give WordPress preparation cancellation warning severity; give unavailable/preparation/creation failures and blocked Instagram retry guidance error severity. Keep progress non-dismissible; preserve the retry outcome contract.
- [x] Use the Python-style `set_text()` method for PublishStatus and its callers; do not rename other Qt `setText()` methods.
- [x] Maintain safe plain-text display, including warning text for successful remote publication with failed local history/cleanup.
- [x] Add six regression test cases and extend the existing PostsPage success/reset test.

| Publishing feedback | Appearance and lifetime |
|---|---|
| In progress | Shared neutral/grey progress appearance; no X button and no automatic dismissal |
| All accounts succeed without warnings | Shared green success appearance; one X dismisses the whole result; automatically cleared using the existing 10-second success policy |
| Confirmed failure (including mixed results) | Red error appearance; persists until explicitly dismissed or reset |
| Unconfirmed outcome, local history failure or resource-cleanup warning without a confirmed failure | Amber warning appearance; persists until explicitly dismissed or reset |

Each completed request displays a single styled box with one line per account (not a separate timer or X for each account). The result widget and the separate aggregate application notification retain their own lifecycle. Dismissing feedback changes its presentation only: it does not delete publication history, reinterpret an outcome or invalidate retry eligibility. New Post, when the workflow is idle, clears the draft and status and explicitly discards the previous retry context while retaining the existing account selection. A busy guard prevents New Post from clearing active publishing or WordPress tag-preparation work. Replacing a message cancels the previous dismissal timer, so a stale success timer cannot erase new progress or warnings.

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