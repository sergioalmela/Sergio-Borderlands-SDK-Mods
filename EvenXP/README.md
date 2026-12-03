# Even XP (SDK v3)

Every playthrough of **The Pre-Sequel** levels at Normal Mode's pace.

Ultimate Vault Hunter Mode cuts the XP you get: enemies give x0.4 (x0.3 later on) and missions x0.6 (x0.5 later on)
on The Pre-Sequel's maps, and x0.66 on Borderlands 2's maps when [Pandora's Box](https://www.nexusmods.com/borderlandspresequel/mods/114)
is installed. True Vault Hunter Mode has no cut at all. This mod removes UVHM's cut, so all three modes give about
the same XP for an enemy or mission at your level, and adds one slider to make leveling faster or slower everywhere.

## Features

- ✅ **No UVHM XP cut**: enemies and missions give full XP in Ultimate Vault Hunter Mode
- ✅ **One XP % slider**: scales all XP (enemies and missions) in every mode, 25% to 500%
- ✅ **Works with Pandora's Box**: also on its Borderlands 2 maps, even though it rewrites UVHM's numbers on every map load
- ✅ **Nothing else changes**: enemy health, damage and loot stay as they are
- ✅ **Turning it off** puts the game's own UVHM numbers back

## Installation

1. Make sure you have [PythonSDK](https://bl-sdk.github.io/willow2-mod-db/) installed
2. Copy the `even_xp.sdkmod` file to your mods folder
3. Enable the mod in the SDK Mod Manager

## Configuration

- **XP %**: all XP in every mode. 100% = the game's normal amount (default). 150% levels 50% faster.
  Missions show the XP you will really get, in the mission log and when you accept and turn them in.

## How It Works

UVHM's XP cut lives in the `XPGainedFromCombatMultiplier` and `XPGainedFromQuestsMultiplier` fields of
`MainGameRefs.Balance.BalanceMod_PT3`, one row per game stage (50, 61, 73). The mod sets them to 1.0 and checks them
once a second, so it wins over mods that rewrite them when a map loads (Pandora's Box copies Borderlands 2's table in
on Pandora's maps).

The XP % slider is applied in two places. Mission XP is written on each mission's own reward
(`Reward` and `AlternativeReward` → `ExperienceRewardPercentage`), so the game's menus show the real amount. All other
XP (enemies) is scaled in `WillowPlayerController.ExpEarn`, which every XP gain goes through. Mission awards
(`EES_PlotMissionAward` and `EES_SideMissionAward`) are left alone there, so they are never scaled twice.

The base XP of an enemy is already almost the same in every mode (10 in Normal, 11 in TVHM and UVHM, from
`GD_Balance_Experience.Formulas.Init_EnemyExperience_PerPlaythrough`), so no other change is needed.

## Compatibility

- **The Pre-Sequel**: ✅ Tested in game (UVHM cut removed on Pre-Sequel and Borderlands 2 maps; mission rewards follow
  the slider; 1 enemy XP at x2 gives 2)
- **Pandora's Box**: ✅ Compatible
- **Exp Adjuster**: works alongside, but both scale XP, so leave one of them at its defaults
- **Borderlands 2**: not supported (its UVHM table has a different name)
- **SDK Version**: Requires PythonSDK v3+
- **Multiplayer**: Host only

## Building from Source

```
python build.py
```

creates `even_xp.sdkmod` in this folder.

## Changelog

### Version 1.1.0
- Missions show the XP you will really get: the XP % slider is now written on each mission's reward instead of being
  applied when the XP arrives
- Turning the mod off also restores the missions' own XP

### Version 1.0.0 (Initial Release)
- Removes Ultimate Vault Hunter Mode's XP cut from enemies and missions
- XP % slider for all modes
- Works with Pandora's Box's Borderlands 2 maps
