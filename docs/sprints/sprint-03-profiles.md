# Sprint 3 — Matrimonial Profiles

**Status:** Approved (22 December 2026)
**Scope:** SRS Sprint 3. Endpoints and rules are in [api.md](../api.md).

## Added

| Area | What was added |
|------|----------------|
| Profile | One profile per member account, created as a draft on first use, with a public profile ID such as `NM100001` |
| Sections | Basic details, location, education and career, family, lifestyle and hobbies, About me, partner preferences |
| Progress | Completion percentage, and the list of fields still needed before submission |
| Photos | Up to 6 photos: upload, reorder, choose the main photo, delete |
| Privacy | Who sees photos, contact details and income; hide the whole profile |
| Approval | Submit, approve, reject with a reason the member sees, and a status history recording who decided |
| Mobile | Profile tab with a 9-step setup, edit screens for every section, photo gallery, privacy and a preview with submit |
| Admin panel | Profiles page: approval queue by status with paging, and a review page with photos, details, history, approve and reject |
| Database | Migration `0004_profiles`: the nine tables the SRS lists |

## How photos are protected

- The server decodes every upload and accepts only real JPEG, PNG or WebP
  images, at least 300 pixels on each side and under 8 MB. It refuses huge
  images before decoding them.
- Each photo is re-encoded as JPEG, fitted within 1600 pixels, with a
  400-pixel thumbnail. Re-encoding removes EXIF data, including GPS location.
- Files are stored outside any public folder. They are reachable only through
  links the API gives out, which are signed for one viewer and expire after
  10 minutes. Each time a link is opened, the server checks again that the
  viewer may see the photo.
- Uploads are limited to 30 an hour per member.

## Who can see what

`app/modules/profiles/visibility.py` holds the rules for every module:

- The owner, `super_admin` and `verification_staff` see the whole profile.
- Other members see a profile only when it is approved, not hidden, and the
  account is active. Discovery, which shows profiles to other members, is
  Sprint 4.
- Other members see a photo only if the photo is approved and the owner shows
  photos to all members. "Connections only" means nobody else until
  connections exist in Sprint 6.
- Contact details can never be shown to all members.

## Defaults to confirm

The client has not yet decided these (SRS section 8). Each can be changed
without code changes where noted.

- New profiles need staff approval (`PROFILE_APPROVAL_MODE=manual`).
  `automatic` approves on submit.
- Editing the details or photos of an approved profile sends it back for
  review, and it is hidden until approved again. Preferences and privacy
  changes do not.
- Photos are visible to all members by default. Contact details and income are
  visible to connections only.
- Required before submission: name, marital status, height, mother tongue,
  location, highest qualification, occupation and About me. A photo is not
  required.

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 100 passed (39 new) |
| Mobile `tsc --noEmit`, `eslint` | No errors |
| Mobile `jest` | 23 passed in 7 suites (7 new) |
| Admin `oxlint`, `tsc` and `vite build` | No errors; build succeeds |
| Admin `vitest` | 8 passed (4 new) |
| Android debug build (arm64) | Succeeds (see the image picker note below) |
| `alembic check` after `upgrade head` | No differences |

On a Realme RMX3867 (Android 16), against the local API, with a new account:

- The Profile tab created a draft with ID NM100001 at 0%.
- All nine wizard steps saved, including "Skip for now" and the height and
  income lists.
- A photo chosen in the system photo picker was uploaded, compressed and
  shown through its signed link, marked "Waiting for approval".
- A partner age range of 30 to 25 was refused, with the message on the
  "Age to" field.
- The preview showed the age worked out from the date of birth and every
  section entered, and the profile was submitted.
- A temporary verification staff account listed it in the review queue,
  loaded its thumbnail and approved it, and the history recorded both
  changes. After restarting the app the profile showed as approved, with the
  photo as its avatar.
- Hiding the profile in Privacy showed the hidden notice.

The test accounts, their photo files and the test image on the phone were
deleted afterwards.

Fixed during this check:

- Field errors on the profile screens sat below the buttons; they now appear
  above the save button, with a pointer to the fields marked in red.
- The range error named API fields ("age_min"); it now reads "The highest age
  cannot be below the lowest age" and is attached to the upper field.
- Profile screens added the status bar gap twice under the navigation header.
- An approved but hidden profile said both "visible to members" and "hidden".

`react-native-image-picker` 8.3.0 compiles against Android SDK 35, but the
fbjni library used by React Native 0.89 needs 36 or later.
`mobile/android/build.gradle` makes it compile with the app's SDK instead;
remove that block once the library catches up.

## Not verified

- **Admin panel in a browser:** covered by component tests and by calling the
  same endpoints directly.
- **Docker Compose and CI:** Docker is not installed on the development
  machine; the new media volume and Dockerfile change have not been run.

## Known limitations

- Photos are stored on the API server's disk. This needs a persistent,
  backed-up volume and works for one API server; more servers need object
  storage such as S3, which can be added behind `app/core/storage.py`.
- The upload size limit is checked after the upload is received. In production
  the reverse proxy must also limit request size (for example NGINX
  `client_max_body_size 10m`).
- Mother tongue, religion, community and places are free text. Lists of
  values (master data) come with the admin panel in Sprint 11.
- Review is for the whole profile; staff cannot approve or reject single
  photos until Sprint 8.
- A profile created by a family member has one account; several managed
  profiles per account are not supported (SRS section 3).
- Deleting an account leaves its profile and photos stored but invisible;
  erasure is Sprint 8.
