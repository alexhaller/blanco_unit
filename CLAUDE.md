# CLAUDE.md — Blanco Unit

## Project overview

Home Assistant custom integration for Blanco water dispensers communicating over BLE (Bluetooth Low Energy, characteristic UUID `3b531d4d-ed58-4677-b2fa-1c72a86082cf`). Do not switch the transport — the protocol is BLE-only.

- GitHub: https://github.com/alexhaller/blanco_unit
- Project forked from: https://github.com/Nailik/blanco_unit

Key files:
- `custom_components/blanco_unit_ha/client.py` — `BlancoUnitBluetoothClient`; BLE request/response flow polls the characteristic with reads (it does not support notify)
- `custom_components/blanco_unit_ha/coordinator.py` — `BlancoUnitCoordinator`; poll interval: 1 minute
- `custom_components/blanco_unit_ha/config_flow.py` — required user inputs: MAC address, device name, PIN
- `custom_components/blanco_unit_ha/const.py` — `DOMAIN = "blanco_unit_ha"`
- Platforms: `sensor.py`, `binary_sensor.py`, `number.py`, `select.py`, `button.py`

## Development rules

This file is self-contained: everything that applies to this repository is stated here.

**Scope.** Change only what was asked for, and do not add comments to code you leave unchanged. Report anything else you notice instead of changing it.

**Checks.** Run them after every change and fix every finding before the change counts as done. Fix the cause; `# noqa`, `# type: ignore` and warning filters are the last resort.

```bash
ruff check .
ruff format --check .        # `ruff format .` fixes it
mypy custom_components/
pip-audit -r <file with the requirements from manifest.json>
pytest tests -q -p no:respx -o asyncio_mode=auto -o asyncio_default_fixture_loop_scope=function
```

- **Secret scan.** Before every push, run `betterleaks git . --redact --ignore-file .betterleaksignore` on the committed state (version as in `validate.yml`); push only if it finds nothing. Known harmless values are listed by fingerprint in `.betterleaksignore`. A real secret must be revoked: deleting it from the code is not enough. For a made-up value in a test, put `betterleaks:allow` in a comment on that line.
- `.github/workflows/validate.yml` is the reference for these commands and for the pinned `ruff` and `mypy` versions; bump those deliberately. Install `requirements.test.txt` next to the tools, so that mypy sees the real types.
- pytest needs `requirements.test.txt` and does not run on Windows (`fcntl`); there, CI is the place where tests are verified. `hassfest` and the HACS check run in CI only.
- **Requirements** in `manifest.json` stay empty as long as Home Assistant provides the libraries: a second pin can break the system. Add only a package that neither core nor a declared dependency installs.

**Commits and releases.** Commit messages follow Conventional Commits. Release Please prepares a release PR with the changelog and manifest version. Merge it after the required checks pass to publish its `v` tag and GitHub release. Versioning follows Conventional Commits: `feat` → minor, `fix` / `perf` / `revert` → patch, a breaking change → major; `docs`, `chore`, `refactor`, `style`, `test`, `build` and `ci` release nothing. Never edit `version` in `manifest.json` or `CHANGELOG.md` by hand.

**Home Assistant conventions.**

- Python 3.14+, minimum HA Core 2026.9.0 (`hacs.json`). Build schemas with `probatio`, never `voluptuous`: HA replaced it in 2026.9.
- No blocking I/O in async methods or at module top level; keep `"import_executor": true` in `manifest.json`.
- Per-entry state lives in `entry.runtime_data`, not in `hass.data[DOMAIN]` (exception: the BLE callback registered before `ConfigEntryNotReady`, which must outlive a failed setup). Change a config entry only through `hass.config_entries.async_update_entry()`.
- Platform entities read from the coordinator, and all device or API access goes through the client class. Declare `PARALLEL_UPDATES` in every platform module: `0` if it only reads, `1` if it writes.
- Entity unique IDs are stored in every user's registry: never change their format without a migration.
- Entity names and icons live in `strings.json` / `translations/*.json` and `icons.json` by `translation_key`, not in the code (exception: `_attr_name = None` for the entity that carries the device name).
- `strings.json` and `translations/en.json` must be identical; `translations/de.json` has the same keys.
- Services that change credentials or network settings, reset the device, send raw commands or write files are registered with `async_register_admin_service`. Never log tokens, PINs, passwords or raw config entry data.

## Project-specific notes

- **Domain**: `blanco_unit_ha` since v3 (`LEGACY_DOMAIN = "blanco_unit"` up to v2). It differs from `Nailik/blanco_unit`, which is in the HACS default catalog, so both can be installed; entries left under the old domain (including Nailik's) are only taken over after the user confirms it in the config flow (`migrate` step from the `choose` menu, or `migrate_confirm` on Bluetooth discovery of that unit's MAC); the new entry carries `CONF_LEGACY_ENTRY_ID` and `_async_adopt_legacy_entry` moves exactly that entry's devices and entities (entities first, then the device), then drops the key. Entity unique IDs are `<entry unique_id>_<key>` since v3.1 (`BlancoUnitBaseEntity.__init__`); `_async_migrate_unique_ids` rewrites older ones on setup. Keep the migration until no user can still be on v2; `requirements: []` — `bleak` and `bleak-retry-connector` are pinned by HA core and provided by the `bluetooth` dependency, so they are deliberately not listed
- **Random MAC support**: devices with randomized MAC are tracked by service UUID instead of address — `RANDOM_MAC_PLACEHOLDER` sentinel in config entry data signals this path
- **Entity icons** live in `icons.json` by `translation_key`, never as `icon=` or `_attr_icon` in the code; `tests/test_icons.py` fails otherwise. Without an entry the icon of the device class applies
- **Brand**: `custom_components/blanco_unit_ha/brand/icon.png` (256×256) + `brand/icon@2x.png` (512×512)
- **Release workflow** is `release.yaml`: after the release PR is merged it also zips the integration as `blanco_unit_ha.zip`, signs it with sigstore (needs `id-token: write`) and uploads it to the GitHub release
- **`.releaserc.json`** `prepareCmd` path: `custom_components/blanco_unit_ha/manifest.json`
