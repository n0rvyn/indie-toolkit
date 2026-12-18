# Direct listing updates and screenshots

Use supported ASC endpoints, installed Fastlane or the bundled helpers only within the user's authorized listing scope. The metadata helper supports four explicit modes and never submits/releases, selects a build, changes prices, deletes screenshots, changes privacy declarations, or sends correspondence.

## Credentials

Set process-local environment variables in the owner's local shell, using placeholders:

```sh
export ASC_KEY_TYPE=individual
export ASC_KEY_PATH='<absolute .p8 filepath outside repository>'
export ASC_KEY_ID='<key ID>'
unset ASC_ISSUER_ID
```

For team keys use `ASC_KEY_TYPE=team` and `ASC_ISSUER_ID='<issuer ID>'`; existing `key.info` discovery remains supported by the readback script. Individual mode requires an explicit filepath and key ID. Missing issuer in team mode is an error, not an implicit switch to individual. Individual tokens use `sub=user` and omit `iss`; team tokens use `iss`. A stale team issuer is ignored only when individual mode is explicit.

Authentication necessarily reads the key in the local tool process and creates a short-lived in-memory token. It does not upload the private key. Never display key contents, tokens, authorization headers or signed upload URLs. Do not copy keys into the package, generate new keys, initialize persistent credentials, or reset permissions. Authorization to use an existing key does not authorize broader account changes. Respect approval/network denials.

The metadata helper uses `cryptography` for signing (existing readback dependency), plus installed macOS Swift/ImageIO for full PNG/JPEG decoding. `asc_image_probe.swift` is compiled once per process into a private temporary directory; the executable and module cache are temporary, and no user environment is changed. The same default Python with cryptography can perform prepare/apply/readback without Pillow. Tests generate PNG fixtures with the standard library and use system sips only for a JPEG fixture. No package installation or cross-interpreter sys.path modification is needed. Missing Swift/decoder, corrupt images or decode failures stop before writes. Fastlane 2.232.2 was independently verified to authenticate individual keys with `issuer_id:nil`, update both locale resource types, and read back 16/16 requested fields on a macOS draft. A private-key filename alone is not proof of its service/type or permissions.

## Four modes

First write a non-secret scope JSON: exact `app_id`, `bundle_id`, `platform` (e.g. `MAC_OS`), `version`, and nonempty unique `locales`. Resolve app identity by a read first; never guess IDs. API write helper accepts only one unambiguous version and app-info record in `PREPARE_FOR_SUBMISSION`.

```sh
python3 scripts/asc_manage.py read --scope scope.json --output before.json
python3 scripts/asc_manage.py prepare --manifest manifest.json --before before.json --output plan.json
# Inspect plan's exact before/after diff and asset list; apply only when authorized.
python3 scripts/asc_manage.py apply --plan plan.json --output receipt.json --authorized
python3 scripts/asc_manage.py readback --plan plan.json --output readback.json
```

`prepare` is offline and does not authenticate. `read`, `apply`, and `readback` authenticate. Mac reads include Asset Library placements by default. Use `read --metadata-only` for a metadata update without Asset Library access. `--authorized` is a mechanical guard, not a substitute for human authorization. Existing direct-update authorization is sufficient; do not ask again merely because the helper has a flag.

Manifest shape:

```json
{
  "scope": {"app_id":"<resolved ID>","bundle_id":"<verified bundle>","platform":"MAC_OS","version":"<draft version>","locales":["en-US"]},
  "locales": {"en-US":{"name":"Approved name","description":"Approved description","supportUrl":"https://example.com/support"}},
  "screenshots": []
}
```

Only provided fields change. Supported app-info fields: `name`, `subtitle`, `privacyPolicyUrl`. Version fields: `description`, `keywords`, `promotionalText`, `supportUrl`, `marketingUrl`, `whatsNew`. Omit `whatsNew` on first release unless Apple permits it. Prepare checks character/UTF-8 limits and HTTPS form; the agent must separately fetch and inspect each URL's actual content before including it. An HTTP 200 error page is insufficient. Match approved Library/source copy exactly; exclude notes/checklists from public text. A metadata change for a locale must leave both its app-info and version localizations present. If both are missing, supply fields for both. If one exists, supply the fields for the missing one.

Apply refuses stale drafts before writes, preserves unrelated fields, and records each successful operation. The plan's `expected_fields` includes every approved value, including fields that already matched during preparation. Apply writes only `changes`, then reads back all `expected_fields` and checks that requested metadata locales have both records. Regenerate older plans that lack `expected_fields`. ASC has no atomic compare-and-swap across these requests. Coordinate concurrent editors, retain the receipt after partial failure, and prepare a new diff from current state before continuing. Review state is checked separately from metadata; saved fields do not imply review submission.

## Screenshots

Manifest screenshot entries use `locale`, `display_type`, `path`, and `approved:true`. Paths resolve relative to the manifest. For a screenshot-only English update, use `"locales":{"en-US":{}}` for the existing version localization and provide the approved image in `screenshots`. A screenshot for a new version localization requires the corresponding metadata in the same plan. `approved:true` means the agent/user already visually checked actual product content, provenance, legibility and absence of private data. No synthetic product UI or resized diagnostic capture without inspection.

The metadata helper `asc_manage.py` accepts **Mac APP_DESKTOP only** (PNG/JPEG without alpha/transparency at 1280×800, 1440×900, 2560×1600 or 2880×1800) and maps it to Asset Library `APP_SCREENSHOT` / `MAC_PROFILE`. It checks Apple’s current group limits and image specifications before writing, checks the prepared SHA-256 before transfer, and commits `uploaded:true`. It stores the hash in the image's reference name to identify an upload on readback. The receipt retains image and placement IDs without signed upload URLs.

After processing, apply creates placements on the target version localization, appends in manifest order, and verifies the existing placement IDs and relative order. The final report checks the target locale, group, image identity, and actual placement order. If image processing outlasts apply, take a fresh screenshot-inclusive snapshot and prepare again. Matching uploaded images can be reused without uploading again. If placement or ordering fails after writing, inspect the saved IDs and current localization order before proceeding. Once placements exist, `readback` can verify the prepared order without writes. Keep visual inspection as a separate check.

## Header and Search Results

Follow [creative production and preview](asc-store-artwork.md) for the approved files. Use the official Asset Library and placement API first with an existing authorized key. Read the target version and its localizations, existing placements, and `GET /v1/appAssetLibraryRefData` for acceptable categories, image specifications, placement types and groups. For iOS stills see [mobile uploads](#mobile-screenshots-header-and-search-results). [Apple Asset Library](https://developer.apple.com/documentation/appstoreconnectapi/understanding-the-app-asset-library) · [Apple placement API](https://developer.apple.com/documentation/appstoreconnectapi/placing-assets-on-your-app-store-surfaces)

For an authorized draft change, reuse a matching library asset or upload and verify processing, then associate it with the approved placement on each target version localization. Read the localization's placements back to verify the asset identity, placement type and state. Check the Header and Search Results separately, including any approved Universal reuse. Preserve other placements and locales. Verify crop and legibility in ASC Preview as a separate step. If a specific operation lacks API support or an authorized API attempt fails after diagnosis, document the reason before using the ASC browser path. [Apple image API](https://developer.apple.com/documentation/appstoreconnectapi/uploading-and-managing-image-assets) · [Apple Header and Search Results workflow](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-your-app-store-assets)

## Fastlane localization regression

Fastlane 2.232.2's `post_app_info_localization` supplied the `appStoreVersion` relationship with `appStoreVersions` type for an `appInfoLocalizations` POST. Apple rejected unknown relationship/missing `appInfo`. Correct relationship: `appInfo → {type:appInfos,id:<appInfo ID>}`. Version localizations use `appStoreVersion → {type:appStoreVersions,id:<version ID>}`. The helper encodes and tests both; no installed SDK patch is needed.

## Apple correspondence vs customer reviews

App Review rejection/information messages are not public customer reviews, nor are review notes the correspondence thread. No public App Review correspondence API was verified for this workflow. Use the owner's signed-in ASC browser: Apps → unresolved issues → Resolve → Reply to App Review; inspect the actual thread, draft the response and attachments, then send only when the user explicitly authorizes that message. Complete login/2FA owner-side when needed. Never treat listing-update permission as permission to reply or submit. Read/prepare capability can proceed without sending. Installed Fastlane contains resolution-center models, but this does not prove a supported public endpoint or working individual-key reply route.

Customer reviews have separate documented API resources; do not use them to answer whether Apple sent a submission message. Agreements, Trader status and App Privacy declarations also remain separate supported browser workflows.

Sources: [Individual/team API keys](https://developer.apple.com/documentation/appstoreconnectapi/creating-api-keys-for-app-store-connect-api), [version localizations](https://developer.apple.com/documentation/appstoreconnectapi/app-store-version-localizations), [app info localization creation](https://developer.apple.com/documentation/appstoreconnectapi/post-v1-appinfolocalizations), [Asset Library](https://developer.apple.com/documentation/appstoreconnectapi/app-asset-library), [asset image upload](https://developer.apple.com/documentation/appstoreconnectapi/uploading-and-managing-image-assets), [screenshot specs](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications), [reply to App Review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/), [customer reviews](https://developer.apple.com/documentation/appstoreconnectapi/customer-reviews).

## Mobile screenshots, Header and Search Results

Use `scripts/asc_assets.py` after both localization records exist. This companion handles iOS stills. Use the Apple API directly for other supported targets and formats. The files below represent the complete desired order for each named slot, relative to the manifest. Include only applicable slots, repeating per locale. Use the same scope structure as metadata.

```json
{
  "scope":{"app_id":"123","bundle_id":"example.app","platform":"IOS","version":"1.0","locales":["en-US"]},
  "assets":[
    {"locale":"en-US","slot":"iphone","paths":["phone1.png","phone2.png"],"approved":true},
    {"locale":"en-US","slot":"iphone-medium","paths":["medium.png"],"approved":true},
    {"locale":"en-US","slot":"duo","paths":["inner.png","outer.png"],"approved":true},
    {"locale":"en-US","slot":"ipad","paths":["tablet.png"],"approved":true},
    {"locale":"en-US","slot":"header","paths":["header.png"],"approved":true},
    {"locale":"en-US","slot":"search","paths":["search.png"],"approved":true}
  ]
}
```

```sh
python3 scripts/asc_assets.py check --full-listing both --manifest assets.json --output check.jsonl
python3 scripts/asc_assets.py apply --full-listing both --manifest assets.json --authorized --output apply.jsonl
python3 scripts/asc_assets.py readback --full-listing both --manifest assets.json --output verified.jsonl
```

Check and readback are GET-only. Use fresh receipt paths. Keep reviewed source files immutable. For full artwork use --full-listing iphone, ipad or both according to the supported families. This editorial check requires both creative images in every locale plus the indicated families, including medium, large and both Duo sizes for iPhone. Compare the live Apple group list against the manifest and document any additional groups, scaling fallbacks and exceptions. For narrow or partially blocked work, omit this flag, verify independent slots and report missing coverage separately. Mark approved only after inspecting the final artwork and crops. Check resolves live device policies and separates creative images from video specifications. Apply revalidates before appending, reuses matching library assets and skips matching placement prefixes. It refuses replacement, removal, unrelated artwork in the same slot or ambiguous order. After interruption inspect the receipt and run a fresh check. Preserve prior assets. Omit an occupied unrelated slot from the manifest and continue independent slots. Only complete readback verifies the result.

When ASC creates a version localization during app-info creation, the metadata helper rereads before posting, fills only empty fields and stops on conflicts. For a later 409, read again and compare with the original snapshot before preparing outstanding changes.
