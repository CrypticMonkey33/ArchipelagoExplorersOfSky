from BaseClasses import Location
from .rom_type_definitions import subx_table
from .pokemon import pokemon_info

rea_start_id = 15000


class LocationData:
    name: str = ""
    classification: str = ""
    # dungeon_length: int = 1
    id: int = -1
    dungeon_start_id: int = -1
    group: list[str] = [""]
    recruit_rate: int = 0.0

    def __init__(self, classification, name, id, group=None, dungeon_start_id=-1):
        if group is None:
            group = [""]
        self.name = name
        self.classification = classification
        self.id = id
        self.dungeon_start_id = dungeon_start_id
        self.group = group


class EOSLocation(Location):
    game: str = "Pokémon Mystery Dungeon: Explorers of Sky"


def get_location_table_by_groups() -> dict[str, set[str]]:
    # groups: Set[str] = set()
    new_dict: dict[str, set[str]] = {}
    for location_name, location_data in location_table.items():
        if location_data.group:
            for group in location_data.group:
                # groups.add(group)
                if group in new_dict:
                    new_dict[group].add(location_name)
                else:
                    test_set = set("")
                    test_set.add(location_name)
                    new_dict.update({group: test_set})

    return new_dict


def get_subx_table() -> list[LocationData]:
    new_list: list[LocationData] = []
    subx_start_id = 300
    for item in subx_table:
        if item.flag_definition == "Unused" or item.default_item == "ignore":
            continue
        new_location = LocationData(
            classification=item.classification,
            name=item.flag_definition,
            id=subx_start_id + item.bitfield_bit_number,
            group=["SubX"],
        )
        new_list.append(new_location)

    return new_list


def get_pokemon_table() -> list[LocationData]:
    new_list: list[LocationData] = []
    start_id = rea_start_id  # random number to change later
    for i in range(len(pokemon_info)):
        new_location = LocationData(
            classification="Pokemon",
            name=pokemon_info[i][0],
            id=start_id + i,
            group=pokemon_info[i][2],
        )
        new_list.append(new_location)
    return new_list


def get_mission_location_table() -> list[LocationData]:
    mission_start_id = 1000
    new_list: list[LocationData] = []

    for location in eos_location_table:
        loc_temp_name = location.name[:-8]
        if loc_temp_name == "Beach Cave" and "Mission" in location.group:

            for j in range(50):
                location_name: str = f"{loc_temp_name} Mission {j + 1}"
                location_id = location.id + mission_start_id + (100 * location.id) + j
                new_list.append(LocationData("Mission", location_name, location_id))
            for j in range(50):
                location_name = f"{loc_temp_name} Outlaw {j + 1}"
                location_id = location.id + mission_start_id + (100 * location.id) + j + 50
                new_list.append(LocationData("Outlaw", location_name, location_id))

        elif location.classification == "EarlyDungeonComplete" and "Mission" in location.group:
            for j in range(31):
                location_name = f"{loc_temp_name} Mission {j + 1}"
                location_id = location.id + mission_start_id + (100 * location.id) + j
                new_list.append(LocationData("Mission", location_name, location_id))

            for j in range(31):
                location_name = f"{loc_temp_name} Outlaw {j + 1}"
                location_id = location.id + mission_start_id + (100 * location.id) + j + 50
                new_list.append(LocationData("Outlaw", location_name, location_id))

        elif "Mission" in location.group and (
            location.classification == "LateDungeonComplete" or location.classification == "BossDungeonComplete"
        ):
            for j in range(31):
                location_name = f"{loc_temp_name} Mission {j + 1}"
                location_id = location.id + mission_start_id + (100 * location.id) + j
                new_list.append(LocationData("Mission", location_name, location_id))

            for j in range(31):
                location_name = f"{loc_temp_name} Outlaw {j + 1}"
                location_id = location.id + mission_start_id + (100 * location.id) + j + 50
                new_list.append(LocationData("Outlaw", location_name, location_id))

    return new_list


subx_location_list = get_subx_table()
subx_location_dict = {location.name: location for location in subx_location_list}

pokemon_location_list = get_pokemon_table()
pokemon_location_dict = {location.name: location for location in pokemon_location_list}

eos_location_table: list[LocationData] = [
    LocationData("EarlyDungeonComplete", "Beach Cave Cleared", 2, ["Mission", "Early"], 1),
    LocationData("EarlyDungeonComplete", "Drenched Bluff Cleared", 3, ["Mission", "Early"], 3),
    LocationData("EarlyDungeonComplete", "Mt. Bristle Cleared", 5, ["Mission", "Early"], 4),  # 2 subareas
    LocationData("EarlyDungeonComplete", "Waterfall Cave Cleared", 6, ["Mission", "Early"], 6),
    LocationData("EarlyDungeonComplete", "Apple Woods Cleared", 7, ["Mission", "Early"], 7),
    LocationData("EarlyDungeonComplete", "Craggy Coast Cleared", 8, ["Mission", "Early"], 8),
    LocationData("EarlyDungeonComplete", "Side Path Cleared", 9, ["Mission", "Early"], 9),
    LocationData("EarlyDungeonComplete", "Mt. Horn Cleared", 10, ["Mission", "Early"], 10),
    LocationData("EarlyDungeonComplete", "Rock Path Cleared", 11, ["Mission", "Early"], 11),
    LocationData("EarlyDungeonComplete", "Foggy Forest Cleared", 12, ["Mission", "Early"], 12),
    LocationData("EarlyDungeonComplete", "Forest Path Cleared", 13, ["Mission", "Early"], 13),
    LocationData("EarlyDungeonComplete", "Steam Cave Cleared", 16, ["Mission", "Early"], 14),  # 3 subareas
    LocationData("EarlyDungeonComplete", "Amp Plains Cleared", 19, ["Mission", "Early"], 17),  # 3 subareas
    LocationData("EarlyDungeonComplete", "Northern Desert Cleared", 20, ["Mission", "Early"], 20),
    LocationData("EarlyDungeonComplete", "Quicksand Cave Cleared", 23, ["Mission", "Early"], 21),  # 3 subareas
    LocationData("EarlyDungeonComplete", "Crystal Cave Cleared", 24, ["Mission", "Early"], 24),
    LocationData("EarlyDungeonComplete", "Crystal Crossing Cleared", 26, ["Mission", "Early"], 25),  # 2 subareas
    LocationData("EarlyDungeonComplete", "Chasm Cave Cleared", 27, ["Mission", "Early"], 27),
    LocationData("EarlyDungeonComplete", "Dark Hill Cleared", 28, ["Mission", "Early"], 28),
    LocationData("EarlyDungeonComplete", "Sealed Ruin Cleared", 31, ["Mission", "Early"], 29),  # 3 subareas
    LocationData("EarlyDungeonComplete", "Dusk Forest Cleared", 32, ["Mission", "Early"], 32),
    LocationData("EarlyDungeonComplete", "Deep Dusk Forest Cleared", 33, ["Mission", "Early"], 33),
    LocationData("EarlyDungeonComplete", "Treeshroud Forest Cleared", 34, ["Mission", "Early"], 34),
    LocationData("EarlyDungeonComplete", "Brine Cave Cleared", 37, ["Mission", "Early"], 35),  # 3 subareas
    LocationData("BossDungeonComplete", "Hidden Land Cleared", 40, ["Mission", "Boss", "Late"], 38),  # 3 subareas
    LocationData("BossDungeonComplete", "Temporal Tower Cleared", 43, ["Mission", "Boss", "Late"], 41),  # 3 subareas
    LocationData("LateDungeonComplete", "Mystifying Forest Cleared", 45, ["Mission", "Late"], 44),  # start of extra levels
    LocationData("LateDungeonComplete", "Blizzard Island Cleared", 46, ["Mission", "Late"], 46),
    LocationData("LateDungeonComplete", "Crevice Cave Cleared", 49, ["Mission", "Late"], 47),  # 3 subareas
    LocationData("LateDungeonComplete", "Surrounded Sea Cleared", 50, ["Mission", "Late"], 50),
    LocationData("LateDungeonComplete", "Miracle Sea Cleared", 52, ["Mission", "Late"], 51),  # 3 subareas
    LocationData("LateDungeonComplete", "Ice Aegis Cave Cleared", 54, ["Late", "Aegis", "Optional"], 54),
    LocationData("LateDungeonComplete", "Regice Chamber Cleared", 55, ["Late", "Aegis", "Optional"], 55),
    LocationData("LateDungeonComplete", "Rock Aegis Cave Cleared", 56, ["Late", "Aegis", "Optional"], 56),
    LocationData("LateDungeonComplete", "Regirock Chamber Cleared", 57, ["Late", "Aegis", "Optional"], 57),
    LocationData("LateDungeonComplete", "Steel Aegis Cave Cleared", 58, ["Late", "Aegis", "Optional"], 58),
    LocationData("LateDungeonComplete", "Registeel Chamber Cleared", 59, ["Late", "Aegis", "Optional"], 59),
    LocationData("LateDungeonComplete", "Aegis Cave Pit Cleared", 60, ["Late", "Aegis", "Optional"], 60),
    LocationData("LateDungeonComplete", "Regigigas Chamber Cleared", 61, ["Late", "Aegis", "Optional"], 61),
    LocationData("LateDungeonComplete", "Mt. Travail Cleared", 62, ["Mission", "Late"], 62),
    LocationData("LateDungeonComplete", "The Nightmare Cleared", 63, ["Mission", "Late"], 63),
    LocationData("LateDungeonComplete", "Spacial Rift Cleared", 66, ["Mission", "Late"], 64),  # 3 subareas
    LocationData("BossDungeonComplete", "Dark Crater Cleared", 69, ["Boss"], 67),  # 3 subareas
    LocationData("LateDungeonComplete", "Concealed Ruins Cleared", 70, ["Mission", "Late"], 70),  # 2 subareas
    LocationData("LateDungeonComplete", "Marine Resort Cleared", 72, ["Mission", "Late"], 72),
    LocationData("LateDungeonComplete", "Bottomless Sea Cleared", 73, ["Mission", "Late"], 73),  # 2 subareas
    LocationData("LateDungeonComplete", "Shimmer Desert Cleared", 75, ["Mission", "Late"], 75),  # 2 subareas
    LocationData("LateDungeonComplete", "Mt. Avalanche Cleared", 77, ["Mission", "Late"], 77),  # 2 subareas
    LocationData("LateDungeonComplete", "Giant Volcano Cleared", 79, ["Mission", "Late"], 79),  # 2 subareas
    LocationData("LateDungeonComplete", "World Abyss Cleared", 81, ["Mission", "Late"], 81),  # 2 subareas
    LocationData("LateDungeonComplete", "Sky Stairway Cleared", 83, ["Mission", "Late"], 83),  # 2 subareas
    LocationData("LateDungeonComplete", "Mystery Jungle Cleared", 85, ["Mission", "Late"], 85),  # 2 subareas
    LocationData("EarlyDungeonComplete", "Serenity River Cleared", 87, ["Mission", "Early"], 87),
    LocationData("EarlyDungeonComplete", "Landslide Cave Cleared", 88, ["Mission", "Early"], 88),
    LocationData("EarlyDungeonComplete", "Lush Prairie Cleared", 89, ["Mission", "Early"], 89),
    LocationData("EarlyDungeonComplete", "Tiny Meadow Cleared", 90, ["Mission", "Early"], 90),
    LocationData("EarlyDungeonComplete", "Labyrinth Cave Cleared", 91, ["Mission", "Early"], 91),
    LocationData("EarlyDungeonComplete", "Oran Forest Cleared", 92, ["Mission", "Early"], 92),
    LocationData("LateDungeonComplete", "Lake Afar Cleared", 93, ["Mission", "Late"], 93),
    LocationData("LateDungeonComplete", "Happy Outlook Cleared", 94, ["Mission", "Late"], 94),
    LocationData("LateDungeonComplete", "Mt. Mistral Cleared", 95, ["Mission", "Late"], 95),
    LocationData("LateDungeonComplete", "Shimmer Hill Cleared", 96, ["Mission", "Late"], 96),
    LocationData("LateDungeonComplete", "Lost Wilderness Cleared", 97, ["Mission", "Late"], 97),
    LocationData("LateDungeonComplete", "Midnight Forest Cleared", 98, ["Mission", "Late"], 98),
    LocationData("RuleDungeonComplete", "Zero Isle North Cleared", 99, ["Rule"], 99),
    LocationData("RuleDungeonComplete", "Zero Isle East Cleared", 100, ["Rule"], 100),
    LocationData("RuleDungeonComplete", "Zero Isle West Cleared", 101, ["Rule"], 101),
    LocationData("RuleDungeonComplete", "Zero Isle South Cleared", 102, ["Rule"], 102),
    LocationData("RuleDungeonComplete", "Zero Isle Center Cleared", 103, ["Rule"], 103),
    LocationData("RuleDungeonComplete", "Destiny Tower Cleared", 104, ["Rule"], 104),
    LocationData("RuleDungeonComplete", "Oblivion Forest Cleared", 107, ["Rule"],107),
    LocationData("RuleDungeonComplete", "Treacherous Waters Cleared", 108, ["Rule"], 108),
    LocationData("RuleDungeonComplete", "Southeastern Islands Cleared", 109, ["Rule"], 109),
    LocationData("RuleDungeonComplete", "Inferno Cave Cleared", 110, ["Rule"], 110),
    LocationData("LateDungeonComplete", "1st Station Pass Cleared", 111, ["Mission", "Late", "Station"], 111),  # 12 subareas
    LocationData("LateDungeonComplete", "2nd Station Pass Cleared", 112, ["Mission", "Late", "Station"], 112),
    LocationData("LateDungeonComplete", "3rd Station Pass Cleared", 113, ["Mission", "Late", "Station"], 113),
    LocationData("LateDungeonComplete", "4th Station Pass Cleared", 114, ["Mission", "Late", "Station"], 114),
    LocationData("LateDungeonComplete", "5th Station Pass Cleared", 115, ["Mission", "Late", "Station"], 115),
    LocationData("LateDungeonComplete", "6th Station Pass Cleared", 116, ["Mission", "Late", "Station"], 116),
    LocationData("LateDungeonComplete", "7th Station Pass Cleared", 117, ["Mission", "Late", "Station"], 117),
    LocationData("LateDungeonComplete", "8th Station Pass Cleared", 118, ["Mission", "Late", "Station"], 118),
    LocationData("LateDungeonComplete", "9th Station Pass Cleared", 119, ["Mission", "Late", "Station"], 119),
    LocationData("LateDungeonComplete", "Sky Peak Summit Pass Cleared", 120, ["Mission", "Late", "Station"], 120),
    LocationData("LateDungeonComplete", "5th Station Clearing Cleared", 121, ["Late", "Station"], 121),
    LocationData("LateDungeonComplete", "Sky Peak Summit Cleared", 122, ["Late", "Station"], 122),
    # Special Episode Dungeons
    LocationData("SpecialDungeonComplete", "SE Deep Star Cave Cleared", 125, ["Special"], 123),
    LocationData("SpecialDungeonComplete", "SE Star Cave Pit Cleared", 127, ["Special"], 126),
    LocationData("SpecialDungeonComplete", "SE Murky Forest Cleared", 128, ["Special"], 128),
    LocationData("SpecialDungeonComplete", "SE Eastern Cave Cleared", 129, ["Special"], 129),
    LocationData("SpecialDungeonComplete", "SE Fortune Ravine Cleared", 132, ["Special"], 130),  # 3 subareas
    LocationData("SpecialDungeonComplete", "SE Barren Valley Cleared", 135, ["Special"], 133),  # 3 subareas
    LocationData("SpecialDungeonComplete", "SE Dark Wasteland Cleared", 136, ["Special"], 136),
    LocationData("SpecialDungeonComplete", "SE Temporal Tower Cleared", 138, ["Special"], 137),  # 2 subareas
    LocationData("SpecialDungeonComplete", "SE Dusk Forest Cleared", 140, ["Special"], 139),  # 2 subareas
    LocationData("SpecialDungeonComplete", "SE Spacial Cliffs Cleared", 141, ["Special"], 141),
    LocationData("SpecialDungeonComplete", "SE Dark Ice Mountain Cleared", 144, ["Special"], 142),  # 3 subareas
    LocationData("SpecialDungeonComplete", "SE Icicle Forest Cleared", 145, ["Special"], 145),
    LocationData("SpecialDungeonComplete", "SE Vast Ice Mountain Cleared", 148, ["Special"], 146),  # 3 subareas
    LocationData("SpecialDungeonComplete", "SE Southern Jungle Cleared", 149, ["Special"], 149),
    LocationData("SpecialDungeonComplete", "SE Boulder Quarry Cleared", 152, ["Special"], 150),  # 3 subareas
    LocationData("SpecialDungeonComplete", "SE Right Cave Path Cleared", 153, ["Special"], 153),
    LocationData("SpecialDungeonComplete", "SE Left Cave Path Cleared", 154, ["Special"], 154),
    LocationData("SpecialDungeonComplete", "SE Limestone Cavern Cleared", 157, ["Special"], 155),  # 3 subareas
    LocationData("SpecialDungeonComplete", "SE Upper Spring Cave Cleared", 159, ["Special"], 158),  # 7 subareas
    LocationData("SpecialDungeonComplete", "SE Middle Spring Cave Cleared", 161, ["Special"], 160),  # 7 subareas
    LocationData("SpecialDungeonComplete", "SE Spring Cave Pit Cleared", 164, ["Special"], 162),  # 7 subareas
    LocationData("EarlyDungeonComplete", "Star Cave Cleared", 174, ["Mission", "Early"], 174),
    # Dojo Dungeons
    LocationData("DojoDungeonComplete", "Dojo Normal/Fly Maze Cleared", 180, ["Dojo"], 180),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Dark/Fire Maze Cleared", 181, ["Dojo"], 181),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Rock/Water Maze Cleared", 182, ["Dojo"], 182),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Grass Maze Cleared", 183, ["Dojo"], 183),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Elec/Steel Maze Cleared", 184, ["Dojo"], 184),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Ice/Ground Maze Cleared", 185, ["Dojo"], 185),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Fight/Psych Maze Cleared", 186, ["Dojo"], 186),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Poison/Bug Maze Cleared", 187, ["Dojo"], 187),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Dragon Maze Cleared", 188, ["Dojo"], 188),  # 7 subareas
    LocationData("DojoDungeonComplete", "Dojo Ghost Maze Cleared", 189, ["Dojo"], 189),  # 7 subareas
    LocationData("RuleDungeonComplete", "Dojo Final Maze Cleared", 191, ["Rule"], 191),  # 7 subareas
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 1", 900, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 2", 901, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 3", 902, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 4", 903, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 5", 904, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 6", 905, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 7", 906, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 8", 907, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 9", 908, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 10", 909, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 11", 910, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 12", 911, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 13", 912, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 14", 913, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 15", 914, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 16", 915, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 17", 916, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 18", 917, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 19", 918, ["Spinda"]),
    LocationData("SpindaDrinkEvent", "Spinda Drink Event 20", 919, ["Spinda"]),
    LocationData("SpindaDrink", "Spinda Drink 1", 920, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 2", 921, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 3", 922, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 4", 923, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 5", 924, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 6", 925, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 7", 926, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 8", 927, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 9", 928, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 10", 929, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 11", 930, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 12", 931, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 13", 932, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 14", 933, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 15", 934, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 16", 935, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 17", 936, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 18", 937, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 19", 938, ["SpindaDrink"]),
    LocationData("SpindaDrink", "Spinda Drink 20", 939, ["SpindaDrink"]),
    LocationData("Event", "Final Boss", 999,),
    # generic checks, right now just bag upgrades
    # LocationData("ProgressiveBagUpgrade", 0, "Progressive Bag loc 1", 300, 0),
    # LocationData("ProgressiveBagUpgrade", 0, "Progressive Bag loc 2", 301, 0),
    # LocationData("ProgressiveBagUpgrade", 0, "Progressive Bag loc 3", 302, 0),
    # LocationData("ProgressiveBagUpgrade", 0, "Progressive Bag loc 4", 303, 0),
    # LocationData("ProgressiveBagUpgrade", 0, "Progressive Bag loc 5", 304, 0),
    # LocationData("SEDungeonUnlock", 0, "Bidoof's Wish Location", 305, 0),
    # LocationData("SEDungeonUnlock", 0, "Igglybuff the Prodigy Location", 306, 0),
    # LocationData("SEDungeonUnlock", 0, 'Today\'s "Oh My Gosh" Location', 307, 0),
    # LocationData("SEDungeonUnlock", 0, "Here Comes Team Charm! Location", 308, 0),
    # LocationData("SEDungeonUnlock", 0, "In the Future of Darkness Location", 309, 0),
    # LocationData("ShopItem", 0, "Shop Item 1", 310, 0),
    # LocationData("ShopItem", 0, "Shop Item 2", 311, 0),
    # LocationData("ShopItem", 0, "Shop Item 3", 312, 0),
    # LocationData("ShopItem", 0, "Shop Item 4", 313, 0),
    # LocationData("ShopItem", 0, "Shop Item 5", 314, 0),
    # LocationData("ShopItem", 0, "Shop Item 6", 315, 0),
    # LocationData("ShopItem", 0, "Shop Item 7", 316, 0),
    # LocationData("ShopItem", 0, "Shop Item 8", 317, 0),
    # LocationData("ShopItem", 0, "Shop Item 9", 318, 0),
    # LocationData("ShopItem", 0, "Shop Item 10", 319, 0),
    # LocationData("SEDungeonUnlock", 0, "Team Name", 427, 0),
    # LocationData("Manaphy", 0, "Manaphy Egg Hatch", 320, 0),
    # LocationData("Manaphy", 0, "Manaphy Fed", 321, 0),
    # LocationData("Manaphy", 0, "Manaphy Healed", 322, 0),
    # LocationData("Manaphy", 0, "Manaphy Join Team", 323, 0),
    # LocationData("Manaphy", 0, "Manaphy Leads To Marine Resort", 324, 0),
    # LocationData("SecretRank", 0, "SecretRank", 347, 0),
    # LocationData("Legendary", 0, "Recruit Uxie", 325, 0),
    # LocationData("Legendary", 0, "Recruit Mesprit", 326, 0),
    # LocationData("Legendary", 0, "Recruit Azelf", 327, 0),
    # LocationData("Legendary", 0, "Recruit Dialga", 328, 0),
    # LocationData("Legendary", 0, "Recruit Phione", 329, 0),
    # LocationData("Legendary", 0, "Recruit Palkia", 330, 0),
    # LocationData("Legendary", 0, "Recruit Kyogre", 332, 0),
    # LocationData("Legendary", 0, "Recruit Groudon", 334, 0),
    # LocationData("Legendary", 0, "Recruit Articuno", 336, 0),
    # LocationData("Legendary", 0, "Recruit Heatran", 338, 0),
    # LocationData("Legendary", 0, "Recruit Giratina", 340, 0),
    # LocationData("Legendary", 0, "Recruit Rayquaza", 342, 0),
    # LocationData("Legendary", 0, "Recruit Mew", 344, 0),
    # LocationData("Legendary", 0, "Recruit Cresselia", 345, 0),
    # LocationData("Legendary", 0, "Recruit Shaymin", 346, 0),
    # LocationData("Instrument", 0, "Get Aqua-Monica", 331, 0),
    # LocationData("Instrument", 0, "Get Terra Cymbal", 333, 0),
    # LocationData("Instrument", 0, "Get Icy Flute", 335, 0),
    # LocationData("Instrument", 0, "Get Fiery Drum", 337, 0),
    # LocationData("Instrument", 0, "Get Rock Horn", 339, 0),
    # LocationData("Instrument", 0, "Get Sky Melodica", 341, 0),
    # LocationData("Instrument", 0, "Get Grass Cornet", 343, 0),
    *subx_location_list,
    *pokemon_location_list
]


location_dict_by_id: dict[int, LocationData] = {location.id: location for location in eos_location_table}
location_table: dict[str, LocationData] = {location.name: location for location in eos_location_table}

location_table.update(subx_location_dict)
location_table.update(pokemon_location_dict)

location_table_by_groups = get_location_table_by_groups()

location_dict_by_start_id: dict[int, LocationData] = {
    location.dungeon_start_id: location for location in eos_location_table if location.dungeon_start_id != -1
}

mission_location_table = get_mission_location_table()

expanded_eos_location_table: list[LocationData] = []
expanded_eos_location_table.extend(eos_location_table)
# expanded_eos_location_table.extend(subx_location_list)
expanded_eos_location_table.extend(mission_location_table)
