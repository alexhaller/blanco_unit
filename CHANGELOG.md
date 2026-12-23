## [4.1.0](https://github.com/alexhaller/blanco_unit/compare/v4.0.0...v4.1.0) (2026-12-23)

### Features

* add a German translation ([#12](https://github.com/alexhaller/blanco_unit/issues/12)) ([a3b7eee](https://github.com/alexhaller/blanco_unit/commit/a3b7eeea537eadcb66c2c80598be76e57a2b58ba))

## [4.0.0](https://github.com/alexhaller/blanco_unit/compare/v3.1.2...v4.0.0) (2026-12-20)

### ⚠ BREAKING CHANGES

* the entity IDs of the cooling and heating temperature change from select.<name> to number.<name>. Automations, scripts, scenes and dashboards that use the selects or select.select_option on them must use the number entities and number.set_value. The history of the selects stays under their old entity IDs.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

### Bug Fixes

* identify the device by the entry's unique ID, not the unit's address ([d3cdf48](https://github.com/alexhaller/blanco_unit/commit/d3cdf483ea6212921078bb17c95cf0de60e3b721))
* reject an answer that carries another request's id ([f01a03a](https://github.com/alexhaller/blanco_unit/commit/f01a03a697116707a41d64b7d27fc9e7333c6a1c))

### Code Refactoring

* make the cooling and heating temperature number entities ([3e9e7a5](https://github.com/alexhaller/blanco_unit/commit/3e9e7a5fe3b24ac49688fa51c861041dcb835c66))

## [3.1.2](https://github.com/alexhaller/blanco_unit/compare/v3.1.1...v3.1.2) (2026-12-20)

### Bug Fixes

* clean up after failed setups and report rejected PIN changes ([f9478c0](https://github.com/alexhaller/blanco_unit/commit/f9478c0ef8c763813439c32ddeadcb009632723f))
* describe scan_protocol_parameters and the dispense amount in the service UI ([a63ea6d](https://github.com/alexhaller/blanco_unit/commit/a63ea6d81a988449146f94636d62ade41e574f3e))
* discover each unit with a fixed address on its own ([d0234a8](https://github.com/alexhaller/blanco_unit/commit/d0234a8cc312ef911d39bd0692be02cc878ec886))
* let a rejected PIN through the protocol test and redact its log ([27b8b9c](https://github.com/alexhaller/blanco_unit/commit/27b8b9c150ee79ca9b02ffae45794bec50ccc010))
* reauthenticate and reconfigure units with a changing MAC address ([9596aac](https://github.com/alexhaller/blanco_unit/commit/9596aacf08472e57cf64bf973974c7885f421c4d))
* redact what identifies the unit and its network in diagnostics ([06aa074](https://github.com/alexhaller/blanco_unit/commit/06aa07462689f73dd9774e9dcaabd97b9de34695))
* report a response chunk without header as malformed ([9e57375](https://github.com/alexhaller/blanco_unit/commit/9e57375a7a9d2f8a4b367923a9c42c72d4918d87))
* report rejected commands and failed requests as device errors ([1b70655](https://github.com/alexhaller/blanco_unit/commit/1b706554458dfc58708bfc8bbdc040aefe2134d5))
* resolve a service call to the loaded entry of this integration ([c437572](https://github.com/alexhaller/blanco_unit/commit/c437572ce544bcec944e282baa63f9b91046bda5))
* send one BLE request at a time ([36acc04](https://github.com/alexhaller/blanco_unit/commit/36acc04823776923ca2e0830a3bd4c36de4aecd0))

## [3.1.1](https://github.com/alexhaller/blanco_unit/compare/v3.1.0...v3.1.1) (2026-11-26)

### Bug Fixes

* ship the brand icon at the sizes hassfest accepts ([5cac34f](https://github.com/alexhaller/blanco_unit/commit/5cac34fc2fb469f14d53d30948834863fd1e2d3f))

## [3.1.0](https://github.com/alexhaller/blanco_unit/compare/v3.0.1...v3.1.0) (2026-11-24)

### Features

* ask before taking over an old entry, give each unit its own unique IDs ([#6](https://github.com/alexhaller/blanco_unit/issues/6)) ([f890169](https://github.com/alexhaller/blanco_unit/commit/f8901692829ef7a818c57db08dc3d35926654401))

## [3.0.1](https://github.com/alexhaller/blanco_unit/compare/v3.0.0...v3.0.1) (2026-11-23)

### Bug Fixes

* take over the old entry when the integration is added ([#5](https://github.com/alexhaller/blanco_unit/issues/5)) ([4441cdf](https://github.com/alexhaller/blanco_unit/commit/4441cdf3d2d2305556889b278123ac340fb426fc))

## [3.0.0](https://github.com/alexhaller/blanco_unit/compare/v2.0.4...v3.0.0) (2026-11-23)

### ⚠ BREAKING CHANGES

* the domain is now blanco_unit_ha. Remove the folder
custom_components/blanco_unit before installing v3, and change service
calls from blanco_unit.* to blanco_unit_ha.*.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

### Features

* move to the domain blanco_unit_ha and migrate old entries ([1970731](https://github.com/alexhaller/blanco_unit/commit/1970731ea3ea76366671fe8c017df2d426014ba5)), closes [hacs/default#13647](https://github.com/hacs/default/issues/13647)

## [2.0.4](https://github.com/alexhaller/blanco_unit/compare/v2.0.3...v2.0.4) (2026-11-09)

### Bug Fixes

* use unpredictable request ids and type-check the whole integration ([#3](https://github.com/alexhaller/blanco_unit/issues/3)) ([e92a0ce](https://github.com/alexhaller/blanco_unit/commit/e92a0ce56dac7ecbadc2dce19e6c4d413111dfb0))

## [2.0.3](https://github.com/alexhaller/blanco_unit/compare/v2.0.2...v2.0.3) (2026-11-09)

### Bug Fixes

* keep secrets out of logs, restrict device-changing services to admins ([#2](https://github.com/alexhaller/blanco_unit/issues/2)) ([dfe4361](https://github.com/alexhaller/blanco_unit/commit/dfe4361c8c9b2e168c329bd318d514979015f2c7)), closes [hacs/default#13647](https://github.com/hacs/default/issues/13647)

## [2.0.2](https://github.com/alexhaller/blanco_unit/compare/v2.0.1...v2.0.2) (2026-11-09)

### Bug Fixes

* harden the BLE connection against leaks and stuck GATT operations ([ef3c1fa](https://github.com/alexhaller/blanco_unit/commit/ef3c1fa8c615ba7de199222e91f143191872d7f0)), closes [#24](https://github.com/alexhaller/blanco_unit/issues/24) [#25](https://github.com/alexhaller/blanco_unit/issues/25) [#27](https://github.com/alexhaller/blanco_unit/issues/27)
* point the documentation and issue links at this repository ([d423f16](https://github.com/alexhaller/blanco_unit/commit/d423f16a9d2fa40e5647d854a6d3e4afec487476)), closes [hacs/default#13647](https://github.com/hacs/default/issues/13647)
* stop reporting the filter and CO2 capacity as a battery ([5311f42](https://github.com/alexhaller/blanco_unit/commit/5311f425617c2c21cc30bd72d621723f3c29a78c))

## [2.0.1](https://github.com/alexhaller/blanco_unit/compare/v2.0.0...v2.0.1) (2026-11-07)

### Bug Fixes

* give exception translations their domain so errors are not empty ([bdfaee9](https://github.com/alexhaller/blanco_unit/commit/bdfaee90746c9fe87ff1a34f197e31336cfb1289))

## [2.0.0](https://github.com/alexhaller/blanco_unit/compare/v1.2.11...v2.0.0) (2026-10-09)

### ⚠ BREAKING CHANGES

* requires Home Assistant 2026.9.0 or later.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>

### Features

* build schemas with probatio and require Home Assistant 2026.9 ([4ee4843](https://github.com/alexhaller/blanco_unit/commit/4ee484313b409a62d028a520ae80927442aa8da6))

## [1.2.11](https://github.com/alexhaller/blanco_unit/compare/v1.2.10...v1.2.11) (2026-08-22)

### Bug Fixes

* retry writes the device rejects as momentarily busy ([1192de5](https://github.com/alexhaller/blanco_unit/commit/1192de54d87da4563336aa2c41204735b9111853))

## [1.2.10](https://github.com/alexhaller/blanco_unit/compare/v1.2.9...v1.2.10) (2026-08-22)

### Bug Fixes

* read the MTU BlueZ publishes when acquiring it cannot work ([f92acdf](https://github.com/alexhaller/blanco_unit/commit/f92acdfd0a924289ec5d08cd6ae07edf26f4f6d3))

## [1.2.9](https://github.com/alexhaller/blanco_unit/compare/v1.2.8...v1.2.9) (2026-08-22)

### Bug Fixes

* match the homeassistant test pin to what phcc requires ([5f6a251](https://github.com/alexhaller/blanco_unit/commit/5f6a2511a184b09bf3393cb7f2eca22f12568aac))

## [1.2.8](https://github.com/alexhaller/blanco_unit/compare/v1.2.7...v1.2.8) (2026-08-07)

### Bug Fixes

* acquire the ATT MTU before reading it, and report why it failed ([26e1fbf](https://github.com/alexhaller/blanco_unit/commit/26e1fbf65ade3a4af883b7c7bb1b3a5e90dbb8e7))

## [1.2.7](https://github.com/alexhaller/blanco_unit/compare/v1.2.6...v1.2.7) (2026-08-07)

## [1.2.6](https://github.com/alexhaller/blanco_unit/compare/v1.2.5...v1.2.6) (2026-08-07)

## [1.2.5](https://github.com/alexhaller/blanco_unit/compare/v1.2.4...v1.2.5) (2026-08-06)

## [1.2.4](https://github.com/alexhaller/blanco_unit/compare/v1.2.3...v1.2.4) (2026-05-24)

### Bug Fixes

* ensure GATT service discovery completes before characteristic reads ([a614e76](https://github.com/alexhaller/blanco_unit/commit/a614e76c41de35f9531144429b436e7812dd06ea))

## [1.2.3](https://github.com/alexhaller/blanco_unit/compare/v1.2.2...v1.2.3) (2026-05-24)

### Bug Fixes

* explicitly trigger BlueZ ATT MTU negotiation ([2b0e4da](https://github.com/alexhaller/blanco_unit/commit/2b0e4dac987b6150be09314f91f2ce1cd8225733))

## [1.2.2](https://github.com/alexhaller/blanco_unit/compare/v1.2.1...v1.2.2) (2026-05-24)

### Bug Fixes

* map BleakNotFoundError and other bleak errors to clearer messages ([25c1ea6](https://github.com/alexhaller/blanco_unit/commit/25c1ea6cf80ea69889caf0b8f3016d07e91c609c))

## [1.2.1](https://github.com/alexhaller/blanco_unit/compare/v1.2.0...v1.2.1) (2026-05-24)

### Bug Fixes

* size protocol chunks to negotiated ATT MTU ([7839da4](https://github.com/alexhaller/blanco_unit/commit/7839da45b87d46154c6cb6c504da0f0a3d10f81d))

## [1.2.0](https://github.com/alexhaller/blanco_unit/compare/v1.1.3...v1.2.0) (2026-05-23)

### Features

* harden BLE error handling with detailed diagnostics ([03df58b](https://github.com/alexhaller/blanco_unit/commit/03df58b20a608afcab4217dcb224000d4190a97d))

## [1.1.3](https://github.com/alexhaller/blanco_unit/compare/v1.1.2...v1.1.3) (2026-05-23)

### Bug Fixes

* add delays in read_gatt_char polling loop ([4b65cfb](https://github.com/alexhaller/blanco_unit/commit/4b65cfb85376abab14dda35dca387b43922e2a76))

## [1.1.2](https://github.com/alexhaller/blanco_unit/compare/v1.1.1...v1.1.2) (2026-05-23)

### Bug Fixes

* revert to read_gatt_char polling — characteristic does not support NOTIFY ([b72af28](https://github.com/alexhaller/blanco_unit/commit/b72af28199499cdebde24d39075149f7a265ad7e))

## [1.1.1](https://github.com/alexhaller/blanco_unit/compare/v1.1.0...v1.1.1) (2026-05-23)

### Bug Fixes

* remove pair=True from BLE establish_connection ([010f101](https://github.com/alexhaller/blanco_unit/commit/010f1016bb289a636717290068d33d354cfc6ea3))

## [1.1.0](https://github.com/alexhaller/blanco_unit/compare/v1.0.0...v1.1.0) (2026-05-23)

### Features

* add brand icon for HACS validation ([1c4e708](https://github.com/alexhaller/blanco_unit/commit/1c4e7083f041160aa1fd34cce71887ccdb897e22))

## 1.0.0 (2026-05-23)

### Features

* Add full CHOICE.All device support ([0fd4f2d](https://github.com/alexhaller/blanco_unit/commit/0fd4f2d76ecfb5763d17119d7116e688448f9e3e)), closes [#6](https://github.com/alexhaller/blanco_unit/issues/6)
* Add heater/compressor binary sensors from status bitmask ([a9011b6](https://github.com/alexhaller/blanco_unit/commit/a9011b6ab4ebc2af30439c205cfa63358f76d224))

### Bug Fixes

* add CONFIG_SCHEMA and remove deleted UP038 ruff rule ([6849329](https://github.com/alexhaller/blanco_unit/commit/68493298c21a6b5b0daee20be1bab0a5ed9c5ac8))
* add pair=True to BLE establish_connection calls ([a48b26f](https://github.com/alexhaller/blanco_unit/commit/a48b26fe458edf7ce69b6b2b5ae8daa870ccb6c6))
* Rename cooling_temp to Compressor Temperature ([5f7762d](https://github.com/alexhaller/blanco_unit/commit/5f7762db6539a33ce1476b8e1dba0d79cd015d9b))
* use BLE notifications for response flow ([f252e35](https://github.com/alexhaller/blanco_unit/commit/f252e3574fd43d2933670a16330c262290e3d8e1))
