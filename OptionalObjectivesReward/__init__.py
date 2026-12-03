"""
Optional Objectives Reward Mod for SDK v3
Automatically rewards ALL optional objectives in Borderlands 2 and The Pre-Sequel
Rewards scale with playthrough difficulty (Normal/TVHM/UVHM)
"""

from collections.abc import Iterator
from typing import Any

import unrealsdk
from mods_base import Game, SliderOption, build_mod, hook, get_pc
from unrealsdk import logging
from unrealsdk.hooks import Type
from unrealsdk.unreal import UObject, WrappedStruct, BoundFunction

__version__: str = "1.3.0"
__version_info__: tuple[int, ...] = (1, 3, 0)

# AttributeInitializationData fields; the game resolves them as
# (BaseValueConstant + BaseValueAttribute + InitializationDefinition) * BaseValueScaleConstant
REWARD_FIELDS = ("BaseValueConstant", "BaseValueAttribute", "InitializationDefinition", "BaseValueScaleConstant")

# The game's own rewards for each optional objective, saved before the mod first changes them,
# so disabling the mod can put them back. Keyed by the reward object's path name.
original_rewards: dict[str, dict[str, tuple]] = {}


def on_slider_change(option: SliderOption, new_value: int) -> None:
    """Called when any slider value changes - reapply rewards."""
    if not option.mod or not option.mod.is_enabled:
        return
    logging.info(f"[Optional Objectives] Slider '{option.identifier}' changed to {new_value}, reapplying rewards...")
    apply_rewards()


# Configuration options
normal_slider = SliderOption(
    identifier="Normal Mode Reward",
    value=500,
    min_value=0,
    max_value=1000,
    step=50,
    is_hidden=False,
    description="Reward percentage for Normal mode (500 = 500% of base reward)",
    on_change=on_slider_change,
)

tvhm_slider = SliderOption(
    identifier="TVHM Reward",
    value=500,
    min_value=0,
    max_value=1000,
    step=50,
    is_hidden=False,
    description="Reward percentage for TVHM (500 = 500% of base reward)",
    on_change=on_slider_change,
)

uvhm_slider = SliderOption(
    identifier="UVHM Reward",
    value=500,
    min_value=0,
    max_value=1000,
    step=50,
    is_hidden=False,
    description="Reward percentage for UVHM (500 = 500% of base reward)",
    on_change=on_slider_change,
)


def get_playthrough() -> int:
    """
    Get current playthrough number.

    Returns:
        0 for Normal, 1 for TVHM, 2 for UVHM
    """
    try:
        pc = get_pc()
        if pc is not None:
            return pc.GetCurrentPlaythrough()
    except Exception:
        pass
    return 0


def read_reward(reward: WrappedStruct) -> tuple:
    return tuple(getattr(reward, field) for field in REWARD_FIELDS)


def write_reward(reward: WrappedStruct, values: tuple) -> None:
    for field, value in zip(REWARD_FIELDS, values):
        setattr(reward, field, value)


def optional_rewards() -> Iterator[tuple[UObject, UObject]]:
    """Yield (mission, rewards object) for every optional objective in the game."""
    for mission in list(unrealsdk.find_all("MissionDefinition")):
        if not mission:
            continue

        try:
            # Access ObjectiveDefs, not Objectives
            if hasattr(mission, "ObjectiveDefs") and mission.ObjectiveDefs:
                for objective in mission.ObjectiveDefs:
                    if not objective:
                        continue

                    # BL2 flags optional objectives with bObjectiveIsOptional and keeps the rewards on the
                    # objective; TPS gives optional objectives an OptionalInfo object holding the rewards
                    if hasattr(objective, "OptionalInfo"):
                        rewards = objective.OptionalInfo
                    elif hasattr(objective, "bObjectiveIsOptional") and objective.bObjectiveIsOptional:
                        rewards = objective
                    else:
                        rewards = None

                    if rewards:
                        yield mission, rewards
        except Exception as e:
            logging.error(f"[Optional Objectives] Error processing mission: {e}")
            continue


def set_objective_rewards(cash_scale: float, xp_scale: float) -> None:
    """
    Set rewards for all optional objectives.

    Args:
        cash_scale: Cash reward multiplier, applied to the mission's own cash reward
        xp_scale: XP reward percentage value
    """
    count = 0

    for mission, rewards in optional_rewards():
        try:
            saved = original_rewards.setdefault(rewards._path_name(), {})

            # Cash: the mission's own cash reward times the slider. Copying the whole reward keeps
            # its cash tier, so the slider has something to multiply.
            if hasattr(rewards, "OptionalCreditRewardMultiplier") and hasattr(mission, "Reward"):
                saved.setdefault("cash", read_reward(rewards.OptionalCreditRewardMultiplier))
                constant, attribute, init, scale = read_reward(mission.Reward.CreditRewardMultiplier)
                write_reward(rewards.OptionalCreditRewardMultiplier, (constant, attribute, init, scale * cash_scale))

            # Set XP reward with proper scaling (percentage of base mission XP)
            if hasattr(rewards, "OptionalExperienceRewardPercentage"):
                saved.setdefault("xp", read_reward(rewards.OptionalExperienceRewardPercentage))
                write_reward(rewards.OptionalExperienceRewardPercentage, (xp_scale / 2000.0, None, None, 1.0))

            count += 1
        except Exception as e:
            logging.error(f"[Optional Objectives] Error setting rewards: {e}")
            continue

    logging.info(f"[Optional Objectives] Modified {count} optional objectives")


def restore_objective_rewards() -> None:
    """Put back the game's own rewards on every optional objective the mod changed."""
    count = 0

    for _mission, rewards in optional_rewards():
        try:
            saved = original_rewards.get(rewards._path_name())
            if not saved:
                continue
            if "cash" in saved:
                write_reward(rewards.OptionalCreditRewardMultiplier, saved["cash"])
            if "xp" in saved:
                write_reward(rewards.OptionalExperienceRewardPercentage, saved["xp"])
            count += 1
        except Exception as e:
            logging.error(f"[Optional Objectives] Error restoring rewards: {e}")
            continue

    original_rewards.clear()
    logging.info(f"[Optional Objectives] Restored the game's rewards on {count} optional objectives")


def apply_rewards() -> None:
    """Apply rewards to all optional objectives in the game."""
    playthrough = get_playthrough()

    # For cash rewards, use decimal scaling (0.5, 1.0, 2.0)
    cash_scales = [
        normal_slider.value / 100.0,
        tvhm_slider.value / 100.0,
        uvhm_slider.value / 100.0,
    ]
    cash_scale = cash_scales[min(playthrough, 2)]

    # For XP rewards, use percentage values (50, 100, 200)
    xp_scales = [
        normal_slider.value,
        tvhm_slider.value,
        uvhm_slider.value,
    ]
    xp_scale = xp_scales[min(playthrough, 2)]

    playthrough_names = ["Normal", "TVHM", "UVHM"]
    logging.info(
        f"[Optional Objectives] Detected playthrough: {playthrough} ({playthrough_names[min(playthrough, 2)]})"
    )
    logging.info(
        f"[Optional Objectives] Applying rewards - Cash scale: {cash_scale}, XP scale: {xp_scale}"
    )

    set_objective_rewards(cash_scale, xp_scale)


def on_enable() -> None:
    """Called when the mod is enabled."""
    logging.info("[Optional Objectives] Mod enabled")
    apply_rewards()


def on_disable() -> None:
    """Called when the mod is disabled - put the game's own rewards back."""
    logging.info("[Optional Objectives] Mod disabled, restoring the game's rewards")
    restore_objective_rewards()


@hook("WillowGame.WillowPlayerController:WillowClientDisableLoadingMovie")
def on_map_loaded(
    obj: UObject,
    args: WrappedStruct,
    ret: Any,
    func: BoundFunction,
) -> None:
    """Hook that triggers when a map finishes loading - reapply rewards."""
    logging.info("[Optional Objectives] Map loaded, reapplying rewards...")
    apply_rewards()


mod = build_mod()