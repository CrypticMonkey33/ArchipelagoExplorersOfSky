import array
import asyncio
import logging
import re
import time
from random import Random
from typing import TYPE_CHECKING, ClassVar

import worlds._bizhawk as bizhawk
from BaseClasses import ItemClassification
from NetUtils import ClientStatus
from worlds._bizhawk.client import BizHawkClient

from .death_messages import death_message_list, death_message_weights
from .items import item_table_by_groups, item_table_by_id, lootbox_table, item_table
from .locations import location_dict_by_start_id, location_dict_by_id, rea_start_id

if TYPE_CHECKING:
    from worlds._bizhawk.context import BizHawkClientContext

game_version = "v0.3.3.6"


def count_from_list(ctx: "BizHawkClientContext", item_name: str, item_group: str = "") -> int:
    count = 0
    item_ids = [network_item.item for network_item in ctx.items_received]
    if item_group:
        items_in_group = item_table_by_groups[item_group]
        for item_name in items_in_group:
            count += item_ids.count(item_table[item_name].id)
        return count
    else:
        count = item_ids.count(item_table[item_name].id)
        return count


class EoSClient(BizHawkClient):
    logger = logging.getLogger("Client")
    game = "Pokémon Mystery Dungeon: Explorers of Sky"
    system = "NDS"
    patch_suffix = ".apeos"
    goal_flag: int
    rom_slot_name: str | None
    e_used: list[int]
    room: int
    local_events: list[int]
    player_name: str | None
    checked_dungeon_flags: dict[int, list] = {}
    checked_general_flags: dict[int, list] = {}
    checked_pokemon_flags: list[int] = []
    ram_mem_domain = "Main RAM"
    goal_complete = False
    # Macguffins = relic fragment shards
    macguffin_unlock_amount = 0
    instruments_collected = 0
    required_instruments = 0
    last_skypeak_opened = 0
    last_aegis_opened = 0
    last_spinda_checked = 0
    last_spinda_event_checked = 0
    dialga_complete = False
    # item_boxes_collected: list[ItemData] = []
    random: Random = Random()
    outside_deathlink = 0
    deathlink_sender = ""
    deathlink_message: str = ""
    item_box_ptr = 0
    hint_loc: list = []
    hints_hinted: list[int] = []
    client_version = game_version
    hint_issue = False
    last_prog_recruit = 0
    last_prog_evolution = 0
    item_boxes_collected: list[dict] = []
    legendaries_recruited: list[dict] = []
    send_next_box = False
    uninitialized = True

    def __init__(self) -> None:
        super().__init__()
        self.local_checked_locations = set()
        self.local_set_events = {}
        self.local_found_key_items = {}
        self.rom_slot_name = None
        self.seed_verify = False
        self.e_used = []
        self.room = 0
        self.local_events = []

    async def update_received_items(
            self, ctx: "BizHawkClientContext", received_items_offset, received_index, i
    ) -> None:
        # write the received index to the rom to save where we are at with the queue
        await bizhawk.write(
            ctx.bizhawk_ctx,
            [
                (
                    received_items_offset,
                    [(received_index + i + 1) // 0x100, (received_index + i + 1) % 0x100],
                    self.ram_mem_domain,
                ),
            ],
        )

    async def validate_rom(self, ctx: "BizHawkClientContext") -> bool:
        try:
            # Check ROM name/patch version
            rom_name_bytes = await bizhawk.read(ctx.bizhawk_ctx, [(0x3FFA80, 16, self.ram_mem_domain)])
            rom_name = bytes([byte for byte in rom_name_bytes[0] if byte != 0]).decode("UTF-8")
            if not rom_name.startswith("POKEDUN SORAC2SP"):
                return False
        except UnicodeDecodeError:
            return False
        except bizhawk.RequestFailedError:
            return False  # Should verify on the next pass

        #
        ctx.game = self.game
        ctx.items_handling = 0b111
        ctx.want_slot_data = True
        ctx.watcher_timeout = 0.125
        self.rom_slot_name = rom_name
        self.seed_verify = False
        name_bytes = (await bizhawk.read(ctx.bizhawk_ctx, [(0x3DE000, 16, self.ram_mem_domain)]))[0]
        name = bytes([byte for byte in name_bytes if byte != 0]).decode("cp1252")

        self.player_name = name

        for i in range(25):
            self.checked_dungeon_flags[i] = []

        for i in range(16):
            self.checked_general_flags[i] = []

        return True

    async def set_auth(self, ctx: "BizHawkClientContext") -> None:
        ctx.auth = self.player_name

    def on_package(self, ctx, cmd, args) -> None:
        #logger = logging.getLogger("Client")

        if cmd == "RoomInfo":
            ctx.seed_name = args["seed_name"]
        if cmd != "Bounced":
            return
        if "tags" not in args:
            return
        if "DeathLink" in args["tags"] and args["data"]["source"] != ctx.slot_info[ctx.slot].name:
            self.outside_deathlink += 1
            self.deathlink_sender = args["data"]["source"]
            if "cause" in args["data"]:
                self.deathlink_message = args["data"]["cause"]
                # self.deathlink_message = "Died from unknown causes"
                # logger.info(args["data"]["cause"])
            else:
                self.deathlink_message = "Died from unknown causes"

    async def is_pokemon_recruited(self, ctx: "BizHawkClientContext") -> list[bool]:
        pokedex_size = 493
        pokedex_list = []
        adventure_log_ptr = 0x0B0894
        adventure_log = await bizhawk.read(
            ctx.bizhawk_ctx, [(adventure_log_ptr, 4, self.ram_mem_domain)]
        )
        joined_flag_byte = await bizhawk.read(
            ctx.bizhawk_ctx, [((int.from_bytes(adventure_log[0], "little") & 0xFFFFFF) + 0x44, 62, self.ram_mem_domain)]
        )
        for dex_num in range(pokedex_size):
            pokedex_list.append((int.from_bytes(joined_flag_byte[0], "little") & (1 << dex_num)) != 0)
        return pokedex_list

    async def game_watcher(self, ctx: "BizHawkClientContext") -> None:
        mission_start_id = 1000
        try:
            if ctx.server_seed_name is None:
                return
            if ctx.slot_data is None:
                # logger.info("slot data not initialized")
                return
            # else:
            # logger.info("slot data initialized correctly")
            if not self.seed_verify:
                # Need to figure out where we are putting the seed and then update this
                seed = await bizhawk.read(ctx.bizhawk_ctx, [(0x3DE020, 8, self.ram_mem_domain)])
                seed = seed[0].decode("UTF-8")[0:7]
                seed_name = ctx.server_seed_name[0:7]
                if seed != seed_name:
                    self.logger.info(
                        "ERROR: The ROM you loaded is for a different game of AP. "
                        "Please make sure the host has sent you the correct patch file,"
                        "and that you have opened the correct ROM."
                    )
                    raise bizhawk.ConnectorError("Loaded ROM is for Incorrect lobby.")
                try:
                    if ctx.slot_data["ServerVersion"] != self.client_version:
                        self.logger.info(
                            "The server version is different from the client version. You might still be able to play "
                            "but there may be unsolvable issues that come up."
                        )
                    self.logger.info(
                        "The version the HOST generated from is Pokémon Mystery Dungeon: Explorers of Sky version "
                        + ctx.slot_data["ServerVersion"]
                    )
                except IndexError:
                    self.logger.info(
                        "You are playing on a server version older than 0.3.1 so a server version cannot be found"
                        " OR something else went wrong"
                    )
                except TypeError:
                    self.logger.info(
                        "You are playing on a server version older than 0.3.1 so a server version cannot be found"
                        " OR something else went wrong"
                    )
                except KeyError:
                    self.logger.info(
                        "You are playing on a server version older than 0.3.1 so a server version cannot be found"
                        " OR something else went wrong"
                    )
                self.logger.info(
                    "You are playing on the Archipelago Pokémon Mystery Dungeon: Explorers of Sky CLIENT version "
                    + self.client_version
                )
                self.seed_verify = True

            # TODO: Refactor this so these are all finals
            script_vars_values_addr = 0x2AB9EC  # 0x0202AB9EC
            open_list_total_offset = script_vars_values_addr + 0x197  # $DUNGEON_OPEN_LIST
            conquest_list_total_offset = script_vars_values_addr + 0x1F7  # $DUNGEON_CONQUEST_LIST
            scenario_balance_offset = script_vars_values_addr + 0xB0  # $SCENARIO_BALANCE_FLAG
            performance_progress_offset = script_vars_values_addr + 0x18F  # $PERFORMANCE_PROGRESS_LIST
            scenario_subx_offset = script_vars_values_addr + 0xC0  # $SCENARIO_SUB1
            received_items_offset = script_vars_values_addr + 0xD1  # $CRYSTAL_COLOR_02
            scenario_main_offset = script_vars_values_addr + 0xBC  # $SCENARIO_MAIN
            scenario_main_bitfield_offset = script_vars_values_addr + 0x11C  # $SCENARIO_MAIN_BIT_FLAG
            special_episode_offset = script_vars_values_addr + 0x18C  # $SPECIAL_EPISODE_OPEN
            item_backup_offset = script_vars_values_addr + 0x90  # $ITEM_BACKUP
            dungeon_enter_index_offset = script_vars_values_addr + 0x66  # $DUNGEON_ENTER_INDEX
            scenario_talk_bitfield_offset = script_vars_values_addr + 0x12C  # $SCENARIO_TALK_BIT_FLAG
            event_local_offset = script_vars_values_addr + 0x8C  # $EVENT_LCOAL
            recycle_amount_offset = script_vars_values_addr + 0x2C  # $RECYCLE_COUNT
            pelipper_received_counter_offset = script_vars_values_addr + 0x4  # $CONDITION
            bank_gold_offset = 0x2A5504  # await (self.load_script_variable_raw(0x3D, ctx))
            player_gold_offset = 0x2A54F8
            custom_save_area_offset = 0x3B0000
            mission_status_offset = custom_save_area_offset + 0x4
            relic_shards_offset = custom_save_area_offset + 0x184
            instruments_offset = custom_save_area_offset + 0x185
            death_link_offset = custom_save_area_offset + 0x186
            legendaries_in_rom_offset = custom_save_area_offset + 0x2BF
            death_link_receiver_offset = death_link_offset  # reciever bool
            death_link_sender_offset = death_link_offset + 0x1  # sender bool
            death_link_sky_death_message_offset = death_link_offset + 0x2  # sky death message
            death_link_ally_death_message_offset = death_link_offset + 0x2 + 128  # ally death message
            death_link_ally_name_offset = death_link_offset + 0x2 + 256  # ally death name
            hintable_items_offset = custom_save_area_offset + 0x29A
            main_game_unlocked_offset = custom_save_area_offset + 0x2BB
            spinda_drink_offset = custom_save_area_offset + 0x2B9
            bag_upgrade_offset = custom_save_area_offset + 0x2BC
            # dimensional_scream_info_offset = custom_save_area_offset + 0x2A8
            dungeon_traps_bitfield_offset = custom_save_area_offset + 0x2B8
            sky_peaks_offset = custom_save_area_offset + 0x2BE
            trans_table = {"[": "", "]": "", "~": "", "\\": ""}
            trans_table = str.maketrans(trans_table)
            trans_table.update({0: 32})

            if self.uninitialized:
                # Initialize Item List and Legendary List
                item_list_uninitialized = False
                legendaries_uninitialized = False
                prog_recruit_uninitialized = False
                if not self.item_boxes_collected:
                    item_list_uninitialized = True
                if not self.legendaries_recruited:
                    legendaries_uninitialized = True
                if self.last_prog_recruit == 0:
                    prog_recruit_uninitialized = True
                item_box_ids = [item_table[item_data].id for item_data in item_table_by_groups["Item"]]
                legendary_ids = [item_table[item_data].id for item_data in item_table_by_groups["Legendary"]]
                progressive_recruit_count = 0
                for item in ctx.items_received:
                    if item.item in item_box_ids and item_list_uninitialized:
                        item_data = item_table_by_id[item.item]
                        self.item_boxes_collected += [
                            {"name": item_data.name, "id": item.item, "memory_offset": item_data.memory_offset}
                        ]
                    if item.item in legendary_ids and legendaries_uninitialized:
                        item_data = item_table_by_id[item.item]
                        self.legendaries_recruited += [
                            {"name": item_data.name, "id": item.item, "memory_offset": item_data.memory_offset}
                        ]
                    if item.item == item_table["Progressive Recruitment"].id and prog_recruit_uninitialized:
                        progressive_recruit_count += 1
                        if progressive_recruit_count == 2:
                            # Second Progressive Recruit is Friend Bow
                            new_item_data = item_table["Friend Bow"]
                            self.item_boxes_collected += [
                                {"name": new_item_data.name, "id": new_item_data.id,
                                 "memory_offset": new_item_data.memory_offset}
                            ]
                        elif progressive_recruit_count == 3:
                            # Third Progressive Recruit is Amber Tear
                            new_item_data = item_table["Amber Tear"]
                            self.item_boxes_collected += [
                                {"name": new_item_data.name, "id": new_item_data.id,
                                 "memory_offset": new_item_data.memory_offset}
                            ]
                        elif progressive_recruit_count == 4:
                            # Fourth Progressive Recruit is Golden Mask
                            new_item_data = item_table["Golden Mask"]
                            self.item_boxes_collected += [
                                {"name": new_item_data.name, "id": new_item_data.id,
                                 "memory_offset": new_item_data.memory_offset}
                            ]
                        elif progressive_recruit_count == 5:
                            # Fifth Progressive Recruit is Mystery Part
                            new_item_data = item_table["Mystery Part"]
                            self.item_boxes_collected += [
                                {"name": new_item_data.name, "id": new_item_data.id,
                                 "memory_offset": new_item_data.memory_offset}
                            ]
                        elif progressive_recruit_count == 6:
                            # Sixth Progressive Recruit is Secret Slab
                            new_item_data = item_table["Secret Slab"]
                            self.item_boxes_collected += [
                                {"name": new_item_data.name, "id": new_item_data.id,
                                 "memory_offset": new_item_data.memory_offset}
                            ]

                if prog_recruit_uninitialized:
                    self.last_prog_recruit = progressive_recruit_count
                if item_list_uninitialized:
                    self.item_box_ptr = len(ctx.items_received)

                # Initialize hint location list
                if not self.hint_loc:
                    try:
                        self.hint_loc = ctx.slot_data["HintLocationList"]
                        self.logger.info("hint locations correctly initialized")
                    except IndexError:
                        self.logger.info("hint locations not initialized. Please tell Cryptic if you see this")
                    except TypeError:
                        self.logger.info("hint locations not initialized. Please tell Cryptic if you see this")

                # Initialize general variables:
                self.required_instruments = ctx.slot_data["RequiredInstruments"]
                self.macguffin_unlock_amount = ctx.slot_data["ShardFragmentAmount"]

                # Initialize Deathlink the first pass
                if ctx.slot_data:
                    if "Deathlink" in ctx.slot_data:
                        if ("DeathLink" not in ctx.tags) and ctx.slot_data["Deathlink"]:
                            await ctx.update_death_link(True)
                        elif ("DeathLink" in ctx.tags) and not ctx.slot_data["Deathlink"]:
                            await ctx.update_death_link(False)
                    else:
                        pass
                self.uninitialized = False

            # read the open and conquest lists with the offsets we found
            read_state = await bizhawk.read(
                ctx.bizhawk_ctx,
                [
                    (conquest_list_total_offset, 24, self.ram_mem_domain),  # conquest list in Script_Vars_Values
                    (open_list_total_offset, 24, self.ram_mem_domain),  # open list in Script_Vars_Values
                    (scenario_balance_offset, 1, self.ram_mem_domain),
                    (performance_progress_offset, 5, self.ram_mem_domain),
                    (scenario_subx_offset, 16, self.ram_mem_domain),
                    (received_items_offset, 2, self.ram_mem_domain),
                    (scenario_main_offset, 1, self.ram_mem_domain),
                    (special_episode_offset, 1, self.ram_mem_domain),
                    (scenario_main_bitfield_offset, 8, self.ram_mem_domain),
                    (item_backup_offset, 4, self.ram_mem_domain),
                    (scenario_talk_bitfield_offset + 0x1F, 1, self.ram_mem_domain),
                    (dungeon_enter_index_offset, 2, self.ram_mem_domain),
                    (event_local_offset, 1, self.ram_mem_domain),
                    (death_link_receiver_offset, 1, self.ram_mem_domain),  # reciever bool
                    (death_link_sender_offset, 1, self.ram_mem_domain),  # sender bool
                    (death_link_sky_death_message_offset, 128, self.ram_mem_domain),  # sky death message
                    (death_link_ally_death_message_offset, 128, self.ram_mem_domain),  # ally death message
                    (death_link_ally_name_offset, 18, self.ram_mem_domain),  # ally death name
                    (hintable_items_offset, 0x1E, self.ram_mem_domain),
                    (bank_gold_offset, 4, self.ram_mem_domain),
                    (player_gold_offset, 4, self.ram_mem_domain),
                    (relic_shards_offset, 1, self.ram_mem_domain),
                    (instruments_offset, 1, self.ram_mem_domain),
                    (main_game_unlocked_offset, 1, self.ram_mem_domain),
                    (spinda_drink_offset, 2, self.ram_mem_domain),
                    (scenario_talk_bitfield_offset + 0x1E, 1, self.ram_mem_domain),
                    (bag_upgrade_offset, 1, self.ram_mem_domain),
                    (recycle_amount_offset, 4, self.ram_mem_domain),
                    (pelipper_received_counter_offset, 4, self.ram_mem_domain),
                    (dungeon_traps_bitfield_offset, 1, self.ram_mem_domain),
                    (sky_peaks_offset, 1, self.ram_mem_domain),  # Sky Peaks check
                    # (dimensional_scream_info_offset, 0x51, self.ram_mem_domain),
                    (legendaries_in_rom_offset, 1, self.ram_mem_domain),
                ],
            )
            # make sure we are actually on the start screen before checking items and such
            scenario_main_list = read_state[6]
            main_game_unlocked = int.from_bytes(read_state[23])

            if (main_game_unlocked & 1) == 0:
                for network_item in ctx.items_received:
                    if network_item.item == 700:
                        main_game_unlocked = main_game_unlocked | 0x1
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [(main_game_unlocked_offset, int.to_bytes(main_game_unlocked), self.ram_mem_domain)],
                        )
            if int.from_bytes(scenario_main_list) == 0:
                return
            # is_running = await self.is_game_running(ctx)
            loaded_overlay_group_1 = 0xAFAD4
            overlay_groups = await bizhawk.read(ctx.bizhawk_ctx, [(loaded_overlay_group_1, 8, self.ram_mem_domain)])
            group1 = int.from_bytes(overlay_groups[0][0:4], "little")
            group2 = int.from_bytes(overlay_groups[0][4:8], "little")
            if group2 == 0x2:
                is_running = group1 == 13 or group1 == 14
            else:
                is_running = False
            if not is_running:
                return

            # read the state of the dungeon lists
            open_list: array.array[int] = array.array("i", list(read_state[1]))
            conquest_list: array.array[int] = array.array("i", list(read_state[0]))
            # scenario_balance_byte = array.array("i", list(read_state[2])) # unused
            performance_progress_bitfield: array.array[int] = array.array("i", list(read_state[3]))
            scenario_subx_bitfield: array.array[int] = array.array("i", list(read_state[4]))
            received_index = int.from_bytes(read_state[5])
            special_episode_bitfield = int.from_bytes(read_state[7])
            scenario_main_bitfield_list: array.array[int] = array.array("i", list(read_state[8]))
            # item_backup_bytes: array.array[int] = array.array("i", list(read_state[9])) # unused
            scenario_talk_bitfield_248_list = int.from_bytes(read_state[10])
            event_local_num = int.from_bytes(read_state[12])
            # dungeon_enter_index = int.from_bytes(read_state[11], "little") # unused
            # deathlink_receiver_bit = int.from_bytes(read_state[13]) # unused
            deathlink_sender_bit = int.from_bytes(read_state[14])
            # deathlink_message_from_sky = ""
            # deathlink_ally_death_message = read_state[16].decode("cp1252")
            # deathlink_ally_name = read_state[17].decode("cp1252")
            hintable_items = array.array("i", list(read_state[18]))
            bank_gold_amount = int.from_bytes(read_state[19], "little")
            player_gold_amount = int.from_bytes(read_state[20], "little")
            locs_to_send = set()
            # relic_shards_amount = int.from_bytes(read_state[21]) # unused
            # instruments_amount = int.from_bytes(read_state[22]) # unused

            spinda_drinks_ram = array.array("i", list(read_state[24]))
            scenario_talk_bitfield_240_list = int.from_bytes(read_state[25])
            bag_upgrade_value = int.from_bytes(read_state[26])
            recycle_amount = int.from_bytes(read_state[27], "little")
            pelipper_received_counter = int.from_bytes(read_state[28], "little")
            dungeon_traps_bitfield = int.from_bytes(read_state[29])
            legendaries_recruited_amount = int.from_bytes(read_state[31])

            # Loop for receiving items.
            for i in range(len(ctx.items_received) - received_index):
                # get the item data from our item table
                item_data = item_table_by_id[ctx.items_received[received_index + i].item]
                if "SkyPeak" in item_data.group:
                    if ctx.slot_data["SkyPeakType"] == 1:  # progressive
                        skypeaks_open = count_from_list(ctx, "Progressive Sky Peak")
                        for j in range(skypeaks_open - self.last_skypeak_opened):
                            item_memory_offset = 0x6E + j + self.last_skypeak_opened
                            sig_digit = item_memory_offset // 8
                            non_sig_digit = item_memory_offset % 8
                            if ((open_list[sig_digit] >> non_sig_digit) & 1) == 0:
                                # Since we are writing bytes, we need to add the bit to the specific byte
                                write_byte = open_list[sig_digit] | (1 << non_sig_digit)
                                open_list[sig_digit] = write_byte
                                await bizhawk.write(
                                    ctx.bizhawk_ctx,
                                    [
                                        (open_list_total_offset + sig_digit, int.to_bytes(write_byte),
                                         self.ram_mem_domain),
                                    ],
                                )
                        self.last_skypeak_opened = skypeaks_open
                        # self.skypeaks_open += 1

                    elif ctx.slot_data["SkyPeakType"] == 2:  # all random
                        item_memory_offset = item_data.memory_offset
                        sig_digit = item_memory_offset // 8
                        non_sig_digit = item_memory_offset % 8
                        if ((open_list[sig_digit] >> non_sig_digit) & 1) == 0:
                            # Since we are writing bytes, we need to add the bit to the specific byte
                            write_byte = open_list[sig_digit] | (1 << non_sig_digit)
                            open_list[sig_digit] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (open_list_total_offset + sig_digit, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )

                    elif ctx.slot_data["SkyPeakType"] == 3:  # open all
                        for m in range(10):
                            item_memory_offset = 0x6F + m
                            sig_digit = item_memory_offset // 8
                            non_sig_digit = item_memory_offset % 8
                            if ((open_list[sig_digit] >> non_sig_digit) & 1) == 0:
                                # Since we are writing bytes, we need to add the bit to the specific byte
                                write_byte = open_list[sig_digit] | (1 << non_sig_digit)
                                open_list[sig_digit] = write_byte
                                await bizhawk.write(
                                    ctx.bizhawk_ctx,
                                    [
                                        (
                                            open_list_total_offset + sig_digit,
                                            int.to_bytes(write_byte),
                                            self.ram_mem_domain,
                                        )
                                    ],
                                )

                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                        continue

                    await self.update_received_items(ctx, received_items_offset, received_index, i)

                    await asyncio.sleep(0.1)

                elif item_data.name == "Main Game Unlock":
                    # Main Game unlock trigger happens earlier in the code
                    await self.update_received_items(ctx, received_items_offset, received_index, i)

                elif (
                        ("EarlyDungeons" in item_data.group)
                        or ("LateDungeons" in item_data.group)
                        or ("Dojo Dungeons" in item_data.group)
                        or ("BossDungeons" in item_data.group)
                        or ("ExtraDungeons" in item_data.group)
                        or ("RuleDungeons" in item_data.group)
                        or ("Final Dojo" in item_data.group)
                        or ("Dungeon" in item_data.group)
                ):
                    item_memory_offset = item_data.memory_offset
                    # Since our open list is a byte array and our memory offset is bit based
                    # We have to grab our significant byte digits
                    sig_digit = item_memory_offset // 8
                    non_sig_digit = item_memory_offset % 8
                    if ((open_list[sig_digit] >> non_sig_digit) & 1) == 0:
                        # Since we are writing bytes, we need to add the bit to the specific byte
                        write_byte = open_list[sig_digit] | (1 << non_sig_digit)
                        open_list[sig_digit] = write_byte
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [(open_list_total_offset + sig_digit, int.to_bytes(write_byte), self.ram_mem_domain)],
                        )

                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                    await asyncio.sleep(0.1)
                elif "Special Dungeons" in item_data.group:
                    item_memory_offset = item_data.memory_offset
                    if (special_episode_bitfield >> item_memory_offset & 1) == 0:
                        # Since we are writing bytes, we need to add the bit to the specific byte
                        write_byte = special_episode_bitfield | (1 << item_memory_offset)
                        special_episode_bitfield = write_byte
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [(special_episode_offset, int.to_bytes(write_byte), self.ram_mem_domain)],
                        )
                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Generic" in item_data.group:
                    if item_data.name == "Bag Upgrade":
                        if ((performance_progress_bitfield[0] >> 2) & 1) == 0:
                            write_byte = performance_progress_bitfield[0] | (0x1 << 2)
                            performance_progress_bitfield[0] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )

                        else:
                            if bag_upgrade_value in [0, 1, 2]:
                                write_byte = bag_upgrade_value + 0x1
                                bag_upgrade_value = write_byte
                            elif bag_upgrade_value in [3, 4, 5]:
                                write_byte = 6
                                bag_upgrade_value = write_byte
                            else:
                                write_byte = 7
                                bag_upgrade_value = write_byte

                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (bag_upgrade_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )

                    elif item_data.name == "Secret of the Waterfall":
                        if ((performance_progress_bitfield[3] >> 3) & 1) == 0:
                            write_byte = performance_progress_bitfield[3] | (0x1 << 3)
                            performance_progress_bitfield[3] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        else:
                            await self.add_money(
                                ctx, 500, player_gold_amount, bank_gold_amount, player_gold_offset, bank_gold_offset
                            )
                            self.logger.info("But you already own one so instead you get 500 Poké")

                    elif item_data.name == "Chatot Repellent":
                        if ((performance_progress_bitfield[3] >> 1) & 1) == 0:
                            write_byte = performance_progress_bitfield[3] | (0x1 << 1)
                            performance_progress_bitfield[3] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        else:
                            await self.add_money(
                                ctx, 500, player_gold_amount, bank_gold_amount, player_gold_offset, bank_gold_offset
                            )
                            self.logger.info("But you already own one so instead you get 500 Poké")
                    elif item_data.name == "Sky Jukebox":
                        if ((performance_progress_bitfield[3] >> 2) & 1) == 0:
                            write_byte = performance_progress_bitfield[3] | (0x1 << 2)
                            performance_progress_bitfield[3] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        else:
                            await self.add_money(
                                ctx, 500, player_gold_amount, bank_gold_amount, player_gold_offset, bank_gold_offset
                            )
                            self.logger.info("But you already own one so instead you get 500 Poké")

                    elif item_data.name == "Mystery of the Quicksand":
                        if ((performance_progress_bitfield[3] >> 4) & 1) == 0:
                            write_byte = performance_progress_bitfield[3] | (0x1 << 4)
                            performance_progress_bitfield[3] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        else:
                            await self.add_money(
                                ctx, 500, player_gold_amount, bank_gold_amount, player_gold_offset, bank_gold_offset
                            )
                            self.logger.info("But you already own one so instead you get 500 Poké")

                    elif item_data.name == "Formation Control":
                        write_byte = performance_progress_bitfield[0] | (0x1 << 7)
                        performance_progress_bitfield[0] = write_byte
                        write_byte2 = performance_progress_bitfield[2] | (0x1 << 4)
                        performance_progress_bitfield[2] = write_byte
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [
                                (performance_progress_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                (performance_progress_offset + 0x2, int.to_bytes(write_byte2), self.ram_mem_domain),
                            ],
                        )

                    elif item_data.name == "Mission Reward Eggs":
                        if ((performance_progress_bitfield[3] >> 6) & 1) == 0:
                            write_byte = performance_progress_bitfield[3] | (0x1 << 6)
                            performance_progress_bitfield[3] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        else:
                            await self.add_money(
                                ctx, 500, player_gold_amount, bank_gold_amount, player_gold_offset, bank_gold_offset
                            )
                            self.logger.info("But you already own one so instead you get 500 Poké")

                    elif item_data.name == "Mission Reward Exclusive Items":
                        if ((performance_progress_bitfield[3] >> 7) & 1) == 0:
                            write_byte = performance_progress_bitfield[3] | (0x1 << 7)
                            performance_progress_bitfield[3] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        else:
                            await self.add_money(
                                ctx, 500, player_gold_amount, bank_gold_amount, player_gold_offset, bank_gold_offset
                            )
                            self.logger.info("But you already own one so instead you get 500 Poké")

                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Recruit" in item_data.group:
                    if item_data.name == "Recruitment":
                        write_byte = performance_progress_bitfield[0] | (0x1 << 5)
                        performance_progress_bitfield[0] = write_byte
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [
                                (performance_progress_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                            ],
                        )
                    elif item_data.name == "Recruitment Sensor":
                        write_byte = performance_progress_bitfield[3] | (0x1 << 5)
                        performance_progress_bitfield[3] = write_byte
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [
                                (performance_progress_offset + 0x3, int.to_bytes(write_byte), self.ram_mem_domain),
                            ],
                        )
                    elif item_data.name == "Progressive Evolution":
                        prog_evolution = count_from_list(ctx, item_data.name)
                        for j in range(prog_evolution - self.last_prog_evolution):
                            if j + self.last_prog_evolution == 0:
                                write_byte = performance_progress_bitfield[0] | (0x1 << 6)
                                performance_progress_bitfield[0] = write_byte
                                await bizhawk.write(
                                    ctx.bizhawk_ctx,
                                    [
                                        (performance_progress_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                    ],
                                )
                            else:
                                write_byte = performance_progress_bitfield[1] | (0x1 << 2)
                                performance_progress_bitfield[1] = write_byte
                                await bizhawk.write(
                                    ctx.bizhawk_ctx,
                                    [
                                        (performance_progress_offset + 0x1, int.to_bytes(write_byte), self.ram_mem_domain),
                                    ],
                                )
                        self.last_prog_evolution = prog_evolution

                    elif item_data.name == "Progressive Recruitment":
                        prog_recruit_count = count_from_list(ctx, item_data.name)
                        if prog_recruit_count - self.last_prog_recruit >= 1:
                            # add the progressive recruit items based on the ones we haven't yet added
                            for j in range(prog_recruit_count - self.last_prog_recruit):
                                prog_recruit = j + self.last_prog_recruit + 1  # adding 1 to make it 1 indexed
                                if prog_recruit >= 7:
                                    self.logger.info("Max Recruit reached, not sending any more to rom")
                                elif prog_recruit == 1:
                                    # First progressive Recruit is the ability to Recruit (Recruitment)
                                    write_byte = performance_progress_bitfield[0] | (0x1 << 5)
                                    performance_progress_bitfield[0] = write_byte
                                    await bizhawk.write(
                                        ctx.bizhawk_ctx,
                                        [
                                            (performance_progress_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                        ],
                                    )
                                elif prog_recruit == 2:
                                    # Second Progressive Recruit is Friend Bow
                                    new_item_data = item_table["Friend Bow"]
                                    self.item_boxes_collected += [
                                        {"name": new_item_data.name, "id": new_item_data.id,
                                         "memory_offset": new_item_data.memory_offset}
                                    ]
                                    self.item_box_ptr = received_index + i
                                elif prog_recruit == 3:
                                    # Third Progressive Recruit is Amber Tear
                                    new_item_data = item_table["Amber Tear"]
                                    self.item_boxes_collected += [
                                        {"name": new_item_data.name, "id": new_item_data.id,
                                         "memory_offset": new_item_data.memory_offset}
                                    ]
                                    self.item_box_ptr = received_index + i
                                elif prog_recruit == 4:
                                    # Fourth Progressive Recruit is Golden Mask
                                    new_item_data = item_table["Golden Mask"]
                                    self.item_boxes_collected += [
                                        {"name": new_item_data.name, "id": new_item_data.id,
                                         "memory_offset": new_item_data.memory_offset}
                                    ]
                                    self.item_box_ptr = received_index + i
                                elif prog_recruit == 5:
                                    # Fifth Progressive Recruit is Mystery Part
                                    new_item_data = item_table["Mystery Part"]
                                    self.item_boxes_collected += [
                                        {"name": new_item_data.name, "id": new_item_data.id,
                                         "memory_offset": new_item_data.memory_offset}
                                    ]
                                    self.item_box_ptr = received_index + i
                                elif prog_recruit == 6:
                                    # Sixth Progressive Recruit is Secret Slab
                                    new_item_data = item_table["Secret Slab"]
                                    self.item_boxes_collected += [
                                        {"name": new_item_data.name, "id": new_item_data.id,
                                         "memory_offset": new_item_data.memory_offset}
                                    ]
                                    self.item_box_ptr = received_index + i

                            self.last_prog_recruit = prog_recruit_count

                    else:
                        if received_index + i > self.item_box_ptr:
                            self.item_boxes_collected += [
                                {"name": item_data.name, "id": item_data.id, "memory_offset": item_data.memory_offset}
                            ]
                            self.item_box_ptr = received_index + i

                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Money" in item_data.group:
                    if item_data.classification == ItemClassification.trap:
                        player_gold_amount -= item_data.memory_offset
                        if player_gold_amount < 0:
                            player_gold_amount = 0
                    else:
                        player_gold_amount += item_data.memory_offset
                    # bank_gold_amount += item_data.memory_offset
                    if player_gold_amount > 99999:
                        extra_money = player_gold_amount - 99999
                        player_gold_amount = 99999
                        bank_gold_amount += extra_money
                    if bank_gold_amount > 9999999:
                        bank_gold_amount = 9999999
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (bank_gold_offset, int.to_bytes(bank_gold_amount, 4, "little"), self.ram_mem_domain),
                            (player_gold_offset, int.to_bytes(player_gold_amount, 4, "little"), self.ram_mem_domain),
                        ],
                    )
                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Recycles" in item_data.group:
                    recycle_increment = item_data.memory_offset
                    recycle_amount += recycle_increment
                    if recycle_amount > 99999:
                        recycle_amount = 99999
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (recycle_amount_offset, int.to_bytes(recycle_amount, 4, "little"), self.ram_mem_domain),
                        ],
                    )
                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Rank" in item_data.group:
                    if item_data.name == "Secret Rank":
                        write_byte = performance_progress_bitfield[2] | (0x1 << 6)
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [(performance_progress_offset + 0x2, int.to_bytes(write_byte), self.ram_mem_domain)],
                        )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Macguffin" in item_data.group:
                    if item_data.name == "Relic Fragment Shard":
                        rfs_count = count_from_list(ctx, item_data.name)
                        if rfs_count >= 20:
                            self.logger.info("Max Relic Fragment Shards Reached")
                            rfs_count = 20
                        self.logger.info("The Relic Fragment Shard count from AP is " + str(rfs_count))
                        await bizhawk.write(
                            ctx.bizhawk_ctx,
                            [(relic_shards_offset, int.to_bytes(rfs_count), self.ram_mem_domain)],
                        )
                        await asyncio.sleep(0.1)

                        if rfs_count >= self.macguffin_unlock_amount:
                            item_memory_offset = 0x26  # the location in memory of Hidden Land
                            sig_digit = item_memory_offset // 8
                            non_sig_digit = item_memory_offset % 8
                            if ((open_list[sig_digit] >> non_sig_digit) & 1) == 0:
                                # Since we are writing bytes, we need to add the bit to the specific byte
                                write_byte = open_list[sig_digit] | (1 << non_sig_digit)
                                open_list[sig_digit] = write_byte
                                await bizhawk.write(
                                    ctx.bizhawk_ctx,
                                    [
                                        (
                                            open_list_total_offset + sig_digit,
                                            int.to_bytes(write_byte),
                                            self.ram_mem_domain,
                                        )
                                    ],
                                )

                            await asyncio.sleep(0.1)

                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Item" in item_data.group:
                    if received_index + i <= self.item_box_ptr:
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                        continue
                    else:
                        self.item_boxes_collected += [
                            {"name": item_data.name, "id": item_data.id, "memory_offset": item_data.memory_offset}
                        ]
                        self.item_box_ptr = received_index + i
                        if "Instrument" in item_data.group:
                            # JUST RECOUNT THE INSTRUMENTS GOSH DARN IT

                            # items_received = ctx.items_received
                            instrument_count = count_from_list(ctx, "", item_group="Instrument")
                            # for item in items_received:
                            #    if 526 <= item.item <= 545:
                            #        instrument_count += 1

                            if instrument_count >= 20:
                                self.logger.info("Max Instrument count reached")
                                instrument_count = 20
                            self.instruments_collected = instrument_count
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [(instruments_offset, int.to_bytes(instrument_count), self.ram_mem_domain)],
                            )
                            self.logger.info("The Instrument count from AP is " + str(instrument_count))
                    await self.update_received_items(ctx, received_items_offset, received_index, i)
                elif "Legendary" in item_data.group:
                    self.legendaries_recruited += [
                        {"name": item_data.name, "id": item_data.id, "memory_offset": item_data.memory_offset}
                    ]
                    await self.update_received_items(ctx, received_items_offset, received_index, i)

                elif "Aegis" in item_data.group:
                    if ctx.slot_data["CursedAegisCave"] == 0:
                        aegis_count = count_from_list(ctx, "Progressive Seal")
                        for j in range(aegis_count - self.last_aegis_opened):
                            main_offset_for_seals = 2 + j + self.last_aegis_opened
                            if main_offset_for_seals >= 8:
                                continue
                            if ((scenario_main_bitfield_list[5] >> main_offset_for_seals) & 1) == 0:
                                write_byte = scenario_main_bitfield_list[5] | (0x1 << main_offset_for_seals)
                                scenario_main_bitfield_list[5] = write_byte
                                await bizhawk.write(
                                    ctx.bizhawk_ctx,
                                    [
                                        (scenario_main_bitfield_offset + 0x5, int.to_bytes(write_byte),
                                            self.ram_mem_domain),
                                    ],
                                )
                        self.last_aegis_opened = aegis_count
                    elif ctx.slot_data["CursedAegisCave"] == 1:
                        main_offset_for_seals = item_data.id - 200
                        if ((scenario_main_bitfield_list[5] >> main_offset_for_seals) & 1) == 0:
                            write_byte = scenario_main_bitfield_list[5] | (0x1 << main_offset_for_seals)
                            scenario_main_bitfield_list[5] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (scenario_main_bitfield_offset + 0x5, int.to_bytes(write_byte),
                                        self.ram_mem_domain),
                                ],
                            )

                    await self.update_received_items(ctx, received_items_offset, received_index, i)

                elif "Trap" in item_data.group:
                    if item_data.name in ["Inspiration Strikes!", "Inspiration Strikes!!"]:
                        if ((performance_progress_bitfield[4] >> 0) & 1) == 0:
                            write_byte = performance_progress_bitfield[4] | 0x1
                            performance_progress_bitfield[4] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                    elif item_data.name == "Get Unowned!":
                        if ((performance_progress_bitfield[4] >> 1) & 1) == 0:
                            write_byte = performance_progress_bitfield[4] | (0x1 << 1)
                            performance_progress_bitfield[4] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                    elif item_data.name == "Nap Time!":
                        if ((scenario_main_bitfield_list[0] >> 3) & 1) == 0:
                            write_byte = scenario_main_bitfield_list[0] | (0x1 << 3)
                            scenario_main_bitfield_list[0] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (scenario_main_bitfield_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                    elif item_data.name == "Sentry Duty!":  # 34
                        if ((performance_progress_bitfield[4] >> 2) & 1) == 0:
                            write_byte = performance_progress_bitfield[4] | (0x1 << 2)
                            performance_progress_bitfield[4] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                    elif item_data.name == "Touch Grass":  # 36
                        if ((performance_progress_bitfield[4] >> 4) & 1) == 0:
                            write_byte = performance_progress_bitfield[4] | (0x1 << 4)
                            performance_progress_bitfield[4] = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
                    elif "DungeonTrap" in item_data.group:
                        if (dungeon_traps_bitfield >> item_data.memory_offset) == 0:
                            write_byte = dungeon_traps_bitfield | (0x1 << item_data.memory_offset)
                            dungeon_traps_bitfield = write_byte
                            await bizhawk.write(
                                ctx.bizhawk_ctx,
                                [
                                    (dungeon_traps_bitfield_offset, int.to_bytes(write_byte), self.ram_mem_domain),
                                ],
                            )
                        await self.update_received_items(ctx, received_items_offset, received_index, i)
            # Check for set location flags in dungeon list
            for byte_i, byte in enumerate(conquest_list):
                for j in range(8):
                    if j in self.checked_dungeon_flags[byte_i]:
                        continue  # if the number already exists in the dictionary, it's already been checked. Move on
                    if ((byte >> j) & 1) == 1:  # check if the bit j in each byte is on, meaning dungeon cleared
                        self.checked_dungeon_flags[byte_i] += [j]
                        # Note to self, change the Location table to be a Dictionary, so I don't have to loop
                        bit_number_dung = (byte_i * 8) + j
                        if (ctx.slot_data["Goal"] == 0) and (bit_number_dung == 43):
                            self.goal_complete = True
                            locs_to_send.add(999)
                        elif (ctx.slot_data["Goal"] == 1) and (bit_number_dung == 69):
                            self.goal_complete = True
                            locs_to_send.add(999)
                        elif (ctx.slot_data["Goal"] == 1) and (bit_number_dung == 43):
                            self.dialga_complete = True
                        if bit_number_dung in location_dict_by_id:
                            locs_to_send.add(location_dict_by_id[bit_number_dung].id)

            # retrieves the list of all pokemon recruited and checks if a pokemon needs to sent as a check
            is_recruited = await self.is_pokemon_recruited(ctx)
            for p in range(493):
                if p in self.checked_pokemon_flags:
                    continue
                if is_recruited[p]:
                    self.checked_pokemon_flags += p
                    locs_to_send.add(location_dict_by_id[p + rea_start_id - 1].id)

            # Check for set location flags in general bitfield
            for byte_m, byte in enumerate(scenario_subx_bitfield):
                subx_start_id = 300
                for k in range(8):
                    if k in self.checked_general_flags[byte_m]:
                        continue
                    if ((byte >> k) & 1) == 1:
                        self.checked_general_flags[byte_m] += [k]
                        bit_number_gen = (byte_m * 8) + k + subx_start_id
                        if bit_number_gen in location_dict_by_id:
                            locs_to_send.add(location_dict_by_id[bit_number_gen].id)

            # 3 = 251 send check for mission, 4 = 252 outlaw, 5 = 253 normal missions
            if ((scenario_talk_bitfield_248_list >> 5) & 1) == 1:  # if normal mission
                # read dungeon enter index
                mission_status_read = await bizhawk.read(
                    ctx.bizhawk_ctx, [(mission_status_offset, 384, self.ram_mem_domain)]
                )
                mission_status = array.array("i", list(mission_status_read[0]))
                for i in range(192):
                    if i not in location_dict_by_start_id:
                        continue
                    if "Mission" in location_dict_by_start_id[i].group:
                        # location_name = location_dict_by_start_id[i].name # unused
                        location_id = location_dict_by_start_id[i].id
                        # dungeons_complete = dungeon_missions_dict[location_name]
                        current_missions_completed = mission_status[2 * i]

                        if "Early" in location_dict_by_start_id[i].group:
                            for k in range(current_missions_completed):
                                if k < ctx.slot_data["EarlyMissionsAmount"]:
                                    locs_to_send.add(location_id + mission_start_id + (100 * location_id) + k)
                                    # dungeon_missions_dict[location_name] += 1
                                    # location.id + mission_start_id + (100 * i) + j`

                        elif "Late" in location_dict_by_start_id[i].group:
                            for k in range(current_missions_completed):
                                if k < ctx.slot_data["LateMissionsAmount"]:
                                    locs_to_send.add(location_id + mission_start_id + (100 * location_id) + k)
                                    # dungeon_missions_dict[location_name] += 1
                                    # location.id + mission_start_id + (100 * i) + j

                scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xDF
                await bizhawk.write(
                    ctx.bizhawk_ctx,
                    [
                        (
                            scenario_talk_bitfield_offset + 0x1F,
                            int.to_bytes(scenario_talk_bitfield_248_list),
                            self.ram_mem_domain,
                        ),
                    ],
                )
                await asyncio.sleep(0.1)
            elif ((scenario_talk_bitfield_248_list >> 4) & 1) == 1:  # if outlaw mission
                # read dungeon enter index
                mission_status_read = await bizhawk.read(
                    ctx.bizhawk_ctx, [(mission_status_offset, 384, self.ram_mem_domain)]
                )
                mission_status = array.array("i", list(mission_status_read[0]))
                # checking every dungeon
                for i in range(192):
                    # check to make sure it's the dungeon start not a random place in the dungeon
                    if i not in location_dict_by_start_id:
                        continue
                    # Make sure the dungeon we are checking has missions
                    if "Mission" in location_dict_by_start_id[i].group:
                        # location_name = location_dict_by_start_id[i].name # unused
                        location_id = location_dict_by_start_id[i].id
                        # grab the current status of the dungeon outlaws
                        # dungeons_complete = dungeon_outlaws_dict[location_name]
                        # grab from rom how many missions are complete for the specified dungeon
                        current_missions_completed = mission_status[2 * i + 1]

                        if "Early" in location_dict_by_start_id[i].group:
                            for k in range(current_missions_completed):
                                if k < ctx.slot_data["EarlyOutlawsAmount"]:
                                    locs_to_send.add(location_id + mission_start_id + 50 + (100 * location_id) + k)
                                    # dungeon_outlaws_dict[location_name] += 1
                                    # location.id + mission_start_id + (100 * i) + j`
                        elif "Late" in location_dict_by_start_id[i].group:
                            for k in range(current_missions_completed):
                                if k < ctx.slot_data["LateOutlawsAmount"]:
                                    locs_to_send.add(location_id + mission_start_id + 50 + (100 * location_id) + k)
                                    # dungeon_outlaws_dict[location_name] += 1
                                    # location.id + mission_start_id + (100 * i) + j

                scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xEF
                await bizhawk.write(
                    ctx.bizhawk_ctx,
                    [
                        (
                            scenario_talk_bitfield_offset + 0x1F,
                            int.to_bytes(scenario_talk_bitfield_248_list),
                            self.ram_mem_domain,
                        ),
                    ],
                )
                await asyncio.sleep(0.1)

            hints_to_send = []

            try:
                for i in range(10):
                    if hintable_items[i] == 1:
                        k = i + 310
                        if k not in self.hints_hinted:
                            self.hints_hinted.append(k)
                            hints_to_send += [k]
                for m in range(20):
                    if hintable_items[m + 10] == 1:
                        j = self.hint_loc[m]
                        if j not in self.hints_hinted:
                            self.hints_hinted.append(j)
                            hints_to_send += [j]

                await ctx.send_msgs([{"cmd": "LocationScouts", "locations": hints_to_send, "create_as_hint": 2}])
                self.hint_issue = False

            except IndexError:
                if not self.hint_issue:
                    self.logger.info("Cannot send hint, list issue")
                    self.hint_issue = True
            except TypeError:
                if not self.hint_issue:
                    self.logger.info("Cannot send hint, Type Error issue")
                    self.hint_issue = True

            # Send locations if there are any to send.

            if "DeathLink" in ctx.tags and ctx.last_death_link + 1 < time.time():
                if (self.outside_deathlink == 0) and ((deathlink_sender_bit & 1) == 1):
                    deathlink_message_from_sky = read_state[15].decode("cp1252").split(chr(0))[0]
                    deathlink_message_from_sky = re.sub(r"\[.*?]", "", deathlink_message_from_sky)
                    lappyint = self.random.randint(1, 100)
                    # deathlink_message_from_sky = deathlink_message_from_sky.replace("byan", "by an")
                    if lappyint <= 20:
                        death_string_list = self.random.sample(death_message_list, k=1, counts=death_message_weights)
                        death_string = death_string_list[0].death_string
                        await ctx.send_death(f"{ctx.player_names[ctx.slot]}{death_string}")
                    else:
                        await ctx.send_death(f"{ctx.player_names[ctx.slot]}{deathlink_message_from_sky}")
                await bizhawk.write(ctx.bizhawk_ctx, [(death_link_sender_offset, int.to_bytes(0), self.ram_mem_domain)])
                await asyncio.sleep(0.1)
            if self.outside_deathlink != 0:
                write_message = (
                    str(self.deathlink_message).translate(trans_table).split(chr(0))[0].encode("cp1252")[0:128]
                )
                write_message2 = (
                    f"[CS:N]{str(self.deathlink_sender).translate(trans_table).split(chr(0))[0][0:18]}[CR]".encode(
                        "cp1252"
                    )
                )
                await bizhawk.write(
                    ctx.bizhawk_ctx,
                    [
                        (death_link_ally_death_message_offset, write_message, self.ram_mem_domain),
                        (death_link_ally_name_offset, write_message2, self.ram_mem_domain),
                        (death_link_receiver_offset, int.to_bytes(1), self.ram_mem_domain),
                    ],
                )
                self.outside_deathlink -= 1

            # Check for opening Dark Crater
            if (self.instruments_collected >= self.required_instruments) and self.dialga_complete:
                item_memory_offset = 0x43  # the location in memory of Dark Crater
                sig_digit = item_memory_offset // 8
                non_sig_digit = item_memory_offset % 8
                if ((open_list[sig_digit] >> non_sig_digit) & 1) == 0:
                    # Since we are writing bytes, we need to add the bit to the specific byte
                    write_byte = open_list[sig_digit] | (1 << non_sig_digit)
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [(open_list_total_offset + sig_digit, int.to_bytes(write_byte), self.ram_mem_domain)],
                    )
                    await asyncio.sleep(0.1)

            # Sending item boxes on Event Divide
            if ((performance_progress_bitfield[4] >> 3) & 1) == 0:  # if we are not currently dealing with items
                if self.item_boxes_collected and (pelipper_received_counter < len(self.item_boxes_collected)):
                    self.send_next_box = True
                    # I have an item in my list, add it to the queue and set the performance progress list to true

            else:  # if we are dealing with items
                if (
                        self.item_boxes_collected
                        and (pelipper_received_counter < len(self.item_boxes_collected))
                        and (((scenario_talk_bitfield_248_list >> 2) & 1) == 1)
                ):
                    self.send_next_box = True
                    # I have an item in my list and pelipper is already done with the item in the queue,
                    # so add another item to queue and set performance progress to true

                elif ((scenario_talk_bitfield_248_list >> 2) & 1) == 1:
                    # I don't have items in my list and lappy is done with the item,
                    # add a null to the queue and set performance progress to true
                    self.send_next_box = False
                    write_byte = performance_progress_bitfield[4] | (0x1 << 3)
                    scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFB
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (item_backup_offset, [0, 0], self.ram_mem_domain),
                            (item_backup_offset + 0x2, [0, 0], self.ram_mem_domain),
                            (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                            (
                                scenario_talk_bitfield_offset + 0x1F,
                                int.to_bytes(scenario_talk_bitfield_248_list),
                                self.ram_mem_domain,
                            ),
                        ],
                    )
                    await asyncio.sleep(0.1)

            if self.send_next_box:
                item_data = self.item_boxes_collected[pelipper_received_counter]
                if item_data["name"] in item_table_by_groups["Single"]:
                    write_byte = performance_progress_bitfield[4] | (0x1 << 3)
                    performance_progress_bitfield[4] = write_byte
                    write_byte2 = [item_data["memory_offset"] % 256, item_data["memory_offset"] // 256]
                    scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFB
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (item_backup_offset, write_byte2, self.ram_mem_domain),
                            (
                                item_backup_offset + 0x2,
                                int.to_bytes(0, byteorder="little", length=2),
                                self.ram_mem_domain,
                            ),
                            (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                            (
                                scenario_talk_bitfield_offset + 0x1F,
                                int.to_bytes(scenario_talk_bitfield_248_list),
                                self.ram_mem_domain,
                            ),
                        ],
                    )
                    await asyncio.sleep(0.1)
                elif item_data["name"] in item_table_by_groups["Multi"]:
                    write_byte = performance_progress_bitfield[4] | (0x1 << 3)
                    performance_progress_bitfield[4] = write_byte
                    write_byte2 = [item_data["memory_offset"] % 256, item_data["memory_offset"] // 256]
                    scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFB
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (item_backup_offset, write_byte2, self.ram_mem_domain),
                            (
                                item_backup_offset + 0x2,
                                int.to_bytes(5, byteorder="little", length=2),
                                self.ram_mem_domain,
                            ),
                            (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                            (
                                scenario_talk_bitfield_offset + 0x1F,
                                int.to_bytes(scenario_talk_bitfield_248_list),
                                self.ram_mem_domain,
                            ),
                        ],
                    )
                    await asyncio.sleep(0.1)
                elif item_data["name"] in item_table_by_groups["Instrument"]:
                    instrument_count = count_from_list(ctx, "", "Instrument")
                    # Make sure we don't overflow
                    if instrument_count >= 20:
                        instrument_count = 20

                    write_byte = performance_progress_bitfield[4] | (0x1 << 3)
                    performance_progress_bitfield[4] = write_byte
                    write_byte2 = [item_data["memory_offset"] % 256, item_data["memory_offset"] // 256]
                    scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFB

                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (item_backup_offset, write_byte2, self.ram_mem_domain),
                            (
                                item_backup_offset + 0x2,
                                int.to_bytes(0, byteorder="little", length=2),
                                self.ram_mem_domain,
                            ),
                            (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                            (
                                scenario_talk_bitfield_offset + 0x1F,
                                int.to_bytes(scenario_talk_bitfield_248_list),
                                self.ram_mem_domain,
                            ),
                            (instruments_offset, int.to_bytes(instrument_count), self.ram_mem_domain),
                        ],
                    )
                    await asyncio.sleep(0.1)

                elif item_data["name"] in item_table_by_groups["Exclusive"]:
                    write_byte = performance_progress_bitfield[4] | (0x1 << 3)
                    performance_progress_bitfield[4] = write_byte

                    write_byte3 = [item_data["memory_offset"] % 256, item_data["memory_offset"] // 256]

                    write_byte2 = [0x16C % 256, 0x16C // 256]
                    scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFB
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (item_backup_offset, write_byte2, self.ram_mem_domain),
                            (item_backup_offset + 0x2, write_byte3, self.ram_mem_domain),
                            (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                            (
                                scenario_talk_bitfield_offset + 0x1F,
                                int.to_bytes(scenario_talk_bitfield_248_list),
                                self.ram_mem_domain,
                            ),
                        ],
                    )
                    await asyncio.sleep(0.1)
                elif item_data["name"] in item_table_by_groups["Box"]:
                    write_byte = performance_progress_bitfield[4] | (0x1 << 3)
                    performance_progress_bitfield[4] = write_byte

                    write_byte2 = [item_data["memory_offset"] % 256, item_data["memory_offset"] // 256]

                    loot_table = lootbox_table[item_data["name"]]

                    items_in_box = list(loot_table)
                    loot_chosen = loot_table[self.random.choice(seq=items_in_box)]
                    write_byte3 = [loot_chosen % 256, loot_chosen // 256]
                    scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFB
                    await bizhawk.write(
                        ctx.bizhawk_ctx,
                        [
                            (item_backup_offset, write_byte2, self.ram_mem_domain),
                            (item_backup_offset + 0x2, write_byte3, self.ram_mem_domain),
                            (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                            (
                                scenario_talk_bitfield_offset + 0x1F,
                                int.to_bytes(scenario_talk_bitfield_248_list),
                                self.ram_mem_domain,
                            ),
                        ],
                    )
                    await asyncio.sleep(0.1)
                self.send_next_box = False

            # if performance progress 37 is off, and we have a legendary to recruit, turn 37 on
            if (
                    (((performance_progress_bitfield[4] >> 5) & 1) == 0)
                    and event_local_num != 22
                    and legendaries_recruited_amount < len(self.legendaries_recruited)
            ):
                write_byte = performance_progress_bitfield[4] | (0x1 << 5)
                performance_progress_bitfield[4] = write_byte

                await bizhawk.write(
                    ctx.bizhawk_ctx,
                    [
                        (performance_progress_offset + 0x4, int.to_bytes(write_byte), self.ram_mem_domain),
                    ],
                )
                await asyncio.sleep(0.1)

            # if Scenario Talk 249 is on, edit event local with the index of the next legendary and then turn off
            # performance progress 37
            if (
                    (((scenario_talk_bitfield_248_list >> 1) & 1) == 1)
                    and event_local_num == 22
                    and legendaries_recruited_amount < len(self.legendaries_recruited)
            ):
                item_data = self.legendaries_recruited[legendaries_recruited_amount]
                legendaries_recruited_amount += 1
                write_byte2 = item_data["memory_offset"]
                scenario_talk_bitfield_248_list = scenario_talk_bitfield_248_list & 0xFD
                await bizhawk.write(
                    ctx.bizhawk_ctx,
                    [
                        (event_local_offset, int.to_bytes(write_byte2), self.ram_mem_domain),
                        (
                            scenario_talk_bitfield_offset + 0x1F,
                            int.to_bytes(scenario_talk_bitfield_248_list),
                            self.ram_mem_domain,
                        ),
                        (legendaries_in_rom_offset, int.to_bytes(legendaries_recruited_amount), self.ram_mem_domain),
                    ],
                )
                await asyncio.sleep(0.1)

            # Check for Spinda flag and release the spinda checks based on the amount in ram
            if ((scenario_talk_bitfield_240_list >> 7) & 1) == 1:
                spinda_events_start_id = 900

                for spindaid in range(spinda_drinks_ram[0] - self.last_spinda_checked):
                    locs_to_send.add(spinda_events_start_id + spindaid + self.last_spinda_checked)
                spinda_drinks_start_id = 920
                for spindaid in range(spinda_drinks_ram[1] - self.last_spinda_event_checked):
                    locs_to_send.add(spinda_drinks_start_id + spindaid + self.last_spinda_checked)
                self.last_spinda_checked = spinda_drinks_ram[0]
                self.last_spinda_event_checked = spinda_drinks_ram[1]
                scenario_talk_bitfield_240_list = scenario_talk_bitfield_240_list & 0x7F

                await bizhawk.write(
                    ctx.bizhawk_ctx,
                    [
                        (
                            scenario_talk_bitfield_offset + 0x1E,
                            int.to_bytes(scenario_talk_bitfield_240_list),
                            self.ram_mem_domain,
                        ),
                    ],
                )

            # send the locations checked to the server
            await ctx.check_locations(locs_to_send)

            await asyncio.sleep(0.1)

            # Check for finishing the game and send the goal to the server
            if not ctx.finished_game and self.goal_complete:
                await ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

        except bizhawk.RequestFailedError:
            # Exit handler and return to main loop to reconnect.
            pass
        except bizhawk.ConnectorError:
            pass

    async def is_game_running(self, ctx: "BizHawkClientContext") -> bool:
        loaded_overlay_group_1 = 0xAF234
        overlay_groups = await bizhawk.read(ctx.bizhawk_ctx, [(loaded_overlay_group_1, 8, self.ram_mem_domain)])
        group1 = int.from_bytes(overlay_groups[0][0:4], "little")
        group2 = int.from_bytes(overlay_groups[0][4:8], "little")
        if group2 == 0x2:
            return group1 == 13 or group1 == 14
        return False

    async def add_money(
            self,
            ctx: "BizHawkClientContext",
            money,
            player_gold_amount,
            bank_gold_amount,
            player_gold_offset,
            bank_gold_offset,
    ):
        player_gold_amount += money
        # bank_gold_amount += item_data.memory_offset
        if player_gold_amount > 99999:
            extra_money = player_gold_amount - 99999
            player_gold_amount = 99999
            bank_gold_amount += extra_money
        if bank_gold_amount > 9999999:
            bank_gold_amount = 9999999
        await bizhawk.write(
            ctx.bizhawk_ctx,
            [
                (bank_gold_offset, int.to_bytes(bank_gold_amount, 4, "little"), self.ram_mem_domain),
                (player_gold_offset, int.to_bytes(player_gold_amount, 4, "little"), self.ram_mem_domain),
            ],
        )
