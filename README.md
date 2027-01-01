# SocialFlow

> **Current checkpoint — January 1, 2027 (Documentation 029):** WordPress publishing (including rich formatting), Facebook Page text/single-image/multiple-image publishing and Facebook-assisted single-image Instagram publishing are live verified in the developer's Linux Mint checkout. Missing Facebook publishing permission was resolved by renewing the authorized token; sanitized publishing diagnostics and styled, dismissible per-account publishing feedback are implemented. **9,817 offline tests passed in 48.56s.** Code commit 0d5e962 is synchronized with origin on refactor/code-maintainability; Documentation 029 is prepared and its commit/push is pending. The January 1 section at the end of this document is authoritative; older dated checkpoints and original planning sections are historical.

**Historical status (October 31, 2026):** WordPress implementation includes category publishing/editing, remote title/excerpt/status/media editing, and Trash/Restore. See the final section for the latest checkpoint and pending live verification; earlier phase summaries below are historical.


SocialFlow is a cross-platform desktop application for creating,
managing, publishing, and updating content across multiple online
platforms from a single interface.

## Supported Platforms

SocialFlow is being designed to integrate with:

-   Facebook
-   Instagram
-   WordPress

External integrations will use the officially supported APIs and
capabilities available for each platform.

## Features

Current highlights include a rich-text composer, destination-specific rendering, local publication history, English/Croatian editor appearance preferences, compact WordPress tag/category controls, offline publication previews and styled per-account publishing feedback. See the January 1 section for current live evidence and verification limits.

The original project scope below is retained for context:

-   Create and edit posts from one desktop application.
-   Publish content to one or multiple platforms.
-   Work with text and images.
-   Prepare images for platform-specific requirements.
-   Retrieve and manage supported tags and metadata.
-   Display the latest posts from connected pages, accounts, and
    websites.
-   Edit and update existing posts where supported by the destination
    platform.
-   Handle publishing results independently for each platform.
-   Support Croatian and English content with language identification.
-   Automatically detect Croatian or English content where reliable,
    with manual language selection when needed.
-   Preserve Unicode characters, including Croatian characters such as
    č, ć, ž, š, and đ.
-   Maintain application logs and production error reporting.
-   Run on both Linux and Windows.

## Technology

Current implemented dependencies:

-   Python 3.12+
-   PySide6 / Qt 6
-   QtAwesome 1.4.2 (centralized desktop icons; QtPy transitive)
-   Pillow
-   pytest
-   pytest-qt
-   keyring (OS-backed credential storage)

SQLite/SQLAlchemy and HTTPX are architectural preferences for future work,
not current runtime dependencies. WordPress REST communication currently uses
Python standard-library `urllib` over HTTPS.

## Development Status

SocialFlow is a Python/PySide6 desktop application with Posts and Accounts pages, local account and publication-history storage, multilingual text editing, image preparation, destination selection and application-wide notifications.

WordPress publishing and remote post workflows, Facebook Page text/photo/album publishing and Facebook-assisted single-image Instagram publishing are implemented and covered by offline tests. Configured credentials use the OS keyring; provider calls use authenticated HTTPS. WordPress missing tags require explicit confirmation before creation. Remote post editing supports the implemented text, metadata, taxonomy, media and trash/restore operations.

Publishing runs in background Qt workers with guarded startup/shutdown and independent per-account results. Retry Failed excludes unconfirmed final outcomes; assisted Instagram uses the receipt from its required Facebook publication without repeating a successful Facebook post. Local history stores stable publication identity, images, tags and supported WordPress metadata; local persistence errors are distinguished from remote publication success.

The feature-first architecture has been decomposed into focused composition builders, workflow coordinators and shared infrastructure. The completed visual enhancement uses centralized QtAwesome icons and reusable widgets for password visibility, action buttons, primary navigation and notifications. The latest offline regression was **8,954 passed in 42.51s**. The developer confirmed live connection verification for WordPress, Facebook and Instagram, and the new account controls. Live Instagram discovery with an actual User token and new live publication remain unverified at this checkpoint. Windows release validation remains pending. See the December 19 section for the current checkpoint, scope and release gates.


## Documentation

Detailed project documentation is available in:

-   [`FEATURES.md`](FEATURES.md) --- feature requirements and project
    roadmap.
-   [`ARCHITECTURE.md`](ARCHITECTURE.md) --- current technical
    architecture.
-   [`DECISIONS.md`](DECISIONS.md) --- significant technical decisions
    and their reasoning.
-   [`DEVELOPMENT.md`](DEVELOPMENT.md) --- development environment,
    workflow, testing, and setup instructions.

## Operating Systems

Target operating systems:

-   Linux
-   Windows

Linux Mint is currently used as the primary development environment.

## Project Scope

SocialFlow focuses on providing a unified desktop workflow for managing
content across supported publishing platforms.

Platform-specific functionality depends on the capabilities and
restrictions of the official APIs provided by Facebook/Instagram and
WordPress.

## Publishing Reliability and Diagnostics

- Publishing results classify failures as **transient**, **permanent**, or
  **unknown** for user-facing status messages. This classification does not
  automatically determine retry eligibility.
- The publishing service logs account/destination and exception type rather
  than the raw publishing exception message or post text.
- Persistent UTF-8 rotating logs are initialized at application startup under
  the platform-specific application data directory in `logs/socialflow.log`.
  Rotation is configured at 2 MiB with three backups.
- Logging setup filesystem errors are handled with a generic warning; main
  window construction failures are logged and re-raised internally, while the
  top-level `run()` function returns exit code `1` on startup creation/display
  failure. A main-window construction error may currently produce two log
  entries (a known review item).
- Production-wide exception capture, email notifications, and validation of
  real platform integrations remain pending.

## Current WordPress Capability Boundaries

| Capability | Status |
| --- | --- |
| Connection verification | Implemented; background Qt worker |
| Create text/image posts | Implemented; live-site validation pending |
| Retrieve and create remote tags | Implemented; live-site validation pending |
| Assign tags to published posts | Implemented through remote tag ID resolution; live-site validation pending |
| Retrieve recent remote posts | Implemented; background Qt worker |
| Edit existing remote post text and tag assignments | Implemented; background Qt workers |
| Edit remote images or other metadata | Not implemented |
| Facebook / Instagram API publishing | Not implemented |

Local publication history and the separate remote WordPress post list must not
be confused: loading a local history entry into the composer does not update a
remote post.

## WordPress Tag Confirmation and Publishing Reliability (Phases 21.2–21.9.21)

For selected WordPress accounts, the Posts page prepares a tag-creation plan
before publishing. Existing tags are resolved using shared Unicode-aware name
normalization. Missing tags require an explicit confirmation dialog; declined
creation or lookup/creation errors cancel the pending publish. Approved missing
tags are created by Qt workers, and the publisher resolves remote IDs for the
post-creation request. Duplicate and ambiguous matches are guarded. These
operations have automated tests but have not been verified against a live site.

Publishing runs in a Qt worker/controller with safe user-facing error messages,
traceback logging for unexpected worker exceptions, progress reporting,
selective retry for failed accounts, and lifecycle cleanup. Regression tests
cover restarting after failures, clearing stale retry state, successful
subsequent publishing, and main-window closing after successful or failed
publishing (including repeated close requests). The **historical 1081-test checkpoint**
is developer-reported; this documentation update did not run pytest.

## WordPress Remote Tag Editing (Phase 21.9.30)

Remote WordPress posts now retain assigned tag IDs from the REST response.
The editor loads the active WordPress account's tag catalog asynchronously and
displays tag **names** in a checkbox list. IDs remain the source of truth when
saving. Assigned tags missing from the catalog are shown as **Unknown WordPress
tag (ID N)** and remain removable.

Text-only saves omit the optional `tags` update field; changing tag membership
sends the selected numeric IDs (including an empty list to clear all tags).
The remote-post update uses the selected account's credentials and post ID.
The page clears stale tag names on account changes and ignores outdated
background results. Failed saves restore the editing controls without
discarding the unsaved selection.

This selector is separate from the tag selector used when publishing new
posts. Live WordPress validation, remote media/other metadata editing, and
Facebook/Instagram integrations are still pending.

**Historical developer-reported test result:** 1,188 passing tests after Phase
21.9.30. This is not a fresh test run performed during documentation editing.

## Asynchronous Lifecycle Hardening (Phases 21.9.31–21.9.59)

The subsequent WordPress and publishing work concentrates on **Qt callback
ownership, request identity, cancellation, and shutdown safety** rather than
new platform capabilities. Regression tests cover account switching during
remote post and tag loading; remote post saving; featured-media selection and
dialog reopening; stale tag creation/loading callbacks; publishing completion,
retry, and controller reuse; and cancelling WordPress tag preparation before
starting another publish request.

Publishing worker notifications are forwarded through controller-owned
`@Slot` methods that check `_shutting_down`, preventing queued progress,
result, or error notifications from reaching consumers after shutdown.
The same pattern is implemented for the WordPress tag-preparation,
tag-creation, and remote-post-loading controllers. Each of those three
controllers has regression tests for queued success/error notifications
after shutdown and normal result-before-`finished` delivery.

These safeguards protect the UI from stale asynchronous notifications.
They do **not** cancel an already completed remote API operation, guarantee
remote transaction rollback, or establish live WordPress compatibility.

**Latest developer-reported full-suite checkpoint:** **1,478 tests passed** after Phase 21.9.59 (October 26, 2026). This documentation review did not execute pytest. The uploaded archive contains the three new remote-post-loading controller tests and the guarded-slot implementation.

## October 31, 2026 — Current WordPress Implementation and Handoff

> **Historical October 31 checkpoint (superseded by the December 18, 2026 handoff).** Source baseline: `SocialFlow_Python Pycharm(20261031-223824).zip`. The developer reports that the complete automated test suite passed and that Phase 21.9.72D2-C2 was committed and pushed. Documentation preparation did **not** rerun pytest or perform live API checks.

### Implemented in the desktop application

- **Accounts:** two-column master/detail UI, explicit New/Edit modes, platform placeholder selection, and masked saved WordPress application password with show/hide control. Existing WordPress Application Password authentication and account verification remain supported.
- **Posts:** Create Post, My Posts, and Trash tabs; a compact two-column composer; WordPress post title required when publishing to WordPress, but not for other destinations.
- **Create Post:** WordPress categories loaded per selected account; hierarchical multi-selection, category creation with optional parent, confirmation, asynchronous loading/creation, and category IDs included in publishing. Tag and featured-image workflows remain available.
- **My Posts:** retrieve a deliberately small recent set (approximately 5–10; **no pagination**), show remote post titles, edit title/content/excerpt/status/tags/featured media/categories, and save via the WordPress REST API. The category selector displays category names while retaining numeric WordPress IDs.
- **Trash:** move selected WordPress posts to Trash, list trashed posts, and restore a post as a draft, with request/account lifecycle guards.
- **Reliability:** guard stale Qt callbacks and account changes, lock controls during operations, restore unsaved changes after failed updates, and distinguish omitted optional update fields (`None`) from explicit empty category/tag assignments (`()`).

### Remaining before closing the WordPress section

1. **Controlled live verification** of category publishing and editing on the existing disposable WordPress test site: assign multiple categories, edit and remove assignments, check persisted REST/WordPress results, and confirm unrelated fields remain unchanged. The application was launched successfully, but that alone does not establish these end-to-end results.
2. **Final WordPress integration smoke test** across Create Post, My Posts, Trash, Restore, account switching, and failure recovery. Earlier live WordPress REST connectivity and account authentication were verified; do not confuse those checks with verification of every newly added category flow.
3. **Review any issues found** and rerun the complete automated suite before marking WordPress fully finished.

**After WordPress sign-off:** choose the next Meta platform (Instagram or Facebook) and verify its official API requirements before implementation. Both integrations are still unimplemented. Packaging, Windows end-to-end verification, and production error-email delivery are separate future work.

**Development commands:** `python -m socialflow` to launch; `QT_QPA_PLATFORM=offscreen python -m pytest -q` for headless Linux tests. Keep credentials and the local-only `AGENTS.md` out of public Git commits.

## November 1, 2026 — WordPress Signoff and Next Architecture Milestone

**Current handoff; supersedes the October 31 pending-live-verification list above.** The developer reported that all six controlled live checks passed: category catalog loading, publishing with multiple categories, editing/persisting assignments, clearing assignments, moving a post to Trash, and restoring it as Draft. The developer also reported that the complete headless pytest suite passed; the exact count was not supplied. These results were reported in conversation, not independently executed during this documentation update. Broader account-switching, failure-injection, and packaging verification should not be inferred from those six checks.

**Next priority is architectural refactoring, NOT Instagram/Facebook implementation yet.** Adopt a **feature-first, Laravel-inspired Python/PySide6 modular architecture**, retaining Clean Architecture boundaries. Keep feature-specific views, controllers, requests, services, workers, and components close together in `modules/<feature>/`; put reusable contracts and cross-cutting services in `core/`, external persistence/security in `infrastructure/`, and application wiring in `bootstrap/`. WordPress, Instagram, and Facebook should be independent platform modules behind shared contracts and capability declarations. Do not copy Laravel's PHP HTTP routing conventions into this desktop app.

**Status:** design approved by developer; **no source refactoring has begun**. Preserve existing WordPress behavior, async/account guards, and the small recent-post limit (5–10, no pagination). Migrate in tested, reversible batches; inspect actual source and dependencies before moving anything. Preliminary refactor estimate **35–55 engineering hours**, excluding Instagram/Facebook implementation. See `ARCHITECTURE.md` (target architecture), `DECISIONS.md` (ADR-077), and `DEVELOPMENT.md` (migration plan). `AGENTS.md` remains local-only, never committed.

---

## November 1, 2026 — Approved Mirrored Test Architecture (Latest Handoff)

**Current decision:** The feature-first Laravel-inspired refactor includes **both** `src/socialflow/` and `tests/`. The earlier 35–55-hour estimate is superseded by **41–67 engineering hours** (application restructuring plus 6–12 hours for test restructuring). This is a provisional estimate, not tracked work time. Instagram and Facebook implementation is excluded.

Keep the test tree aligned with feature ownership: `tests/modules/accounts/`, `tests/modules/posts/`, `tests/modules/wordpress/`, and future `tests/modules/instagram/` and `tests/modules/facebook/`. Keep cross-module workflows under `tests/integration/`, infrastructure tests under `tests/infrastructure/`, and common test fixtures in appropriate shared `conftest.py` files or `tests/fixtures/`. Do not create empty directories or force a one-to-one correspondence where it reduces clarity.

**Implementation has not begun.** Migrate source and related tests together in small batches, preserve existing WordPress functionality and Qt worker safety, and run pytest throughout. See `ARCHITECTURE.md`, `DEVELOPMENT.md`, and `DECISIONS.md` (ADR-078). `AGENTS.md` remains local-only.

---

## November 1, 2026 — Implemented Feature-First Architecture (Current)

The architecture migration described in the earlier November 1 planning sections **has now been completed**. Those earlier statements about implementation not having begun are historical, not the current project status.

- Source features: `src/socialflow/modules/accounts/`, `posts/`, and `wordpress/`.
- Feature-owned tests: `tests/modules/accounts/`, `posts/`, and `wordpress/`; cross-feature coverage includes `tests/integration/`.
- Application composition: `src/socialflow/ui/main_content.py` connects the three feature modules.
- Shared infrastructure and contracts remain outside feature modules where appropriate (including credential storage, clock, logging, and application paths).
- Posts does not import WordPress implementation modules; Accounts does not import Posts or WordPress. WordPress adapters may depend on shared Posts contracts/models and Accounts contracts.
- WordPress tag creation planning and service contracts are Posts-owned, with WordPress-specific implementations behind adapters; the legacy WordPress plan name remains as a compatibility alias.
- Instagram and Facebook remain **future integrations**, not implemented by this refactor.

**Verification reported from the working checkout:** `QT_QPA_PLATFORM=offscreen python -m pytest -q` → **2,151 passed**; feature-dependency audit → **0 violations**; `git diff --check` clean; local branch synchronized with remote; desktop application launched and looked/worked correctly in a manual smoke test. These are developer-reported checks, not a new test run against this ZIP.

**Next:** Review these documentation changes, commit/push them on `refactor/feature-first-architecture`, then merge to `main` after final Git checks. Do not commit `AGENTS.md` or credentials.

---

## November 4, 2026 — Facebook Pages Integration Checkpoint

**Current branch:** `feature/facebook-pages-integration`
**Latest verified commit:** `f233571` — `test(facebook): verify text publishing integration and error classification` (pushed)
**Verification:** `QT_QPA_PLATFORM=offscreen python -m pytest -q` → **2,598 passed** (developer's working checkout); Git branch synchronized and working tree clean.

Facebook Pages integration now includes account configuration and persistence, keyring-backed Page access-token services, Graph API HTTP GET/POST support, Page discovery, Accounts GUI configuration/discovery integration, a Facebook text publishing service, and account-specific runtime publisher registration. The Posts publishing workflow routes configured Facebook accounts to `FacebookPublisher` via `PublisherRouter`; the publisher validates the Page configuration, retrieves the selected account's token, and sends a text-only post through the Graph API service.

**Phase 22.4D:** Registered `FacebookPublishingService` and account-specific `FacebookPublisher` in `src/socialflow/ui/main_content.py`, with router and GUI composition tests. Missing/incomplete Page configuration raises `PublisherNotConfiguredError`, retaining the existing user-facing configuration classification. Commit `2af2717`.

**Phase 22.4E:** Added `tests/integration/test_facebook_text_publishing.py` for a successful request, an HTTP 400 OAuth rejection, and an HTTP 503 temporary failure. Updated the Posts error classifier to use `FacebookApiError.is_transient` (`TRANSIENT` when true, otherwise `PERMANENT`); added focused classifier tests. Commit `f233571`.

**Limits:** These are automated, mocked-transport verifications, **not evidence of a successful live Facebook publication**. Image publishing, tag publishing, and Instagram integration are not established by this checkpoint. Phase 22.5 will audit and validate the Facebook publishing GUI, account selection, progress, success, and error presentation before making scoped changes.

Earlier statements that Facebook remains wholly unimplemented, or that the feature-first migration is still pending, are historical.

## November 9, 2026 — Current Facebook Pages Integration Handoff

**Status:** Planned Facebook Pages implementation is code-complete and offline-tested on
`feature/facebook-pages-integration`. Commit `77aafc4`
(`fix(posts): preserve remote publishing success on persistence failure`) was pushed to
`origin/feature/facebook-pages-integration`. The developer reported a clean working tree
and `QT_QPA_PLATFORM=offscreen python -m pytest -q` → **2,905 passed**.

Implemented Facebook scope includes Page account configuration and persistence,
keyring-backed credentials, Page discovery and connection verification, Graph API
transport and structured errors, Posts/Accounts GUI integration, and text, single-photo,
and multiple-photo publishing (2–10 photos). Facebook tag publishing is **not**
implemented. Instagram remains a future integration.

**Reliability:** A successful remote publish remains successful if local publication
history cannot be saved. The failure is retained as `persistence_error`, shown as a
non-sensitive GUI warning, and excluded from failed-publication retry. An image cleanup
error is retained independently.

**Outstanding:** No live Facebook Page publish has been verified. The developer regained
access to a long-inactive Facebook account on November 9, but Page creation returned a
generic policy-related error despite Account Status showing no restrictions. The plan is
to retry Page creation after approximately two days, then establish Meta developer
credentials and perform controlled live Page discovery, connection, text, single-photo,
and multiple-photo checks. Do not put tokens in documentation or commits.

**Repository handoff:** Review and commit these documentation changes on the feature
branch; merge into `main` only after explicit approval and verification. Start the next
code-refactoring effort on a new branch from updated `main`. The historical November 4
checkpoint and older feature-status tables above do not describe the current state.

---

## November 11, 2026 — Instagram Integration and Hosting Provider Handoff

**Latest verified source checkpoint:** `feature/instagram-integration`, commit
`fd24e47967c60734f2400fe1ed1b28084e093152`, pushed to
`origin/feature/instagram-integration`. The developer confirmed a clean working
tree and identical local/remote commit hashes. Full offline suite:
`QT_QPA_PLATFORM=offscreen python -m pytest -q` → **3,381 passed in 8.34s**.
This documentation was prepared from the uploaded
`SocialFlow_Python Pycharm(20261111-210824).zip` source snapshot and the
subsequent verified Git/test results; documentation editing itself does not
constitute a fresh pytest run.

**Implemented Instagram foundation:** account model and configuration, secure
token storage and cleanup, connection verification, Graph API HTTP client and
structured errors, image-container creation/status polling/publishing service,
and an account-specific `InstagramPublisher` registered by `MainContent`.
The adapter accepts exactly one image, rejects unsupported tags, validates
prepared-image consistency, obtains the account token, and requires a public
HTTPS image URL before publishing.

**Image hosting remains intentionally unconfigured.** The provider architecture
includes `InstagramImageUrlProvider`, `InstagramImageProviderConfig`,
`InstagramImageProviderType` (`UNCONFIGURED`, `EXTERNAL_HOSTING`,
`SELF_HOSTED`), and `InstagramImageProviderFactory`. `MainContent` resolves
providers at account-specific publisher construction time. Its default
`UNCONFIGURED` selection supplies `None`; a selected category with no
registered backend raises an error. Registered mock backends are verified
in tests, **not** deployed hosting implementations.

**Next proposed work:** Phase 25.7 — decide on external hosting, self-hosting,
or configuration/security groundwork, then implement and verify an actual
public HTTPS image-hosting backend. Do not interpret the current passing tests
as a live Instagram publication or production readiness. Facebook's planned
text/photo/multi-photo code remains implemented, with live Meta verification
still pending. Earlier statements that Instagram is wholly future work are
historical.

---

## November 26, 2026 — Current Development Handoff (Historical)

- Source snapshot: `SocialFlow_Python Pycharm(20261126-194622).zip`.
- Branch: `feature/instagram-integration`.
- Code commit: `fc0c17eeade59e4d4148e78b139ec3b93d9a8e5b` — `feat: add unified application-wide notification system`.
- Push advanced `a9c8581` to `fc0c17e`; local and remote hashes matched, working tree clean before documentation edits.
- Commit: 98 files changed, 19,465 insertions, 4,434 deletions (includes test relocation and restructuring, not solely new implementation).
- Developer-reported final regression: `QT_QPA_PLATFORM=offscreen python -m pytest -q --tb=short` — **4,616 passed in 13.12s**; `git diff --check` and staged whitespace check clean. Desktop launch and manual verification reported successful. No live publishing was required for this check.
- Documentation review does not constitute a new pytest run or independent live API verification.

### Completed application-wide improvements

- Shared immutable `Notification` model with INFO, PROGRESS, SUCCESS, WARNING and ERROR severities; bounded in-memory manager, queued Qt bridge and dismissible application-wide status-bar display.
- Accounts add/update/remove outcomes, credential storage and cleanup failures, WordPress/Facebook/Instagram verification outcomes and Facebook Page discovery errors.
- Publishing preparation failures, start/progress, aggregate success/partial failure/failure/warnings and interruption; local history persistence and resource cleanup warnings remain distinct from remote publishing success.
- WordPress category creation, tag retrieval/preparation/creation, remote posts/media/Trash retrieval, remote post update, trash and restore feedback. Inline feedback remains available; errors use fixed non-sensitive wording.
- Credential mutation revision tracking and verification context ownership prevent stale results from being accepted or displayed after relevant account/credential changes; historical accepted notifications are not retroactively erased.
- AccountsPage production and tests reorganized by responsibility and provider; existing public import preserved. Legacy empty/cache-only packages removed after dependency scan and backup.

### Next development session

1. Resume Instagram integration at the concrete hosting decision (historically Phase 25.7). The provider interface, configuration enum, factory and runtime resolution are already implemented; do not rebuild them.
2. Inspect `modules/instagram/services/instagram_image_url_provider.py`, `instagram_image_provider_config.py`, `instagram_image_provider_factory.py`, `modules/instagram/adapters/instagram_publisher.py`, `modules/instagram/services/instagram_publishing_service.py` and `ui/main_content.py` under `src/socialflow/`, plus their tests. Confirm the hosting strategy with the developer before implementation.
3. Plan actual public HTTPS hosting, credential/configuration handling, upload failure behavior and resource lifetime/cleanup; implement only the agreed backend in test-first increments. Default `UNCONFIGURED` must remain safe. No vendor or hosting strategy has been selected here.
4. Perform controlled live Meta verification when credentials, hosting and permissions are available. Facebook live Page publication is separately pending. Do not equate mocked transport tests with live success.
5. Defer dedicated architecture refinement until Instagram integration is complete. Do not reopen completed notification work or perform unrelated refactoring. No merge to `main` without explicit approval.

---

## December 4, 2026 — Current Development Status (Historical — superseded by December 15)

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

## December 15, 2026 — Current development status (Historical — superseded by December 16)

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

## December 16, 2026 — Current development checkpoint (Historical — superseded by December 17)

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

## December 17, 2026 — Visual feature completion (Documentation 025) (Historical — superseded by December 18)

### Verified checkpoint

- Code: `ae984d2d7b062a39c1f88183e72843dd3788134e` (`feat(ui): finalize publish icons and notification color handling`).
- Branch: `refactor/code-maintainability`. Developer-reported push advanced origin from Documentation 024 (`82e25bc`) to `ae984d2`; subsequent fetch, status and full SHA comparisons confirmed a clean working tree and matching local/remote HEAD. This documentation revision is not yet committed or pushed.
- Latest offline regression: **8,521 passed in 19.50s**, versus 8,103 at the pre-UI refactoring checkpoint (+418 collected cases, including parametrization). All seven final Linux desktop visual checks were developer-confirmed.
- Source evidence: the December 17 archive `SocialFlow_Python Pycharm(2).zip` (1,086,109 bytes; 794 entries; CRC clean) contains 787 Python files: 353 under `src/` and 434 under `tests/`, including 391 `test_*.py` files (390 outside the local live-test tree). It includes six root Markdown documents and `pyproject.toml`. Archive counts are filesystem inventory, not verified Git tracking counts.
- This update reviews the supplied source and developer-reported terminal/GUI results; it does not rerun tests, independently query GitHub, perform a live publication, or certify Windows/release packaging.

### What's new

The desktop now uses a shared QtAwesome icon library and reusable UI components: WordPress password visibility, labeled account and post actions (including Publish and Trash), centered primary navigation icons, and severity-aware notification dismissal. The developer verified all seven final GUI checks on Linux Mint. The full offline suite grew from 8,103 to 8,521 cases (+418).

The visual feature is complete; it does not add provider capabilities. The Settings tab remains a placeholder, and live authentication/permissions, publication, recovery and release verification are still pending. Runtime theme refresh is deferred; new icons follow the current Qt application palette at creation time.

For developers: install from `pyproject.toml` using `python -m pip install -e ".[dev]"`, launch with `python -m socialflow` in a normal desktop environment, and run offline regression with `QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short`. See DEVELOPMENT.md for the detailed test workflow and live gates.

### Live readiness and remaining limits

- Linux Mint desktop startup via `python -m socialflow` succeeded and the final icon GUI checks passed. The developer reported that the WordPress test site and admin login were accessible, and WordPress connection feedback was observed earlier in the app. Facebook and Instagram browser sessions were available. Browser login alone does not establish app credentials, required permissions, or destination identity; no current end-to-end remote publishing result is claimed.
- LT-1 has partial current evidence (startup and visual UI checks). Finish the remaining read-only startup/log, account/history/image and clean shutdown checks as needed on the synchronized checkpoint; then proceed to LT-2 account verification. Do not repeat completed refactoring or icon work.
- The reported WordPress tag retrieval failure remains unresolved. Empty catalog handling of `X-WP-TotalPages: 0` is an unconfirmed hypothesis; reproduce with sanitized diagnostics before changing code.
- The Settings tab has an icon but there is no dedicated Settings page. `MainContent._show_selected_page` handles Posts and Accounts only, so selecting Settings does not switch to a new page.
- Existing palette-based icons do not automatically refresh on runtime application palette changes. New icons use the current palette; restart after a system theme change if needed, provided Qt detects the new palette. A dedicated theme manager and dynamic icon refresh are deferred. Windows runtime, DPI/style differences and packaging/license-notice verification remain open.
- No new provider capability, credential storage format, API permissions, publication behavior or remote mutation is implied by visual icon changes. Preserve independent outcomes and never automatically retry an unconfirmed final publication.
- The earlier transport/storage/security boundaries and deferred limitations remain in force; offline tests are not a security guarantee or live provider sign-off.

## December 18, 2026 — Account setup, credential safety and reusable feedback (Documentation 026) (Historical — superseded by December 19)

### Verified checkpoint

- Branch: `refactor/code-maintainability`; code commit `dfc5f29` — `feat(accounts): improve credential management and reusable UI feedback`.
- Developer-reported push advanced `72d3b49` to `dfc5f29`. Subsequent fetch, status and abbreviated SHA checks confirmed matching local/remote HEAD and a clean working tree. Commit scope: 74 files changed, 4,529 insertions and 475 deletions (including the generalized conversion service and its renamed test). Documentation 026 is prepared after this code commit; its own commit/push is pending.
- Full offline regression: **8,752 passed in 23.40s** with `tests/wordpress_live_test/` excluded; +231 collected cases compared with the Documentation 025 baseline of 8,521. The developer reported clean staged diff checks and no tracked local-only files.
- Source evidence: `SocialFlow_Python Pycharm(3).zip`, 1,125,043 bytes, 808 entries, CRC clean; 801 Python files (361 under `src/`, 440 under `tests/`), including 397 `test_*.py` files (396 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. Archive inventory is not a Git tracked-file count.
- This documentation review uses the supplied source and developer-reported tests, GUI checks and Git evidence. It does not rerun tests, independently query GitHub, perform a remote mutation, or certify Windows/release packaging.

### What's new

- **Guided setup:** information icons beside Name, Platform, WordPress site URL/username/application password, and Facebook User token/Page selection/Page ID/Page name. Hover for a short palette-styled explanation; click for detailed instructions and, where provided, an official-documentation link.
- **Facebook accounts:** the saved Page is displayed as `Saved: <Page name>` on reopening even without fresh discovery. Enter a User access token for discovery; select a Page to obtain its separate publishing credential. Both tokens are stored through the existing per-account keyring credential service on explicit create/save; the User token can now be restored masked and deliberately revealed/copied. Blank User token on save preserves a previously saved value.
- **Connection and publishing safety:** verify the Page credential against the configured identity before publishing; clear, sanitized recovery guidance for invalid/expired credentials, missing/mismatched identity and rejected permissions. No final publication request is attempted after a failed preflight. Existing unknown-outcome protections remain.
- **Notifications:** shared severity icons/colors, dismiss X controls and automatic expiry for transient application and inline messages (10 seconds for success/info; 20 seconds for warning/error; progress has no automatic timeout). Dismissal is a presentation action, not cancellation or a change to the publication result.
- **Credential lifecycle:** account removal and provider conversions away from Facebook clean up both stored tokens; normal application composition journals recoverable cleanup of obsolete Facebook/Instagram credentials. No secrets are added to account JSON or cleanup journal.

### Account setup in the desktop app

WordPress: enter the site's HTTPS base URL, actual login username (not display name), and a generated WordPress application password from the matching user's profile, not the normal login password. The built-in help explains these fields.

Facebook: use the appropriate registered Meta app in Graph API Explorer, obtain the User access token with required Page access, inspect it in Access Token Debugger and extend it if available. The built-in help lists `pages_show_list`, `pages_read_engagement`, and `pages_manage_posts` for the discovery/publishing workflow. Paste the User token, choose Discover Pages, select the intended Page, then Create account or Save changes. Verify connection uses the saved Page token, not the text in the User token field. To renew, use a fresh valid User token, rediscover/select the Page and save. A restored User token is not automatically revalidated by loading the account. Reveal/copy only when needed; the system clipboard can retain the secret.

For developers: existing dependencies in `pyproject.toml` are unchanged. Launch via `python -m socialflow`; full offline regression: `QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short`. See DEVELOPMENT.md and ARCHITECTURE.md for workflow and boundaries.

### Live readiness and remaining limits

- WordPress and Facebook account setup/connection verification were developer-reported successful in the live test environment. The developer also confirmed the revised tooltips, notifications, saved Page display, and restored masked Facebook User token with reveal/copy behavior in the Linux desktop app. These are connection/UI checks, not end-to-end live publication results. No credentials, account-specific identifiers or raw provider responses are recorded here.
- Facebook access checks run on user-requested Verify connection and as a read-only preflight immediately before Facebook publishing. There is no background token-expiration calendar, proactive days-before-expiry notification, automatic token refresh, or guaranteed permanent token. A successful Page identity check is not proof every publishing permission is available or will remain valid. Discovery validates the User token independently; a saved User token can still be expired even when the Page token works.
- The current field help covers WordPress credentials and Facebook discovery/renewal for an already registered Meta app. A full app-registration/use-case/permission-review walkthrough and Instagram-specific field help are not completed. Meta UI, token types, lifetimes and permission requirements may vary; consult the provider's tools/documentation and verify the actual token type and validity rather than assume the tokens are interchangeable. No app secret is needed in the SocialFlow account form.
- The prior WordPress tag retrieval issue remains unresolved; reproduce with sanitized diagnostics before changing code. The empty-catalog header hypothesis is not verified. Instagram professional account configuration/permissions and hosted-media/publication checks remain outstanding. No new live published content is evidenced.
- Settings still has no dedicated page. Runtime theme refresh, cross-platform runtime/DPI verification, packaging and license notices remain deferred. The established storage, network and publication-outcome safety boundaries remain in force; offline tests are not live-provider sign-off.

------------------------------------------------------------------------

## December 19, 2026 — Instagram account management and safe regression checkpoint (Documentation 027) (Historical — superseded by December 28)

### Verified development checkpoint

- Working branch: `refactor/code-maintainability`. The latest code and Documentation 027 are prepared for review and commit; no new commit SHA, push, clean working-tree state or remote synchronization is claimed.
- Developer-reported final offline regression: **8,954 passed in 42.51s**, excluding `tests/wordpress_live_test/`, with isolated data directories and headless Qt. `git diff --check` returned no output. The account-view regression passed **1,639 tests in 10.24s** after the final validation fix.
- Comparison: Documentation 026 recorded 8,752 collected passing cases; this checkpoint records 202 more. The pre-final-review milestone was 8,946 passed in 42.57s; the validation fix added eight cases.
- Source evidence: the December 19 archive `SocialFlow_Python Pycharm(6).zip` (1,174,089 bytes; 827 entries; CRC clean) contained 820 Python files (372 under `src/`, 448 under `tests/`), including 404 `test_*.py` files (403 outside the local live-test tree), six root Markdown documents and `pyproject.toml`. All Python source in that archive parsed successfully. The final validation fix and its existing-test adjustment were made locally after this archive; their regression results are developer-reported. Archive counts are not Git tracked-file counts.
- This update uses the reviewed source and developer-reported test and GUI evidence; it does not independently rerun the full suite, query the current remote branch, perform a remote mutation, or certify Windows/release packaging.

### What's new

- Instagram-specific field help explains the Facebook Login integration, the professional account and linked Page requirements, manual and discovered account setup, User ID/username, publishing token and optional discovery User token. It uses the same reusable field-help and sensitive-text controls as Facebook.
- Instagram access tokens can be shown/hidden and copied deliberately; the actual saved token is restored masked. The new optional User token is stored separately from the identity-bound publishing token. Saving unchanged or blank credential fields preserves the previously saved values in the applicable account context.
- Discover Accounts retrieves linked Instagram accounts for accessible Pages outside the UI thread. Explicit selection fills Instagram User ID, username and the Page-derived publishing credential. A saved account displays `Saved: <username>` (ID fallback) when the metadata matches; a displayed saved label is not a fresh discovery result.
- Read-only Instagram identity verification is shared with the publishing preflight. Invalid credentials or permissions produce sanitized recovery guidance rather than raw provider diagnostics; no automatic retry of an unconfirmed final publication is introduced.
- Final review fixed an invalid-ID failure before creation or platform conversion could change persisted metadata or delete obsolete credentials. Existing incomplete-account behavior without a supplied publishing token remains supported; a valid ID and replacement publishing token are required when changing an existing Instagram identity.
- Automated tests now isolate both application data and OS-keyring access. The ordinary offline run excludes the local live-test directory; real account data and live credentials are not test fixtures.

### Run locally

From the repository root with the existing virtual environment active, launch the desktop with `python -m socialflow`. Do not launch the desktop with the offscreen test environment.

Run the protected offline suite:

```bash
test_data_home=$(mktemp -d) &&
XDG_DATA_HOME="$test_data_home" \
LOCALAPPDATA="$test_data_home" \
QT_QPA_PLATFORM=offscreen python -m pytest --ignore=tests/wordpress_live_test -q --tb=short
```

### Live readiness and remaining limits

- The developer verified WordPress, Facebook and Instagram account connections in the Linux desktop application, including after restarting. Instagram's existing manual configuration, saved-account label and masked publishing token were observed working. The discovery User-token input was empty because the developer had never supplied one; this is expected behavior and is not a failed credential restore.
- Discovery, separate User-token persistence and restoration have automated coverage. A live discovery/selection/save/restart round-trip with an actual User token is not evidenced. The developer elected to proceed with the code/documentation checkpoint without requiring that live gate or a new live publication first.
- Successful connection verification is read-only identity/access evidence, not proof of all publishing permissions or future token validity. Credential errors are surfaced during explicit verification, discovery or publishing; no background expiration scheduler, proactive days-before-expiry notification, automatic refresh or permanent-token guarantee is implemented.
- Current Instagram publishing is single-image, through the existing configured hosting boundary (Facebook-assisted in the current desktop composition). Confirm a successful Facebook receipt and hosted media before attempting assisted Instagram publication. No new live publication, edit or destructive provider operation is evidenced by this checkpoint.
- Discovery is bounded to one response batch (default 25 Pages, configurable up to 100 through the service); pagination is not implemented. A discarded discovery request may leave a global progress notification visible until dismissed/replaced. Its late account results are rejected, and controls are restored when the worker finishes.
- The previously reported WordPress tag retrieval issue remains open; reproduce with sanitized diagnostics before changes. Settings, runtime theme refresh, cross-platform runtime/DPI checks, packaging and license notices remain deferred. Do not equate this development checkpoint with release readiness or a merge to main.

------------------------------------------------------------------------

## December 28, 2026 — Rich-text composer, language appearance and destination previews (Documentation 028) (Historical — superseded by January 1, 2027)

### User-facing changes

- WordPress empty tag and category collections are accepted without a retrieval error. Compact, checkable dropdowns show selected names; add and clear actions, category parent/child hierarchy and spacing have consistent behavior.
- The composer starts in a maximized desktop window, with a scrollable editing column and separate publishing controls. Linux dual-monitor behavior improved during live testing.
- A rich-text toolbar supports bold, italic, underline, strikethrough, font family and size, paragraph/heading levels, alignment, lists, foreground/highlight colors, links, undo/redo and clear formatting. Rich formatting is preserved in local publication history and restored when reopening a saved post.
- WordPress receives validated HTML/Gutenberg block content for rich posts; Facebook and Instagram receive plain-text equivalents, with list markers and link destinations where needed. Automatic language indicators never become intended published formatting. Older plain-text posts continue to work.
- Settings provides colored underlines, different fonts, or both for English and Croatian. Font choices are persisted, unsuitable text fonts filtered, unavailable fonts fall back, and explicit manual fonts remain authoritative.
- Preview opens locally for WordPress, Facebook and Instagram without requiring connected accounts or invoking publication. It shows the rendered text, WordPress title, original local image thumbnails and destination-specific content warnings. Instagram shows the converted caption character count and limit. Preview does not fetch external resources, prepare/upload images or reproduce an actual website theme.

### Destination support at this checkpoint

| Destination | Content preparation | Live evidence |
|---|---|---|
| WordPress | Rich HTML/Gutenberg or legacy plain text; title required; tags/categories and images | Developer verified posting and rich formatting |
| Facebook Pages | Plain-text projection; text, single image, or up to ten images through existing publisher | Account connection verified previously; live publication pending |
| Instagram | Plain-text projection; 2,200-character caption bound; single-image assisted workflow | Account connection verified previously; live publication pending |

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

## January 1, 2027 — Live Facebook/Instagram verification and publishing feedback (Documentation 029)

### Current destination support

| Destination | Supported composition and publication | Live evidence |
|---|---|---|
| WordPress | Rich HTML/Gutenberg or legacy plain text; destination title, tags/categories and images | Previously verified publication and rich formatting |
| Facebook Pages | Plain-text projection; text-only, one photo with optional caption or 2–10 photos | Text-only, one image with text and multiple images verified |
| Instagram | Plain-text projection, 2,200-character converted caption limit, one image; current desktop route requires exactly one selected Facebook Page | Simultaneous Facebook and Instagram publication verified; Instagram-only intentionally rejected |

Facebook and Instagram do not preserve visual font sizes, colors or rich HTML through these implemented publishing routes. The WordPress theme/editor may affect final appearance. Offline previews do not certify publication permissions, exact final appearance or hosted-media availability.

### Publishing experience

- Successful Facebook credential renewal resolved the observed publication permission failure; no change to the publishing request or image-upload algorithm was required.
- The per-account status now reuses the shared inline notification widget with consistent severity colors, icon, X dismissal and success timer. The two successful account lines can be dismissed together or expire automatically after 10 seconds. Failed/unconfirmed outcomes and warnings remain visible until explicitly dismissed or the editor is reset.
- New Post clears completed feedback and invalidates the previous retry context; busy publishing/preparation is protected. The message's disappearance is not a remote deletion or a retry signal.
- Independent Instagram-only publishing would require an alternative image-hosting strategy. The existing Facebook-assisted implementation remains unchanged.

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