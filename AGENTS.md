# Agent instructions

## Scope and repository map

This repository contains the Python Home Assistant custom integration `ksenia_lares`.
Keep changes focused; preserve existing entity identities, stored configuration,
alarm behavior, and repository conventions.

- `custom_components/ksenia_lares/config_flow.py`: setup and options flows, panel
  configuration, and polling intervals.
- `__init__.py` in that directory: setup/unload, options reload listener, and
  config-entry migration.
- `base.py`: the panel HTTP/XML client and command methods.
- `coordinator.py`: scheduled refresh of zones, partitions, temperatures, outputs,
  and connection state.
- `alarm_control_panel.py` and `lares_alarm_control_panel_entity.py`: one alarm
  control panel per configured logical panel.
- `binary_sensor.py`, `sensor.py`, `switch.py`, `button.py`: Home Assistant platform
  setup and entity creation; the `lares_*.py` modules implement individual entities.
- `const.py`: integration keys, defaults, and panel status constants.
- `manifest.json`: integration metadata and runtime requirements; root `hacs.json`:
  HACS metadata.
- `.github/workflows/main.yml`: hassfest and HACS validation jobs. Pytest is
  configured in `pyproject.toml` and documented in `DEVELOPMENT.md`; it is not run
  by this workflow.
- `tests/`: pytest coverage using mocked panel responses; never use a real panel in
  automated tests.

## Architecture

The integration communicates with the panel's XML web interface using HTTP Basic
Auth. Setup defaults to HTTPS on port 443 (`use_https=True`); both scheme and port
are configurable. The panel's web interface must be enabled in its own settings.
The integration uses `local_polling`; it does not receive push updates.

- `LaresBase` (`base.py`) is the component that talks to the panel. Reads use
  `get(path)`, which returns a parsed `lxml` element or `None` on failure. Error
  cases are logged at warning/error levels as appropriate. Commands use
  `send_command()` and the `cmd/cmdOk.xml` endpoint; never log the full command URL
  or credentials/PINs.
- `LaresDataUpdateCoordinator` refreshes at the general `scan_interval` (default
  10 seconds), while zones, partitions, temperatures, and outputs have separate
  configurable intervals. Their values are held in the coordinator's `.data` and
  are shared by coordinator-backed entities. Connectivity is exposed by a
  diagnostic binary sensor.
- Platforms/entities currently include: a motion binary sensor for each used zone;
  a diagnostic connection binary sensor; an enum sensor for each partition with a
  description; indoor/outdoor temperature sensors; a bypass switch per used zone;
  an output switch per used output; enabled scenario buttons; a toggle button per
  configured logical alarm panel; and one alarm control panel per logical panel.
- Zone/partition/output status data and temperatures are refreshed on their
  configured schedules. Description lists (zones, partitions, scenarios, outputs)
  are cached by `LaresBase`; a panel reconfiguration generally requires reloading
  the config entry.

### Alarm panels, scenarios, and partitions

Each configured logical panel maps to partition names and scenario names:

- Arming/disarming sends the scenario configured for that panel/state. The scenario
  name is resolved against `scenario_descriptions()` and the corresponding
  zero-based index is passed to `activate_scenario()` (the panel command converts it
  to its one-based macro ID).
- The alarm panel reports `TRIGGERED`, `PENDING`, or `ARMING` if a configured
  partition has that status. It reports away/night armed when all mapped partitions
  for that state are armed (`ARMED` or `ARMED_IMMEDIATE`); if any configured
  partition is armed but the panel does not match away/night, the fallback is
  `ARMED_CUSTOM_BYPASS`. Otherwise it reports disarmed. Home/vacation/custom-bypass
  arm commands and alarm trigger are unsupported.
- Arming is rejected unless the coordinator is connected, the current panel is
  disarmed, and there are no zones with `ALARM` status.
- Each logical alarm panel has its own stored PIN. If configured, it is used for
  arm/disarm and Home Assistant does not prompt for a code; otherwise the code
  supplied by the HA alarm action is used. The initial setup's optional
  `automation_pin` is used by scenario buttons and as the PIN for zone/output
  switches; those switch entities fall back to the options PIN. Do not copy PINs
  into logs or documentation.
- The toggle button calls the corresponding Home Assistant alarm service, using
  its separately configurable toggle arm/disarm scenarios (which default to the
  normal away/disarm scenarios).

## Conventions and gotchas

- `get_model()` derives `16IP`, `48IP`, or `128IP` from the product name. Zone,
  partition, and output XML paths include that suffix; scenario paths do not.
- Entity unique IDs include the device identifier. Zone, partition, bypass, and
  output entities use their zero-based XML list index; scenario buttons use their
  zero-based scenario index; logical alarm/toggle buttons include a normalized
  panel name. Do not change established unique-ID formats without a deliberate
  entity migration plan.
- Zone bypass commands send `zoneId = idx + 1` because the panel is one-indexed.
  Scenario commands send `macroId = idx + 1`. Output commands use the zero-based
  output index.
- `NOT_USED` zones and outputs are not added as entities. Partitions are added when
  the corresponding description exists; a missing/empty description means no
  partition entity is created. Do not describe this as registry-disabled entities.
- The device identifier is the panel MAC (via `getmac`), or `host:port` when the
  MAC cannot be resolved.
- `ConfigFlow.VERSION` is 5. Migration in `async_migrate_entry` supplies legacy
  defaults, folds old single-panel settings into the multi-panel structure, and
  fills the per-panel toggle-scenario settings. Preserve configuration data and
  entity identities when changing migration behavior.
- Options changes use the existing config-entry update listener to reload the
  integration; do not add a duplicate reload mechanism.
- Manual hardware check: copy `custom_components/ksenia_lares/` into a Home
  Assistant `config/custom_components/`, restart, and add/configure the integration
  from the UI. Do not send arm, disarm, bypass, scenario, or output commands to a
  real panel unless explicitly authorized for that action.

## Default skill: Ponytail

Use **Ponytail full** by default for every coding, review, dependency and maintenance
task, unless the user explicitly disables it. Before starting, read the installed
`ponytail` skill. If unavailable, retrieve this reviewed upstream source:
[Ponytail SKILL.md](https://github.com/DietrichGebert/ponytail/blob/09c434ab73ca43761c5d8b0c5d341926c2fba710/skills/ponytail/SKILL.md).

Apply its smallest-complete-change approach: inspect affected callers and data,
reuse existing code and platform features, fix the root cause, and verify the result.
Keep error handling, validation and security intact. Do not add frameworks,
abstractions, dependencies or unrelated refactors for a small fix.
A trivial metadata change needs validation, not a new test framework.

If the skill cannot be loaded, explicitly report that limitation and follow the
principles above; do not claim the skill was executed. A missing optional tool must
not stop independently actionable work.

## Targeted community skills

Read only the skill relevant to the task, using an installed copy or the pinned
source below. Follow referenced files when needed. These are community guidance,
not official Home Assistant or HACS requirements.

| Task | Skill |
| --- | --- |
| HACS metadata, manifest and repository layout | [ha-hacs](https://github.com/L3DigitalNet/Claude-Code-Plugins/blob/e3ea15165f8f62c2195a6e3fc42d3794eb6f2cf0/plugins/home-assistant-dev/skills/ha-hacs/SKILL.md) |
| CI or an explicitly requested release/publication | [ha-hacs-publishing](https://github.com/L3DigitalNet/Claude-Code-Plugins/blob/e3ea15165f8f62c2195a6e3fc42d3794eb6f2cf0/plugins/home-assistant-dev/skills/ha-hacs-publishing/SKILL.md) |
| Home Assistant integration lifecycle, config/options flow or entities | [home-assistant-integration](https://github.com/denysdovhan/agents/blob/49965622f3b083d1620443e05a37968c7447570f/skills/home-assistant-integration/SKILL.md) |

Review date: 2026-10-18. Do not automatically install a whole plugin bundle or run
remote installer scripts. Revisit pins deliberately when updating these instructions.
Scope takes precedence over broad skill checklists: a targeted fix does not authorize
a whole-repository quality-scale migration or extra workflows.

Known caveats in the reviewed HACS skills: releases are described too broadly as
mandatory, and HACS validation is conflated with hassfest. Official HACS docs allow
default-branch distribution without releases; this repository runs the validators
as separate jobs. Do not copy those claims or scaffold examples uncritically.

Authoritative references:
- [HACS integration requirements](https://www.hacs.xyz/docs/publish/integration/)
- [HACS validation action](https://www.hacs.xyz/docs/publish/action/)
- [Home Assistant manifest](https://developers.home-assistant.io/docs/creating_integration_manifest/)
- [Home Assistant options flow](https://developers.home-assistant.io/docs/config_entries_options_flow_handler/)
- [Home Assistant source](https://github.com/home-assistant/core)

## Branch and PR workflow

1. Read current branch/PR state, changed files and relevant instructions first.
   With a checkout, inspect `git status` and preserve unrelated user changes.
2. For a requested update to an open PR, use its actual head repository and branch.
   For new work after a merge, create a fresh branch from current `main`;
   never keep committing to the merged branch.
3. Read files at the intended ref. For GitHub API updates, use the latest file blob
   SHA and write sequentially; do not overwrite concurrent changes.
4. Inspect both the diff and affected callers/lifecycle, not just the changed line.
   Distinguish regressions introduced by the PR from existing defects.
5. If an external fork rejects a write with 403, do not retry equivalent writes or
   work around access controls. For an authorized fix, create a companion branch/PR
   in this repository and explain why the original PR could not be edited.
6. Open/update a focused PR with problem, changes, compatibility impact and actual
   validation results. Do not merge, tag or publish unless the user requests it.

## Home Assistant compatibility

- Verify changed APIs against official docs and source for the relevant HA versions.
- `OptionsFlow.config_entry` is supplied by HA from 2024.12 onward. Do not assign it.
  Read it only after flow initialization, not inside `__init__`.
  A constructor argument may still be used directly to initialize a client.
- For options-flow changes, check existing defaults, submitted values, persistence
  and the existing reload listener. Avoid introducing duplicate reload mechanisms.
- Match `hacs.json.homeassistant` to the oldest version actually supported by the
  APIs and dependencies. An API introduction date alone is not a full compatibility
  test. Record any lower-bound runtime coverage that is missing.
- Do not alter entity unique IDs, configuration versions or migration behavior
  incidentally. Inspect consumers when changing stored option keys.

## Dependency fixes and validation

- Read the failing job log first. Fix the actual requirement conflict.
- For packages shared with HA, follow current hassfest guidance: use supported
  minimum versions (`>=`) rather than conflicting exact pins. The local
  `manifest.json` currently requires `lxml>=6.2.1` and `getmac>=0.9.6`; check
  current upstream requirements before changing them.
- Keep required dependencies declared. Check API compatibility and minimum Python/HA
  support; do not add upper bounds or broad upgrades without evidence.
- Preserve valid JSON, manifest domain, integration version and HACS metadata.
  Bump release versions only as part of requested release work.
- Use existing tests/scripts if present. For non-trivial behavior changes, add
  focused regression coverage using mocked panel responses. See
  `DEVELOPMENT.md` and `tests/` for the local pytest setup. Run the relevant tests
  when requested or needed to validate a change; never use a real panel in
  automated tests.
- The current `.github/workflows/main.yml` runs hassfest and HACS validation; do not
  claim pytest jobs are in CI unless the workflow is changed. After pushing, inspect
  the latest PR head's actual checks and logs. A previous green run does not validate
  a newer commit.
- Do not disable checks to obtain green CI. Moving upstream validators can expose
  existing issues; identify them explicitly.
- CI validates packaging/metadata, not physical-panel behavior. Never present a
  contributor's hardware test as your own. Do not send alarm, disarm, bypass,
  scenario, or output commands to a real panel without explicit authorization.
- Never log or commit credentials, PINs or command URLs containing PINs.

## Completion

Report the PR link, concrete changes, exact checks and remaining limitations.
Keep user-facing replies concise and in the user's language. State whether work was
only reviewed, committed, validated or merged; do not blur those states.
