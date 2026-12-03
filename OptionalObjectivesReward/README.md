# Optional Objectives Rewards Mod (SDK v3)

Automatically rewards **ALL** optional objectives in Borderlands 2 and The Pre-Sequel.

![Screenshot](screenshots/screenshot.jpg)

## Features

- ✅ **Automatic Detection**: Finds and rewards every optional objective in the game
- ✅ **Playthrough Scaling**: Different rewards for Normal/TVHM/UVHM
- ✅ **Works for both BL2 and TPS**: Auto-detects which game you're playing
- ✅ **Configurable via Mod Menu**: Easy in-game sliders to adjust rewards

## Installation

1. Make sure you have [PythonSDK](https://bl-sdk.github.io/willow2-mod-db/) installed
2. Copy the `optional_objectives_reward.sdkmod` file to your mods folder
3. Enable the mod in the SDK Mod Manager

## Configuration

Open the mod options in-game to configure:

- **Normal Mode Reward**: Percentage for Normal mode (default: 50%, up to 1000%)
- **TVHM Reward**: Percentage for TVHM (default: 100%, up to 1000%)
- **UVHM Reward**: Percentage for UVHM (default: 200%, up to 1000%)

## How It Works

The mod scans all mission definitions in the game and identifies objectives with the `OptionalObjectiveOptionalInfo` property. These are the optional objectives (marked with a different icon in-game). It then applies your configured rewards automatically based on the current playthrough.

## Compatibility

- **Borderlands 2**: ✅ Fully compatible
- **The Pre-Sequel**: ✅ Fully compatible
- **SDK Version**: Requires PythonSDK v3+
- **Multiplayer**: Host only (host needs the mod enabled)

## Building from Source

If you want to build the .sdkmod file yourself:

1. Clone the repository
2. Run the SDK build tools
3. The .sdkmod file will be generated

## Changelog

### Version 1.3.1
- Default rewards back to 50% / 100% / 200% (Normal / TVHM / UVHM); the sliders still go up to 1000%

### Version 1.3
- Fix optional objectives giving no cash: the cash reward is now the mission's own cash reward times the slider
- Disabling the mod now restores the game's original optional rewards instead of setting them all to 0

### Version 1.2
- Sliders now go up to 1000% in steps of 50
- All playthroughs default to 500%

### Version 1.1
- Fix rewards not being applied in The Pre-Sequel (optional objective rewards live in `OptionalInfo`)

### Version 1.0 (Initial Release)
- Automatic detection of all optional objectives
- Playthrough-based scaling (Normal/TVHM/UVHM)
- In-game configuration via sliders
- Support for both BL2 and TPS
