from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import unrealsdk
from mods_base import SliderOption, build_mod, get_pc, hook
from unrealsdk.hooks import Block, Type
from unrealsdk.unreal import BoundFunction, UObject, WrappedStruct

__version__ = "1.1.0"

UVHM_BALANCE = "MainGameRefs.Balance.BalanceMod_PT3"
LISTS = ("BalanceModifiers", "MapSpecificBalanceModifiers", "BalanceModifiersForPlayersWithOneLevelCapUpgrade",
         "BalanceModifiersForPlayersWithTwoLevelCapUpgrades")
COMBAT, QUESTS = "XPGainedFromCombatMultiplier", "XPGainedFromQuestsMultiplier"
REWARDS = ("Reward", "AlternativeReward")
CHECK_EVERY = 1.0
AUTHORITY = 3
SELFTEST = Path(__file__).with_name("selftest.flag")
SELFTEST_AFTER = 10.0

_next = [0.0]
_originals: dict[tuple[str, int, str], float] = {}
_mission_originals: dict[str, float] = {}
_missions_dirty = [True]
_granting = [False]
_inside = [False]
_test_factor: list[float | None] = [None]
_mission_sources: list[set[int] | None] = [None]
_said: set[str] = set()
_selftest: dict[str, Any] = {"spawned": None}


def _log(msg: str) -> None:
    unrealsdk.logging.info(f"[Even XP] {msg}")


def _log_once(msg: str) -> None:
    if msg not in _said:
        _said.add(msg)
        _log(msg)


def _changed(_option: Any = None, _value: Any = None) -> None:
    _next[0] = 0.0
    _missions_dirty[0] = True


xp_pct = SliderOption("XP %", 100, 25, 500, 5,
                      description="All XP (enemies and missions) in every mode. 100 = the game's normal amount. "
                                  "Missions show the XP you will really get. Ultimate Vault Hunter Mode's own XP cut "
                                  "is always removed.",
                      on_change=_changed)


def _setting() -> float:
    return xp_pct.value / 100.0


def _factor() -> float:
    return _test_factor[0] if _test_factor[0] is not None else _setting()


# --- Ultimate Vault Hunter Mode's XP cut -------------------------------------------------------

def _balance() -> UObject | None:
    try:
        return unrealsdk.find_object("BalanceModifierDefinition", UVHM_BALANCE)
    except ValueError:
        return None


def _rows(balance: UObject):
    for name in LISTS:
        try:
            entries = getattr(balance, name)
        except AttributeError:
            continue
        for index, entry in enumerate(entries):
            yield name, index, entry


def apply_uvhm() -> int:
    balance = _balance()
    if balance is None:
        return 0
    changed, before = 0, []
    for name, index, row in _rows(balance):
        for field in (COMBAT, QUESTS):
            try:
                now = float(getattr(row, field))
            except AttributeError:
                continue
            if abs(now - 1.0) > 1e-6:
                _originals[(name, index, field)] = now
                setattr(row, field, 1.0)
                changed += 1
                before.append(f"{field.removeprefix('XPGainedFrom').removesuffix('Multiplier')} {now:g}")
    if changed:
        _log(f"UVHM XP cut removed (was: {', '.join(before)})")
    return changed


def restore_uvhm() -> None:
    balance = _balance()
    if balance is None:
        return
    for name, index, row in _rows(balance):
        for field in (COMBAT, QUESTS):
            value = _originals.get((name, index, field))
            if value is not None:
                setattr(row, field, value)
    _originals.clear()


# --- Mission XP, written on the missions so the menus show it -----------------------------------

def _mission_rewards():
    for mission in unrealsdk.find_all("MissionDefinition", exact=False):
        if mission.Name.startswith("Default__"):
            continue
        for field in REWARDS:
            try:
                reward = getattr(mission, field)
                exp = reward.ExperienceRewardPercentage
            except AttributeError:
                continue
            yield f"{mission._path_name()}:{field}", exp


def apply_missions(factor: float) -> int:
    changed = 0
    for key, exp in _mission_rewards():
        now = float(exp.BaseValueScaleConstant)
        original = _mission_originals.setdefault(key, now)
        wanted = original * factor
        if abs(now - wanted) > 1e-6:
            exp.BaseValueScaleConstant = wanted
            changed += 1
    return changed


def restore_missions() -> None:
    for key, exp in _mission_rewards():
        original = _mission_originals.get(key)
        if original is not None:
            exp.BaseValueScaleConstant = original
    _mission_originals.clear()


# --- Everything else (enemies), scaled as it is earned --------------------------------------------

def _mission_source_values() -> set[int]:
    if _mission_sources[0] is None:
        found: set[int] = set()
        try:
            for member in unrealsdk.find_enum("EExperienceSource"):
                if "mission" in member.name.lower() or "quest" in member.name.lower():
                    found.add(int(member.value))
        except Exception as ex:
            _log_once(f"XP sources not read ({type(ex).__name__}: {ex}); missions are told apart by their reward call")
        _mission_sources[0] = found
    return _mission_sources[0]


@hook("WillowGame.WillowPlayerController:ServerGrantMissionRewards")
def _before_mission_rewards(_o: UObject, _a: WrappedStruct, _r: Any, _f: BoundFunction) -> None:
    _granting[0] = True


@hook("WillowGame.WillowPlayerController:ServerGrantMissionRewards", Type.POST_UNCONDITIONAL)
def _after_mission_rewards(_o: UObject, _a: WrappedStruct, _r: Any, _f: BoundFunction) -> None:
    _granting[0] = False


@hook("WillowGame.WillowPlayerController:ExpEarn")
def _on_xp(obj: UObject, args: WrappedStruct, _r: Any, func: BoundFunction) -> type[Block] | None:
    if _inside[0]:
        return None
    try:
        if obj != get_pc():
            return None
        if _granting[0] or int(args.Source) in _mission_source_values():
            return None
        factor, amount = _factor(), int(args.Exp)
        scaled = max(0, round(amount * factor))
        if _test_factor[0] is not None:
            _log(f"XP {amount} x{factor:g} = {scaled} (source {int(args.Source)})")
        if scaled == amount:
            return None
        _inside[0] = True
        try:
            func(scaled, args.Source, args.ExpType)
        finally:
            _inside[0] = False
        return Block
    except Exception as ex:
        _log_once(f"XP left as it was ({type(ex).__name__}: {ex})")
        return None


# --- Keeping it applied ------------------------------------------------------------------------

@hook("WillowGame.WillowPlayerController:WillowClientDisableLoadingMovie", Type.POST)
def _on_map_loaded(_o: UObject, _a: WrappedStruct, _r: Any, _f: BoundFunction) -> None:
    _changed()


def _self_test(pc: UObject) -> None:
    lines = [f"self-test: playthrough {int(pc.GetCurrentPlaythrough()) + 1}, "
             f"level {int(pc.PlayerReplicationInfo.ExpLevel)}, map {pc.WorldInfo.GetStreamingPersistentMapName()}"]
    balance = _balance()
    if balance is not None:
        lines.append("  UVHM rows: " + "; ".join(
            f"combat {float(getattr(row, COMBAT)):g} missions {float(getattr(row, QUESTS)):g}"
            for _n, _i, row in _rows(balance) if hasattr(row, COMBAT)))
    try:
        lines.append("  XP sources: " + ", ".join(f"{m.name}={int(m.value)}" for m in unrealsdk.find_enum("EExperienceSource"))
                     + f"; treated as missions: {sorted(_mission_source_values())}")
    except Exception as ex:
        lines.append(f"  XP sources: {type(ex).__name__}: {ex}")
    sample = next(iter(_mission_rewards()), None)
    if sample is not None:
        key, exp = sample
        lines.append(f"  {len(_mission_originals)} mission rewards tracked; {key}: scale {float(exp.BaseValueScaleConstant):g}"
                     f" (original {_mission_originals.get(key, float('nan')):g}, setting x{_setting():g})")
        original = _mission_originals.get(key)
        apply_missions(2.0)
        doubled = float(exp.BaseValueScaleConstant)
        apply_missions(_setting())
        back = float(exp.BaseValueScaleConstant)
        ok = original is not None and abs(doubled - original * 2) < 1e-6 and abs(back - original * _setting()) < 1e-6
        lines.append(f"  mission reward test: x2 -> {doubled:g}, back -> {back:g} -> {'PASS' if ok else 'FAIL'}")
    try:
        before = int(pc.GetExpPoints())
        _test_factor[0] = 2.0
        try:
            pc.ExpEarn(1, 0, 0)
        finally:
            _test_factor[0] = None
        gained = int(pc.GetExpPoints()) - before
        lines.append(f"  enemy XP test: 1 XP at x2 gave {gained} -> {'PASS' if gained == 2 else 'FAIL'}")
    except Exception as ex:
        lines.append(f"  enemy XP test: not run ({type(ex).__name__}: {ex})")
    for line in lines:
        _log(line)


@hook("WillowGame.WillowGameViewportClient:Tick", Type.POST)
def _on_tick(_o: UObject, _a: WrappedStruct, _r: Any, _f: BoundFunction) -> None:
    now = time.monotonic()
    if now < _next[0]:
        return
    _next[0] = now + CHECK_EVERY
    try:
        pc = get_pc()
        if pc is None or pc.Pawn is None or int(pc.Role) != AUTHORITY:
            return
        apply_uvhm()
        if _missions_dirty[0]:
            _missions_dirty[0] = False
            changed = apply_missions(_setting())
            if changed:
                _log(f"{changed} mission XP rewards set to x{_setting():g}")
        if SELFTEST.is_file():
            if _selftest["spawned"] is None:
                _selftest["spawned"] = now
            elif now - _selftest["spawned"] > SELFTEST_AFTER:
                quit_after = "quit" in SELFTEST.read_text(encoding="utf-8", errors="ignore")
                SELFTEST.unlink()
                _self_test(pc)
                _log("self-test done")
                if quit_after:
                    pc.ConsoleCommand("exit")
    except Exception as ex:
        _log_once(f"skipped ({type(ex).__name__}: {ex})")


def _on_disable() -> None:
    restore_uvhm()
    restore_missions()
    _log("XP back to the game's own numbers")


mod = build_mod(options=[xp_pct],
                hooks=[_on_tick, _on_xp, _on_map_loaded, _before_mission_rewards, _after_mission_rewards],
                on_enable=_changed, on_disable=_on_disable)
