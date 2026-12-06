import math
import os
import pkgutil
import random
import threading
from typing import Any, ClassVar

import settings
from BaseClasses import ItemClassification, Location, LocationProgressType, Region, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.generic.Rules import set_rule

from .client import game_version
from .items import (
    EOSItem,
    conditional_filler_useful_items,
    filler_item_table,
    item_frequencies,
    item_table,
    item_table_by_groups,
    non_rea_conditional_filler,
)
from .locations import EOSLocation, eos_location_table, expanded_eos_location_table, rea_start_id
from .options import EOSOptions, option_name_to_value_dict
from .rom import EOSProcedurePatch, write_tokens
from .rules import set_rules
from .pokemon import pokemon_info


class EOSWeb(WebWorld):
    theme = "ocean"
    game = "Pokémon Mystery Dungeon: Explorers of Sky"

    tutorials = [
        Tutorial(
            tutorial_name="Multiworld Setup Guide",
            description="A guide to setting up Explorers of Sky for Archipelago.",
            language="English",
            file_name="setup_en.md",
            link="setup/en",
            authors=["CrypticMonkey33", "Chesyon", "happylappy", "HeckaBad"],
        )
    ]


class EOSSettings(settings.Group):
    class RomFile(settings.UserFilePath):
        """File name of the EoS EU rom"""

        copy_to = "POKEDUN_SORA_C2SP01_00.nds"
        description = "Explorers of Sky (EU) ROM File"
        md5s: ClassVar[list[str | bytes]] = ["6735749e060e002efd88e61560e45567"]

    rom_file: RomFile = RomFile(RomFile.copy_to)
    rom_start: bool = True


class EOSWorld(World):
    """
    In the second Pokémon Mystery Dungeon game, for the Nintendo DS, a human transformed into a Pokémon (you) finds
    themselves on the coast of Treasure Town in the world of Pokémon. Stop the collapse of Temporal Tower in an
    adventure spanning time and darkness!
    """

    game = "Pokémon Mystery Dungeon: Explorers of Sky"
    options: EOSOptions
    options_dataclass = EOSOptions
    web = EOSWeb()
    settings: ClassVar[EOSSettings]
    ut_can_gen_without_yaml = True

    item_name_to_id: ClassVar = {item.name: item.id for item in item_table.values()}
    location_name_to_id: ClassVar = {location.name: location.id for location in expanded_eos_location_table}

    required_client_version = (0, 6, 1)
    required_server_version = (0, 6, 1)

    item_name_groups = item_table_by_groups
    disabled_locations: set[str] = []
    extra_locations_added = 0
    mission_start_id = 1000
    excluded_locations = 0
    dimensional_scream_list: list = []
    dimensional_scream_list_ints: list[int] = []
    starting_se: int = 0
    slot_data_ready = threading.Event
    excluded_tag_amount: int = 0
    difficulty: float = 0
    precollected_from_pool: list = []

    def get_filler_item_name(self) -> str:
        """Called when the item pool needs to be filled with additional items to match location count."""
        # logging.warning(f"World {self} is generating a filler item without custom filler pool.")
        return self.multiworld.random.choice(tuple(filler_item_table.keys()))

    def generate_early(self) -> None:
        re_gen_passthrough = getattr(self.multiworld, "re_gen_passthrough", {})
        if re_gen_passthrough and self.game in re_gen_passthrough:
            # Get the passed through slot data from the real generation
            slot_data: dict[str, Any] = re_gen_passthrough[self.game]
            for key, value in slot_data.items():
                if key not in ["ServerVersion", "HintLocationList"]:
                    new_key = option_name_to_value_dict[key]
                    if hasattr(self.options, new_key):
                        getattr(self.options, new_key).value = value
        self.slot_data_ready = threading.Event()
        if self.options.bag_on_start.value:
            item_name = "Bag Upgrade"
            self.multiworld.push_precollected(self.create_item(item_name))
            self.precollected_from_pool += [item_name]
        if self.options.hero_evolution.value:
            item_name = "Progressive Evolution"
            self.multiworld.push_precollected(self.create_item(item_name))
            self.precollected_from_pool += [item_name]
        if self.options.recruit_evo.value:
            item_name = "Progressive Evolution"
            self.multiworld.push_precollected(self.create_item(item_name))
            self.precollected_from_pool += [item_name]
        if self.options.dojo_dungeons.value > 0:
            dojo_amount = self.options.dojo_dungeons.value
            dojo_table = item_table_by_groups["Dojo Dungeons"]
            random_open_dungeons = self.random.sample(sorted(dojo_table), k=dojo_amount)
            for item_name in random_open_dungeons:
                self.multiworld.push_precollected(self.create_item(item_name))
                self.precollected_from_pool += [item_name]
        if self.options.recruit.value:
            if self.options.recruit_sanity_progressive_friend_items.value == 1:
                item_name = "Progressive Recruitment"
                self.multiworld.push_precollected(self.create_item(item_name))
                self.precollected_from_pool += [item_name]
            else:
                item_name = "Recruitment"
                self.multiworld.push_precollected(self.create_item(item_name))
                self.precollected_from_pool += [item_name]
        if self.options.team_form.value:
            item_name = "Formation Control"
            self.multiworld.push_precollected(self.create_item(item_name))
            self.precollected_from_pool += [item_name]
        if self.options.recruit_sensor.value:
            item_name = "Recruitment Sensor"
            self.multiworld.push_precollected(self.create_item(item_name))
            self.precollected_from_pool += [item_name]
        if self.options.special_episode_sanity.value and not self.options.exclude_special.value:
            possible_se = [
                "Bidoof's Wish",
                "Igglybuff the Prodigy",
                'Today\'s "Oh My Gosh"',
                "Here Comes Team Charm!",
                "In the Future of Darkness",
            ]
            se_num = self.random.randint(0, 4)
            self.starting_se = se_num
            item_name = possible_se[se_num]
            self.multiworld.push_precollected(self.create_item(item_name))
            self.precollected_from_pool += [item_name]
        else:
            self.multiworld.push_precollected(self.create_item("Main Game Unlock"))
            self.precollected_from_pool += ["Main Game Unlock"]

    def create_regions(self) -> None:
        menu_region = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu_region)

        early_dungeons_region = Region("Early Dungeons", self.player, self.multiworld)
        self.multiworld.regions.append(early_dungeons_region)

        late_dungeons_region = Region("Late Dungeons", self.player, self.multiworld)
        self.multiworld.regions.append(late_dungeons_region)

        end_game_region = Region("Boss Dungeons", self.player, self.multiworld)
        self.multiworld.regions.append(end_game_region)

        extra_items_region = Region("Extra Items", self.player, self.multiworld)
        self.multiworld.regions.append(extra_items_region)

        rule_dungeons_region = Region("Rule Dungeons", self.player, self.multiworld)
        self.multiworld.regions.append(rule_dungeons_region)

        pokemon_region = Region("Pokemon", self.player, self.multiworld)
        self.multiworld.regions.append(pokemon_region)

        # pokemon_has_location = []
        pokemon_has_location = [0] * 492

        for location in eos_location_table:
            if location.name == "Beach Cave Cleared":
                menu_region.locations.append(EOSLocation(self.player, location.name, location.id, menu_region))
                if "Mission" in location.group:
                    for j in range(self.options.early_mission_checks.value):
                        location_name: str = f"{location.name[:-8]} Mission {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j
                        menu_region.locations.append(EOSLocation(self.player, location_name, location_id, menu_region))

                        self.extra_locations_added += 1
                    for j in range(self.options.early_outlaw_checks.value):
                        location_name = f"{location.name[:-8]} Outlaw {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j + 50
                        menu_region.locations.append(EOSLocation(self.player, location_name, location_id, menu_region))

                        self.extra_locations_added += 1
            elif location.classification == "Free":
                menu_region.locations.append(EOSLocation(self.player, location.name, location.id, menu_region))
            elif location.name == "Team Name Location":
                menu_region.locations.append(EOSLocation(self.player, location.name, location.id, menu_region))
            elif location.classification == "Pokemon":
                # skips if recruit sanity is not on
                if self.options.recruit_sanity.value == 0:
                    self.excluded_locations += 1
                    continue
                # if goal is dialga exclludes all late game location pokemon except pokemon that already have a
                # location assigned by evolution
                if self.options.goal == 0:
                    if "Early" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif self.options.recruit_sanity_evolution == 1:
                        if pokemon_has_location[location.id - rea_start_id] == 1:
                            continue
                        else:
                            self.excluded_locations += 1
                            continue
                    else:
                        self.excluded_locations += 1
                        continue
                # if long recruit checks are not enabled exclude all long recruit locations
                if self.options.recruit_sanity_long_location.value == 0:
                    if "Early" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Late" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Boss" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Ice" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Rock" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Steel" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Pit" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif self.options.recruit_sanity_evolution == 1:
                        if pokemon_has_location[location.id - rea_start_id] == 1:
                            continue
                        else:
                            self.excluded_locations += 1
                            continue
                # if long recruit locations is enabled and long locations is not exclude all long location recruits
                if self.options.recruit_sanity_long_location.value == 1:
                    if "Early" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Late" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Boss" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Ice" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Rock" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Steel" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif "Pit" in pokemon_info[location.id - rea_start_id][5]:
                        pass
                    elif (self.options.long_location.value == 0 and "Long Location" in
                          pokemon_info[location.id - rea_start_id][5] or self.options.long_location.value == 0
                          and "Long Location Challenge" in pokemon_info[location.id - rea_start_id][5]):
                        if pokemon_has_location[location.id - rea_start_id] == 1:
                            continue
                        else:
                            self.excluded_locations += 1
                            continue
                # sets the recruit difficulty. How likely a pokemon has to able to be recruited for it be in logic
                match self.options.recruit_sanity_difficulty.value:
                    case 0:
                        self.difficulty = 0.175 + 0.495
                    case 1:
                        self.difficulty = 0.125 + 0.495
                    case 2:
                        self.difficulty = 0.05 + 0.495
                    case 3:
                        self.difficulty = 0.001 + 0.495
                    case _:
                        self.difficulty = 0.5

                if self.options.recruit_sanity_evolution == 1:
                    if pokemon_has_location[location.id - rea_start_id] == 1:
                        continue

                # checks if a pokemon is ever reachable with current difficulty setting and goal
                if len(pokemon_info[location.id - rea_start_id][2]) > 0:
                    if (pokemon_info[location.id - rea_start_id][1] + 0.100) >= self.difficulty and not pokemon_info[location.id - rea_start_id][4] and self.options.goal == 0:
                        pokemon_region.locations.append(EOSLocation(self.player, location.name, location.id, pokemon_region))
                        pokemon_has_location[location.id - rea_start_id] = 1
                    elif (pokemon_info[location.id - rea_start_id][1] + 0.326) >= self.difficulty and not pokemon_info[location.id - rea_start_id][4] and self.options.goal == 1:
                        pokemon_region.locations.append(EOSLocation(self.player, location.name, location.id, pokemon_region))
                        pokemon_has_location[location.id - rea_start_id] = 1
                    elif (pokemon_info[location.id - rea_start_id][1] + 0.496) >= self.difficulty and self.options.recruit_sanity_long_location.value == 1 and self.options.goal == 1:
                        pokemon_region.locations.append(EOSLocation(self.player, location.name, location.id, pokemon_region))
                        pokemon_has_location[location.id - rea_start_id] = 1

                # checks if evolving the pokemon will ever be reachable with current difficulty setting and goal
                if (self.options.recruit_sanity_evolution.value == 1) and (len(pokemon_info[location.id - rea_start_id][3]) > 0):
                    for j in range(len(pokemon_info[location.id - rea_start_id][3])):
                        if pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] == 1:
                            continue
                        for h in range(len(pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3])):
                            if pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] == 1:
                                continue
                            if (((pokemon_info[location.id - rea_start_id][1] + 0.100) >= self.difficulty)
                                    and (pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][1] <= 20)
                                    and not pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][2]
                                    and self.options.goal == 0):
                                pokemon_region.locations.append(EOSLocation(self.player, pokemon_info[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]][0], pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3] + rea_start_id, pokemon_region))
                                if (location.id - rea_start_id) > pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3] and pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] == 0:
                                    self.excluded_locations -= 1
                                pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] = 1
                            elif ((pokemon_info[location.id - rea_start_id][1] + 0.326) >= self.difficulty) and (pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][1] <= 45) and self.options.goal == 1:
                                pokemon_region.locations.append(EOSLocation(self.player, pokemon_info[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]][0], pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3] + rea_start_id, pokemon_region))
                                if (location.id - rea_start_id) > pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3] and pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] == 0:
                                    self.excluded_locations -= 1
                                pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] = 1
                            elif ((pokemon_info[location.id - rea_start_id][1] + 0.496) >= self.difficulty) and self.options.recruit_sanity_long_location.value == 1 and self.options.goal == 1:
                                pokemon_region.locations.append(EOSLocation(self.player, pokemon_info[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]][0], pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3] + rea_start_id, pokemon_region))
                                if (location.id - rea_start_id) > pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3] and pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] == 0:
                                    self.excluded_locations -= 1
                                pokemon_has_location[pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][3][h][3]] = 1

                        if ((pokemon_info[location.id - rea_start_id][1] + 0.100) >= self.difficulty) and (pokemon_info[location.id - rea_start_id][3][j][1] <= 20) and not pokemon_info[location.id - rea_start_id][3][j][2] and self.options.goal == 0:
                            pokemon_region.locations.append(EOSLocation(self.player, pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][0], pokemon_info[location.id - rea_start_id][3][j][3] + rea_start_id, pokemon_region))
                            if (location.id - rea_start_id) > pokemon_info[location.id - rea_start_id][3][j][3] and pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] == 0:
                                self.excluded_locations -= 1
                            pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] = 1
                        elif ((pokemon_info[location.id - rea_start_id][1] + 0.326) >= self.difficulty) and (pokemon_info[location.id - rea_start_id][3][j][1] <= 45) and self.options.goal == 1:
                            pokemon_region.locations.append(EOSLocation(self.player, pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][0], pokemon_info[location.id - rea_start_id][3][j][3] + rea_start_id, pokemon_region))
                            if (location.id - rea_start_id) > pokemon_info[location.id - rea_start_id][3][j][3] and pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] == 0:
                                self.excluded_locations -= 1
                            pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] = 1
                        elif (pokemon_info[location.id - rea_start_id][1] + 0.496) >= self.difficulty and self.options.recruit_sanity_long_location.value == 1 and self.options.goal == 1:
                            pokemon_region.locations.append(EOSLocation(self.player, pokemon_info[pokemon_info[location.id - rea_start_id][3][j][3]][0], pokemon_info[location.id - rea_start_id][3][j][3] + rea_start_id, pokemon_region))
                            if (location.id - rea_start_id) > pokemon_info[location.id - rea_start_id][3][j][3] and pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] == 0:
                                self.excluded_locations -= 1
                            pokemon_has_location[pokemon_info[location.id - rea_start_id][3][j][3]] = 1

                # if a pokemon did not get a location assigned it is excluded
                if pokemon_has_location[location.id - rea_start_id] == 0:
                    self.excluded_locations += 1
                    continue

            elif location.classification == "Rank":
                rank_toid_dict = {
                    "Bronze Rank": 1,
                    "Silver Rank": 2,
                    "Gold Rank": 3,
                    "Diamond Rank": 4,
                    "Super Rank": 5,
                    "Ultra Rank": 6,
                    "Hyper Rank": 7,
                    "Master Rank": 8,
                    "Master ★ Rank": 9,
                    "Master ★★ Rank": 10,
                    "Master ★★★ Rank": 11,
                    "Guildmaster Rank": 12,
                }

                # if dialga is the goal, we can't add master star rank+
                if self.options.goal.value == 0 and rank_toid_dict[location.name] > 8:
                    self.excluded_locations += 1
                    continue

                    # late_dungeon = EOSLocation(self.player, location.name, location.id, late_dungeons_region)
                    # late_dungeon.progress_type = LocationProgressType.EXCLUDED
                    # self.excluded_tag_amount += 1
                    # late_dungeons_region.locations.append(late_dungeon)
                elif self.options.max_rank < rank_toid_dict[location.name] <= 8:
                    # self.excluded_locations += 1
                    # continue
                    early_dungeon = EOSLocation(self.player, location.name, location.id, early_dungeons_region)
                    early_dungeon.progress_type = LocationProgressType.EXCLUDED
                    self.excluded_tag_amount += 1
                    early_dungeons_region.locations.append(early_dungeon)
                elif self.options.max_rank < rank_toid_dict[location.name] > 8:
                    # self.excluded_locations += 1
                    # continue
                    late_dungeon = EOSLocation(self.player, location.name, location.id, late_dungeons_region)
                    late_dungeon.progress_type = LocationProgressType.EXCLUDED
                    self.excluded_tag_amount += 1
                    late_dungeons_region.locations.append(late_dungeon)
                elif rank_toid_dict[location.name] <= 8:
                    early_dungeons_region.locations.append(
                        EOSLocation(self.player, location.name, location.id, early_dungeons_region)
                    )
                else:
                    late_dungeon = EOSLocation(self.player, location.name, location.id, late_dungeons_region)
                    late_dungeons_region.locations.append(late_dungeon)

            elif location.classification in ["EarlyDungeonComplete", "EarlySubX"]:
                early_dungeons_region.locations.append(
                    EOSLocation(self.player, location.name, location.id, early_dungeons_region)
                )
                if "Mission" in location.group:
                    for j in range(self.options.early_mission_checks.value):
                        location_name = f"{location.name[:-8]} Mission {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j
                        early_dungeons_region.locations.append(
                            EOSLocation(self.player, location_name, location_id, early_dungeons_region)
                        )

                        # set_rule(
                        #    self.multiworld.get_location(location_name, self.player),
                        #    lambda state, ln=location.name[:-8], p=self.player: state.has(ln, p),
                        # )
                        self.extra_locations_added += 1

                    for j in range(self.options.early_outlaw_checks.value):
                        location_name = f"{location.name[:-8]} Outlaw {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j + 50
                        early_dungeons_region.locations.append(
                            EOSLocation(self.player, location_name, location_id, early_dungeons_region)
                        )

                        # set_rule(
                        #    self.multiworld.get_location(location_name, self.player),
                        #    lambda state, ln=location.name[:-8], p=self.player: state.has(ln, p),
                        # )
                        self.extra_locations_added += 1

            elif location.classification == "SpecialDungeonComplete":
                if not self.options.exclude_special.value:
                    early_dungeons_region.locations.append(
                        EOSLocation(self.player, location.name, location.id, early_dungeons_region)
                    )
                else:
                    self.excluded_locations += 1
                    continue

            elif location.classification in ["LateDungeonComplete", "LateSubX"]:
                late_dungeon = EOSLocation(self.player, location.name, location.id, late_dungeons_region)
                if self.options.goal.value == 0:  # if dialga is the goal, make the location excluded
                    self.excluded_locations += 1
                    continue

                late_dungeons_region.locations.append(late_dungeon)
                if self.options.goal.value == 1 and ("Mission" in location.group):
                    for j in range(self.options.late_mission_checks.value):
                        location_name = f"{location.name[:-8]} Mission {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j
                        late_dungeons_region.locations.append(
                            EOSLocation(self.player, location_name, location_id, late_dungeons_region)
                        )

                        # set_rule(
                        #     self.multiworld.get_location(f"{location.name[:-8]} Mission {j + 1}", self.player),
                        #     lambda state, ln=location.name[:-8], p=self.player: state.has(ln, p),
                        # )
                        self.extra_locations_added += 1

                    for j in range(self.options.late_outlaw_checks.value):
                        location_name = f"{location.name[:-8]} Outlaw {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j + 50
                        late_dungeons_region.locations.append(
                            EOSLocation(self.player, location_name, location_id, late_dungeons_region)
                        )

                        # set_rule(
                        #     self.multiworld.get_location(f"{location.name[:-8]} Outlaw {j + 1}", self.player),
                        #     lambda state, ln=location.name[:-8], p=self.player: state.has(ln, p),
                        # )

                        self.extra_locations_added += 1
            elif location.classification in ["Manaphy", "SecretRank", "Legendary", "Instrument"] or location.name in [
                "Bag Upgrade 5",
                "Recycle Shop Dungeon #4",
                "Recycle Shop Dungeon #5",
            ]:
                late_dungeon = EOSLocation(self.player, location.name, location.id, late_dungeons_region)
                if self.options.goal.value == 0:  # if dialga is the goal, make the location excluded
                    self.excluded_locations += 1
                    continue
                    # late_dungeon.progress_type = LocationProgressType.EXCLUDED
                    # Manaphy's discovery can only be collected if manaphy is in the game
                    # if location.name == "Manaphy's Discovery":
                    #    continue
                late_dungeons_region.locations.append(late_dungeon)
            elif location.classification == "SpindaDrinkEvent":
                if int(location.name[-2:]) <= self.options.drink_events:
                    menu_region.locations.append(EOSLocation(self.player, location.name, location.id, menu_region))
                else:
                    self.excluded_locations += 1
            elif location.classification == "SpindaDrink":
                if int(location.name[-2:]) <= self.options.spinda_drinks:
                    menu_region.locations.append(EOSLocation(self.player, location.name, location.id, menu_region))
                else:
                    self.excluded_locations += 1

            elif location.classification == "BossDungeonComplete":
                location_data = EOSLocation(self.player, location.name, location.id, end_game_region)
                if location.name == "Dark Crater" and self.options.goal.value == 0:
                    self.excluded_locations += 1
                    continue
                    # location_data.progress_type = LocationProgressType.EXCLUDED

                end_game_region.locations.append(location_data)
                if (self.options.goal.value == 1) and ("Mission" in location.group):
                    for j in range(self.options.late_mission_checks.value):
                        location_name = f"{location.name[:-8]} Mission {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j
                        late_dungeons_region.locations.append(
                            EOSLocation(self.player, location_name, location_id, late_dungeons_region)
                        )

                        # set_rule(
                        #     self.multiworld.get_location(f"{location.name[:-8]} Mission {j + 1}", self.player),
                        #     lambda state, ln=location.name[:-8], p=self.player: state.has(ln, p),
                        # )
                        self.extra_locations_added += 1

                    for j in range(self.options.late_outlaw_checks.value):
                        location_name = f"{location.name[:-8]} Outlaw {j + 1}"
                        location_id = location.id + self.mission_start_id + (100 * location.id) + j + 50
                        late_dungeons_region.locations.append(
                            EOSLocation(self.player, location_name, location_id, late_dungeons_region)
                        )

                        # set_rule(
                        #     self.multiworld.get_location(f"{location.name[:-8]} Outlaw {j + 1}", self.player),
                        #     lambda state, ln=location.name[:-8], p=self.player: state.has(ln, p),
                        # )

                        self.extra_locations_added += 1
            elif (
                (location.classification == "ProgressiveBagUpgrade")
                or (location.classification == "ShopItem")
                or (location.classification == "DojoDungeonComplete")
                or (location.classification == "SEDungeonUnlock")
            ):
                extra_items_region.locations.append(
                    EOSLocation(self.player, location.name, location.id, extra_items_region)
                )
            elif location.classification in ["RuleDungeonComplete"]:
                if self.options.long_location.value == 0:
                    self.excluded_locations += 1
                    continue
                    # location = EOSLocation(self.player, location.name, location.id, rule_dungeons_region)
                    # location.progress_type = LocationProgressType.EXCLUDED
                    # rule_dungeons_region.locations.append(location)
                else:
                    rule_dungeons_region.locations.append(EOSLocation(self.player, location.name, location.id,
                                                        rule_dungeons_region))

            elif location.classification in "OptionalSubX":
                if self.options.long_location.value == 0:
                    self.excluded_locations += 1
                    continue
                    # new_location = EOSLocation(self.player, location.name, location.id, rule_dungeons_region)
                    # new_location.progress_type = LocationProgressType.EXCLUDED
                    # self.excluded_tag_amount += 1
                    # rule_dungeons_region.locations.append(new_location)
                else:
                    rule_dungeons_region.locations.append(EOSLocation(self.player, location.name, location.id,
                                                            rule_dungeons_region))

        menu_region.connect(extra_items_region)

        menu_region.connect(early_dungeons_region)

        early_dungeons_region.connect(late_dungeons_region, "Late Game Door")

        # early_dungeons_region.connect(early_dungeons_region2)

        late_dungeons_region.connect(end_game_region, "Boss Door")

        early_dungeons_region.connect(pokemon_region, "Pokemon Recruit")

        # lambda state: ready_for_final_boss(state, self.player))

        boss_region = Region("Boss Room", self.player, self.multiworld)

        boss_region.locations.append(EOSLocation(self.player, "Final Boss", None, boss_region))

        end_game_region.connect(boss_region, "End Game")
        # lambda state: state.has("Temporal Tower", self.player))
        late_dungeons_region.connect(rule_dungeons_region, "Rule Dungeons")

        self.get_location("Final Boss").place_locked_item(self.create_item("Victory"))

    def create_item(self, name: str, classification: ItemClassification = None) -> EOSItem:
        item_data = item_table[name]
        if classification is not None:
            return EOSItem(item_data.name, classification, item_data.id, self.player)
        else:
            return EOSItem(item_data.name, item_data.classification, item_data.id, self.player)

    def fill_slot_data(self) -> dict[str, Any]:
        return {
            "Goal": self.options.goal.value,
            "ServerVersion": game_version,
            "BagOnStart": self.options.bag_on_start.value,
            "Recruitment": self.options.recruit.value,
            "TeamFormation": self.options.team_form.value,
            "RecruitmentSensor": self.options.recruit_sensor.value,
            "LevelScaling": self.options.level_scale.value,
            "RecruitmentEvolution": self.options.recruit_evo.value,
            "DojoDungeonsRandomization": self.options.dojo_dungeons.value,
            "ShardFragmentAmount": self.options.required_fragments.value,
            "ExtraShardsAmount": self.options.total_shards.value,
            "EarlyMissionsAmount": self.options.early_mission_checks.value,
            "EarlyOutlawsAmount": self.options.early_outlaw_checks.value,
            "LateMissionsAmount": self.options.late_mission_checks.value,
            "LateOutlawsAmount": self.options.late_outlaw_checks.value,
            "TypeSanity": self.options.type_sanity.value,
            "StarterOption": self.options.starter_option.value,
            "IQScaling": self.options.iq_scaling.value,
            "XPScaling": self.options.xp_scaling.value,
            "RequiredInstruments": self.options.req_instruments.value,
            "ExtraInstruments": self.options.total_instruments.value,
            "HeroEvolution": self.options.hero_evolution.value,
            "Deathlink": self.options.deathlink.value,
            "DeathlinkType": self.options.deathlink_type.value,
            "LegendaryAmount": self.options.legendaries.value,
            "AllowedLegendaries": self.options.allowed_legendaries.value,
            "SkyPeakType": self.options.sky_peak_type.value,
            "SpecialEpisodeSanity": self.options.special_episode_sanity.value,
            "HintLocationList": self.dimensional_scream_list_ints,
            "TrapsAllowed": self.options.allow_traps.value,
            "InvisibleTraps": self.options.invisible_traps.value,
            "TrapPercentage": self.options.trap_percent.value,
            "LongLocations": self.options.long_location.value,
            "CursedAegisCave": self.options.cursed_aegis_cave.value,
            "DrinkEvents": self.options.drink_events.value,
            "SpindaDrinks": self.options.spinda_drinks.value,
            "ExcludeSpecial": self.options.exclude_special.value,
            "AllowMissionsEarly": self.options.early_mission_floors.value,
            "MaxRank": self.options.max_rank.value,
            "GuestScaling": self.options.guest_scaling.value,
            "MoveShortcuts": self.options.move_shortcuts.value,
            "StartInventoryFromPool": self.options.start_inventory_from_pool.value,
            "RecruitSanity": self.options.recruit_sanity.value,
            "RecruitEvolution": self.options.recruit_sanity_evolution.value,
            "RecruitLongLocations": self.options.recruit_sanity_long_location.value,
            "RecruitPercentageRequired": self.options.recruit_sanity_difficulty.value,
            "RecruitProgressiveFriendItems": self.options.recruit_sanity_progressive_friend_items.value,
            "ItemPool": self.options.item_pool.value,
            "TrapWeights": self.options.trap_weights.value,
        }

    def create_items(self) -> None:
        required_items = []
        filler_items_pool = []
        filler_weights = []
        exclusive_filler_pool = []
        exclusive_weights = []
        non_unique_trap_items = []
        non_unique_trap_weights = []
        unique_trap_items = []
        unique_trap_weights = []
        instruments = []
        # item_weights = []
        legendaries_to_add = []
        required_rea_items = []
        useful_rea_items = []
        #conditional_count = 0
        # conditional_item_table = []

        precollected = [item.name for item in self.multiworld.precollected_items[self.player]]

        # precollected_from_pool = []
        for item, value in self.options.start_inventory_from_pool.value.items():
            for _ in range(value):
                self.precollected_from_pool += [item]

        precollected_added = []
        for item, value in self.options.start_inventory.value.items():
            for _ in range(value):
                precollected_added += [item]

        if self.options.required_fragments.value > self.options.total_shards.value:
            relics_to_add = self.options.required_fragments.value
        else:
            relics_to_add = self.options.total_shards.value

        item_frequencies.update({"Relic Fragment Shard": relics_to_add})

        #for _ in range(relics_to_add):
            #required_items.append(
            #    self.create_item("Relic Fragment Shard", ItemClassification.progression_skip_balancing)
            #)
        if self.options.goal.value == 1:
            instruments_to_add = 0
            if self.options.total_instruments.value < self.options.req_instruments.value:
                instruments_to_add = self.options.req_instruments.value
            else:
                instruments_to_add = self.options.total_instruments.value

            instrument_table = item_table_by_groups["Instrument"]
            instruments = self.random.sample(sorted(instrument_table), instruments_to_add)
            #for item in instruments:
            #    required_items.append(self.create_item(item, ItemClassification.progression_skip_balancing))

        # Processing Legendaries. If we are in dilaga goal, nothing happens, if we are in darkrai goal check for REA.
        # REA requires legendaries to all be included and are progression items

        if self.options.goal.value == 1 and (
            self.options.legendaries.value > len(self.options.allowed_legendaries.value)
        ) and self.options.recruit_sanity == 0:
            for item in self.options.allowed_legendaries.value:
                # required_items.append(self.create_item(item, ItemClassification.filler))
                legendaries_to_add.append(item)
        elif self.options.goal.value == 1 and self.options.recruit_sanity == 0:
            new_list = self.random.sample(
                sorted(self.options.allowed_legendaries.value), self.options.legendaries.value
            )
            for item in new_list:
                # required_items.append(self.create_item(item, ItemClassification.filler))
                legendaries_to_add.append(item)
        elif self.options.goal.value == 1 and self.options.recruit_sanity == 1:
            legendaries_to_add += ["Regirock", "Regice", "Registeel", "Groudon", "Uxie", "Mesprit", "Azelf", "Dialga",
                                   "Palkia", "Regigigas", "Giratina", "Celebi", "Articuno", "Heatran", "Primal Dialga",
                                   "Mew", "Phione", "Cresselia", "Rayquaza", "Kyogre", "Shaymin"]
        updated_conditional_filler = conditional_filler_useful_items.copy()

        if self.options.recruit_sanity.value:
            required_rea_items.append("Recruitment Sensor")
            if not self.options.recruit_sanity_progressive_friend_items.value:
                required_rea_items.append("Recruitment")
                required_rea_items.append("Friend Bow")
                if self.options.goal == 1:
                    required_rea_items.append("Amber Tear")
                    required_rea_items.append("Golden Mask")
                    if self.options.recruit_sanity_long_location.value:
                        required_rea_items.append("Mystery Part")
                        required_rea_items.append("Secret Slab")

            else:
                if self.options.goal.value == 0:
                    item_frequencies.update({"Progressive Recruitment": 2})
                elif self.options.goal.value == 1 and not self.options.recruit_sanity_long_location.value:
                    item_frequencies.update({"Progressive Recruitment": 4})
                else:
                    item_frequencies.update({"Progressive Recruitment": 6})

            if not self.options.recruit_sanity_evolution.value:
                updated_conditional_filler.append("Progressive Evolution")
                updated_conditional_filler.append("Progressive Evolution")
            else:
                required_rea_items.append("Progressive Evolution")
                required_rea_items.append("Progressive Evolution")

        else:
            useful_rea_items.append("Recruitment")
            updated_conditional_filler.append("Friend Bow")
            updated_conditional_filler.append("Progressive Evolution")
            updated_conditional_filler.append("Progressive Evolution")
            useful_rea_items.append("Recruitment Sensor")

            if self.options.goal == 1:
                updated_conditional_filler.append("Amber Tear")
                updated_conditional_filler.append("Golden Mask")
                useful_rea_items.append("Mystery Part")
                useful_rea_items.append("Secret Slab")

        for item_name in item_table:
            # if (item_name == "Dark Crater") and (self.options.goal.value == 1):
            # continue
            if item_name in item_frequencies:
                freq = item_frequencies.get(item_name, 1)
                if item_name == "Progressive Evolution" and "Progressive Evolution" in updated_conditional_filler:
                    for _ in range(self.precollected_from_pool.count("Progressive Evolution")):
                        try:
                            updated_conditional_filler.remove("Progressive Evolution")
                        except ValueError:
                            break
                    continue

                freq = max(
                    freq
                    - precollected.count(item_name)
                    + precollected_added.count(item_name),
                    # + self.precollected_from_pool.count(item_name),
                    0,
                )
                required_items += [self.create_item(item_name) for _ in range(freq)]
                continue
            elif item_name in self.precollected_from_pool:
                continue
            elif item_name in ["Manaphy", "Secret Rank"]:
                if self.options.goal == 1:
                    required_items.append(self.create_item(item_name, ItemClassification.progression))
                continue
            elif "Special Dungeons" in item_table[item_name].group:
                if self.options.exclude_special.value:
                    continue
                else:
                    classification = ItemClassification.progression
                    required_items.append(self.create_item(item_name, classification))
                    continue
            elif item_table[item_name].name == "Main Game Unlock":
                if not self.options.special_episode_sanity.value or self.options.exclude_special.value:
                    continue
                else:
                    required_items.append(self.create_item(item_name, ItemClassification.progression))
                    continue
            elif item_table[item_name].name in ["Victory"]:
                continue
            elif "Legendary" in item_table[item_name].group:
                if item_name in legendaries_to_add:
                    if self.options.goal.value == 1 and self.options.recruit_sanity == 1:
                        required_items.append(self.create_item(item_name, ItemClassification.progression))
                        continue
                    elif self.options.goal.value == 1:
                        required_items.append(self.create_item(item_name, ItemClassification.filler))
                        continue
                    else:
                        continue

            elif "Instrument" in item_table[item_name].group:
                if item_name in instruments:
                    required_items.append(self.create_item(item_name, ItemClassification.progression_skip_balancing))
                continue
            # TODO: Extraneous code for now, if it's not necessary remove it. Was specifically for Secret Rank.
            # elif "Rank" in item_table[item_name].group:
                # continue
            elif "Recruit" in item_table[item_name].group:
                if item_name in required_rea_items:
                    required_items.append(self.create_item(item_name, ItemClassification.progression))
                    continue
                elif item_name in useful_rea_items:
                    required_items.append(self.create_item(item_name, ItemClassification.useful))
                    continue
                elif item_name in updated_conditional_filler:
                    # if it's in the updated conditional filler, it will get dealt with later
                    continue
                else:
                    # if it's not in one of those tables I don't think it's one we wanted added into the game
                    continue
            elif item_table[item_name].name in conditional_filler_useful_items:
                # conditional_count += 1
                # conditional_item_table.append(item_name)
                continue
            elif item_table[item_name].classification == ItemClassification.filler:
                if item_name in ["Gold Ribbon"]:
                    continue
                if item_table[item_name].group[-1] in self.options.item_pool.value:
                    if "Exclusive" in item_table[item_name].group:
                        exclusive_filler_pool.append(self.create_item(item_name, ItemClassification.filler))
                        exclusive_weights.append(item_table[item_name].start_number)
                        continue
                    else:
                        filler_items_pool.append(self.create_item(item_name, ItemClassification.filler))
                        filler_weights.append(item_table[item_name].start_number)
                        continue

            elif item_table[item_name].classification == ItemClassification.trap:
                if "Late" in item_table[item_name].group and self.options.goal.value == 0:
                    continue

                if self.options.trap_weights.value[item_name] != 0:
                    if "Unique" in item_table[item_name].group:
                        unique_trap_items.append(self.create_item(item_name, ItemClassification.trap))
                        unique_trap_weights.append(item_table[item_name].start_number)
                        continue
                    else:
                        non_unique_trap_items.append(self.create_item(item_name, ItemClassification.trap))
                        non_unique_trap_weights.append(item_table[item_name].start_number)
                        continue
                elif "Dungeon" in item_table[item_name].group and self.options.trap_weights.value["Dungeon"] != 0:
                    unique_trap_items.append(self.create_item(item_name, ItemClassification.trap))
                    unique_trap_weights.append(self.options.trap_weights.value["Dungeon"])
                    continue
                elif "DungeonTrap" in item_table[item_name].group and self.options.trap_weights.value["DungeonTrap"] != 0:
                    non_unique_trap_items.append(self.create_item(item_name, ItemClassification.trap))
                    non_unique_trap_weights.append(self.options.trap_weights.value["DungeonTrap"])
                    continue

            elif item_table[item_name].classification == ItemClassification.progression:
                classification = ItemClassification.progression
                if (self.options.goal.value == 0) and "LateDungeons" in item_table[item_name].group:
                    continue
                    # classification = ItemClassification.useful

                if (self.options.long_location.value == 0) and "RuleDungeons" in item_table[item_name].group:
                    continue

                if "Aegis" in item_table[item_name].group:
                    if self.options.goal.value == 0:
                        # classification = ItemClassification.useful
                        continue
                    else:
                        classification = ItemClassification.progression
                    if self.options.cursed_aegis_cave.value == 0:
                        if item_name == "Progressive Seal":
                            for _ in range(3):
                                required_items.append(self.create_item(item_name, classification))
                                continue
                        else:
                            continue
                    else:
                        if item_name == "Progressive Seal":
                            continue
                        else:
                            required_items.append(self.create_item(item_name, classification))
                            continue

                if "SkyPeak" in item_table[item_name].group:
                    if self.options.sky_peak_type.value == 1:
                        if item_name == "Progressive Sky Peak":
                            if self.options.goal.value == 0:
                                continue
                                # classification = ItemClassification.useful
                            else:
                                classification = ItemClassification.progression
                            for _ in range(10):
                                required_items.append(self.create_item(item_name, classification))
                            continue
                        else:
                            continue
                    elif self.options.sky_peak_type.value == 2:
                        if (item_name != "Progressive Sky Peak") and self.options.goal.value != 0:
                            classification = ItemClassification.progression
                        else:
                            continue
                    elif self.options.sky_peak_type.value == 3:
                        if item_name == "1st Station Pass":
                            if self.options.goal.value == 0:
                                continue
                                # classification = ItemClassification.useful
                            else:
                                classification = ItemClassification.progression

                        else:
                            continue

                required_items.append(self.create_item(item_name, classification))
                continue

            else:
                required_items.append(self.create_item(item_name, ItemClassification.useful))
                continue

        remaining = (
            len(eos_location_table)
            + self.extra_locations_added  # any missions we add
            - len(required_items)
            # - conditional_count
            - 1  # subtracting 1 for the event check since it can't have an item
            - self.excluded_locations  # any generic locations that we get rid of
        )
        items_added = 0
        # If we have 18 excluded locations to fill and 20 remainings spots then 2 would already be filler,
        # so we have 16 locations that need to be filler from the conditional list so
        # excluded - (remaining - excluded) = 2x excluded - remaining need to be filler
        conditional_filler_needed = 2 * self.excluded_tag_amount - remaining
        for i in range(len(updated_conditional_filler)):
            if remaining - items_added < 1:
                continue

            if i <= conditional_filler_needed:
                required_items.append(self.create_item(updated_conditional_filler[i], ItemClassification.filler))
            else:
                required_items.append(self.create_item(updated_conditional_filler[i], ItemClassification.useful))
            items_added += 1
        remaining -= items_added
        self.multiworld.itempool += required_items
        if remaining == 0:
            return
        # filler and trap additions
        if len(filler_items_pool) == 0:
            filler_items_pool.append(self.create_item("Empty", ItemClassification.filler))
            filler_weights.append(20)
        if len(non_unique_trap_items) == 0:
            non_unique_trap_items.append(self.create_item("Empty", ItemClassification.trap))
            non_unique_trap_weights.append(20)
        if self.options.allow_traps.value in [1, 2]:
            filler_items_toadd = math.ceil(remaining * (100 - self.options.trap_percent) / 100)
            traps_toadd = math.floor(remaining * self.options.trap_percent / 100)
        else:
            filler_items_toadd = remaining
            traps_toadd = 0
        # item_weights += filler_weights
        while len(filler_items_pool) + len(exclusive_filler_pool) < filler_items_toadd:
            filler_items_pool += filler_items_pool
            filler_weights += filler_weights

        while len(non_unique_trap_items) + len(unique_trap_items) < traps_toadd:
            non_unique_trap_items += non_unique_trap_items
            non_unique_trap_weights += non_unique_trap_weights
        all_filler = filler_items_pool + exclusive_filler_pool
        all_filler_weights = filler_weights + exclusive_weights
        all_traps = non_unique_trap_items + unique_trap_items
        all_trap_weights = non_unique_trap_weights + unique_trap_weights

        # if we have to add traps, add traps
        if traps_toadd != 0:
            self.multiworld.itempool += [
                self.create_item(trap.name)
                for trap in self.random.choices(all_traps, weights=all_trap_weights, k=traps_toadd)
            ]
        # add whatever filler we need to add
        self.multiworld.itempool += [
            self.create_item(filler_item.name)
            for filler_item in self.random.choices(all_filler, weights=all_filler_weights, k=filler_items_toadd)
        ]

    def set_rules(self) -> None:
        set_rules(self, self.disabled_locations)
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)

    def generate_output(self, output_directory: str) -> None:
        try:
            patch = EOSProcedurePatch(player=self.player, player_name=self.multiworld.player_name[self.player])
            patch.write_file("base_patch.bsdiff4", pkgutil.get_data(__name__, "data/archipelago-base.bsdiff"))
            hint_item_list: list[Location] = []
            self.dimensional_scream_list = self.hint_locations()
            self.dimensional_scream_list_ints = [k.address for k in self.dimensional_scream_list]
        except Exception:
            raise
        finally:
            self.slot_data_ready.set()

        for i in range(10):
            hint_item_list += [self.multiworld.get_location(f"Shop Item {1 + i}", self.player)]
        write_tokens(self, patch, hint_item_list, self.dimensional_scream_list, self.starting_se + 1)
        rom_path = os.path.join(
            output_directory, f"{self.multiworld.get_out_file_name_base(self.player)}{patch.patch_file_ending}"
        )
        patch.write(rom_path)

    def hint_locations(self) -> list[Location]:
        hint_loc = []
        filler = 5
        useful = 6
        progressive = 9
        min_internal_progressive = 4
        max_external_progressive = progressive - min_internal_progressive
        sky_dungeons = []
        external_items = []
        extra_useful_items = []
        extra_filler_items = []
        important_sky_items = [
            "Icy Flute",
            "Fiery Drum",
            "Terra Cymbal",
            "Aqua-Monica",
            "Rock Horn",
            "Grass Cornet",
            "Sky Melodica",
            "Stellar Symphony",
            "Null Bagpipes",
            "Glimmer Harp",
            "Toxic Sax",
            "Biting Bass",
            "Knockout Bell",
            "Spectral Chimes",
            "Liar's Lyre",
            "Charge Synth",
            "Norma-ccordion",
            "Psychic Cello",
            "Dragu-teki",
            "Steel Guitar",
            "Relic Fragment Shard",
        ]
        location_list = list(self.multiworld.get_locations(self.player))
        random.shuffle(location_list)
        for location in location_list:
            if location.address is not None and location.item:
                if filler <= 0 and useful <= 0 and progressive <= 0:
                    break
                elif progressive > 0 and location.item.advancement:
                    if location.item.player == self.player and location.item.name not in important_sky_items:
                        sky_dungeons.append(location)
                        continue
                    if location.item.player != self.player:
                        if max_external_progressive > 0:
                            hint_loc.append(location)
                            max_external_progressive -= 1
                            progressive -= 1
                        else:
                            external_items.append(location)
                            continue
                    if location.item.player == self.player and location.item.name in important_sky_items:
                        hint_loc.append(location)
                        progressive -= 1
                elif filler > 0 and not (location.item.advancement or location.item.useful):
                    hint_loc.append(location)
                    filler -= 1
                elif not (location.item.advancement or location.item.useful):
                    extra_filler_items.append(location)
                elif useful > 0 and location.item.useful:
                    hint_loc.append(location)
                    useful -= 1
                elif location.item.useful:
                    extra_useful_items.append(location)
        if progressive > 0:
            for i in range(progressive):
                if i < len(sky_dungeons):
                    hint_loc.append(sky_dungeons[i])
                else:
                    if i - len(sky_dungeons) < len(external_items):
                        hint_loc.append(external_items[i - len(sky_dungeons)])
                    else:
                        if i - len(sky_dungeons) - len(external_items) < len(extra_useful_items):
                            hint_loc.append(extra_useful_items[i - len(sky_dungeons) - len(external_items)])
                        else:
                            if i - len(sky_dungeons) - len(external_items) - len(extra_useful_items) < len(
                                extra_filler_items
                            ):
                                hint_loc.append(
                                    extra_filler_items[
                                        i - len(sky_dungeons) - len(external_items) - len(extra_useful_items)
                                    ]
                                )
                            else:
                                break

        return hint_loc

    def modify_multidata(self, multidata: dict[str, Any]) -> None:
        self.slot_data_ready.wait()
        slot = self.player
        if self.dimensional_scream_list_ints:
            multidata["slot_data"][slot]["HintLocationList"] = self.dimensional_scream_list_ints
