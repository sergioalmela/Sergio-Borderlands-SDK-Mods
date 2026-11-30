from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import unrealsdk
from mods_base import SliderOption, build_mod, get_pc, hook
from unrealsdk.hooks import Block, Type
from unrealsdk.unreal import BoundFunction, UObject, WrappedStruct

__version__ = "1.0.0"

UVHM_BALANCE = "MainGameRefs.Balance.BalanceMod_PT3"
LISTS = ("BalanceModifiers", "MapSpecificBalanceModifiers", "BalanceModifiersForPlayersWithOneLevelCapUpgrade",
         "BalanceModifiersForPlayersWithTwoLevelCapUpgrades")
COMBAT, QUESTS = "XPGainedFromCombatMultiplier", "XPGainedFromQuestsMultiplier"
CHECK_EVERY = 1.0
SELFTEST = Path(__file__).with_name("selftest.flag")
SELFTEST_AFTER = 10.0

_next = [0.0]
_originals: dict[tuple[str, int, str], float] = {}
_said: set[str] = set()
_selftest: dict[str, Any] = {"spawned": None}


def _log(msg: str) -> None:
    unrealsdk.logging.info(f"[Even XP] {msg}")


def _log_once(msg: str) -> None:
    if msg not in _said:
        _said.add(msg)
        _log(msg)


def _changed(_option: Any, _value: Any) -> None:
    _next[0] = 0.0


xp_pct = SliderOption("XP %", 100, 25, 500, 5,
                      description="All XP (enemies and missions) in every mode. 100 = the game's normal amount; "
                                  "Ultimate Vault Hunter Mode's own XP cut is always removed.")
_inside = [False]
_test_factor: list[float | None] = [None]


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


def _wanted() -> dict[str, float]:
    return {COMBAT: 1.0, QUESTS: 1.0}


def _factor() -> float:
    return _test_factor[0] if _test_factor[0] is not None else xp_pct.value / 100.0


def apply() -> int:
    balance = _balance()
    if balance is None:
        return 0
    wanted, changed, before = _wanted(), 0, []
    for name, index, row in _rows(balance):
        for field, value in wanted.items():
            try:
                now = float(getattr(row, field))
            except AttributeError:
                continue
            if abs(now - value) > 1e-6:
                _originals[(name, index, field)] = now
                setattr(row, field, value)
                changed += 1
                before.append(f"{name}[{index}].{field.removeprefix('XPGainedFrom').removesuffix('Multiplier')} "
                              f"{now:g}")
    if changed:
        _log(f"UVHM XP set to enemies x{wanted[COMBAT]:g}, missions x{wanted[QUESTS]:g} (was: {', '.join(before)})")
    return changed


def restore() -> None:
    balance = _balance()
    if balance is None:
        return
    for name, index, row in _rows(balance):
        for field in (COMBAT, QUESTS):
            value = _originals.get((name, index, field))
            if value is not None:
                setattr(row, field, value)
    _originals.clear()
    _log("UVHM XP back to the game's own numbers")


def _self_test(pc: UObject) -> None:
    lines = [f"self-test: playthrough {int(pc.GetCurrentPlaythrough())}, "
             f"level {int(pc.PlayerReplicationInfo.ExpLevel)}, "
             f"map {pc.WorldInfo.GetStreamingPersistentMapName()}"]
    for bm in unrealsdk.find_all("BalanceModifierDefinition", exact=False):
        parts = []
        for name, index, row in _rows(bm):
            try:
                parts.append(f"{name}[{index}] lvl {getattr(row, 'MinEffectiveLevel', '?')}: "
                             f"combat {float(getattr(row, COMBAT)):g}, missions {float(getattr(row, QUESTS)):g}")
            except AttributeError:
                parts.append(f"{name}[{index}]: no XP fields")
        lines.append(f"  {bm._path_name()}: " + ("; ".join(parts) or "no rows"))
    try:
        exp = unrealsdk.find_object("AttributeInitializationDefinition",
                                    "GD_Balance_Experience.Formulas.Init_EnemyExperience_PerPlaythrough")
        ci = exp.ConditionalInitialization
        rates = [f"playthrough {float(c.Expressions[0].ConstantOperand2):g} -> {float(c.BaseValueIfTrue.BaseValueConstant):g}"
                 for c in ci.ConditionalExpressionList]
        lines.append(f"  enemy XP base per playthrough: {', '.join(rates)}; "
                     f"otherwise {float(ci.DefaultBaseValue.BaseValueConstant):g}")
    except Exception as ex:
        lines.append(f"  enemy XP base: not read ({type(ex).__name__}: {ex})")
    for path in ("WillowGame.WillowPlayerController:ExpEarn", "WillowGame.WillowPlayerController:ClientExpEarn"):
        try:
            func = unrealsdk.find_object("Function", path)
            names = [str(p.Name) for p in func._properties()]
            lines.append(f"  {path}({', '.join(names)})")
        except Exception as ex:
            lines.append(f"  {path}: {type(ex).__name__}: {ex}")
    try:
        before = int(pc.GetExpPoints())
        _test_factor[0] = 2.0
        try:
            pc.ExpEarn(1, 0, 0)
        finally:
            _test_factor[0] = None
        gained = int(pc.GetExpPoints()) - before
        lines.append(f"  XP scaling test: 1 XP at x2 gave {gained} -> {'PASS' if gained == 2 else 'FAIL'}")
    except Exception as ex:
        lines.append(f"  XP scaling test: not run ({type(ex).__name__}: {ex})")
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
        if pc is None or pc.Pawn is None or int(pc.Role) != 3:
            return
        apply()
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


@hook("WillowGame.WillowPlayerController:ExpEarn")
def _on_xp(obj: UObject, args: WrappedStruct, _r: Any, func: BoundFunction) -> type[Block] | None:
    if _inside[0]:
        return None
    try:
        if obj != get_pc():
            return None
        factor, amount = _factor(), int(args.Exp)
        scaled = max(0, round(amount * factor))
        if _test_factor[0] is not None:
            _log(f"XP {amount} x{factor:g} = {scaled}")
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


mod = build_mod(options=[xp_pct], hooks=[_on_tick, _on_xp], on_enable=lambda: _changed(None, None),
                on_disable=restore)
