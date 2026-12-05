from dataclasses import dataclass

from Options import (
    Choice,
    # DeathLink,
    DefaultOnToggle,
    NamedRange,
    OptionSet,
    PerGameCommonOptions,
    Range,
    StartInventoryPool,
    Toggle,
    OptionCounter,
)


class Goal(Choice):
    """Change the desired goal to complete the game
    Dialga - Get X relic fragment shards to unlock hidden land. Find Temporal Tower location
            then go through hidden land via Lapras on the beach to beat dialga
    Darkrai - Beat Dialga (all the same requirements), then get X instruments to unlock Dark Crater"""

    display_name = "Goal"
    option_dialga = 0
    option_darkrai = 1
    default = 0


class FragmentShards(NamedRange):
    """How many Relic Fragment Shards should be required in the game (Macguffins)
    that you must get to unlock Hidden Land"""

    range_start = 4
    range_end = 15
    special_range_names: dict[str, int] = {"easy": 4, "normal": 6, "hard": 8, "extreme": 10}
    default = 6


class ExtraShards(NamedRange):
    """How many total Fragment Shards should be in the game?
    If the total shards is less than required shards, the total shard amount is equal to the required shard amount"""

    range_start = 0
    range_end = 20
    special_range_names: dict[str, int] = {"easy": 16, "normal": 12, "hard": 8, "extreme": 0}
    default = 12


class RequiredInstruments(NamedRange):
    """How many Instruments should be required in the game (Macguffins)
    that you must get to unlock Dark Crater if victory condition is Darkrai
    Instruments are not added to the item pool if the goal is Dialga"""

    range_start = 4
    range_end = 15
    special_range_names: dict[str, int] = {"easy": 4, "normal": 6, "hard": 8, "extreme": 10}
    default = 6


class ExtraInstruments(NamedRange):
    """How many total Instruments should be in the game?
    If the total instruments is less than required instruments,
     the total instrument amount is equal to the required instrument amount"""

    range_start = 0
    range_end = 20
    special_range_names: dict[str, int] = {"easy": 16, "normal": 12, "hard": 8, "extreme": 0}
    default = 12


class EarlyMissionChecks(NamedRange):
    """How many Missions per dungeon pre dialga should be checks?
    0 equals missions are not checks"""

    range_start = 0
    range_end = 31
    special_range_names: dict[str, int] = {"off": 0, "some": 4, "lots": 10, "insanity": 31}
    default = 4


class LateMissionChecks(NamedRange):
    """How many Missions per dungeon post-dialga (including Hidden Land
    and Temporal Tower) should be checks? 0 equals missions are not checks"""

    range_start = 0
    range_end = 31
    special_range_names: dict[str, int] = {"off": 0, "some": 4, "lots": 10, "insanity": 31}
    default = 4


class EarlyOutlawChecks(NamedRange):
    """How many outlaws per dungeon pre dialga should be checks?
    0 equals outlaws are not checks"""

    range_start = 0
    range_end = 31
    special_range_names: dict[str, int] = {"off": 0, "some": 2, "lots": 10, "insanity": 31}
    default = 2


class LateOutlawChecks(NamedRange):
    """How many Missions per dungeon post-dialga (including Hidden Land
    and Temporal Tower) should be checks? 0 equals outlaws are not checks"""

    range_start = 0
    range_end = 31
    special_range_names: dict[str, int] = {"off": 0, "some": 2, "lots": 10, "insanity": 31}
    default = 2


class SpindaDrinkEvents(NamedRange):
    """How many drink events should be checks?"""

    default_name = "Spinda Drink Events"
    range_start = 0
    range_end = 20
    special_range_names: dict[str, int] = {"few": 5, "some": 10, "lots": 15, "all": 20}
    default = 5


class SpindaBasicDrinks(NamedRange):
    """How many Spinda Drinks should be checks?"""

    display_name = "Spinda Drinks"
    range_start = 0
    range_end = 20
    special_range_names: dict[str, int] = {"few": 5, "some": 10, "lots": 15, "all": 20}
    default = 5


class StartWithBag(DefaultOnToggle):
    """Start with bag? If False all bag upgrades will be randomized in the game.
    If true, you will get one bag upgrade (16 slots) and the rest will be randomized"""

    display_name = "Start with Bag?"


class Recruitment(DefaultOnToggle):
    """Start with recruitment enabled?
    If false, recruitment will be an item available in game"""

    display_name = "Recruitment Enable"


class RecruitmentEvolution(DefaultOnToggle):
    """Start with Recruitment Evolution Enabled?
    If false, evolution will be an item available in game"""

    display_name = "Recruitment Evolution Enable"


class HeroEvolution(DefaultOnToggle):
    """Start with Hero/Partner Evolution Enabled?
    If false, hero evolution will be an item available in game.
    Note: hero evolution does nothing until recruitment
    evolution has been unlocked"""

    display_name = "Partner/Hero Evolution Enable"


class FullTeamFormationControl(DefaultOnToggle):
    """Start with full team formation control?
    If false, full team formation control will be an item
    available in game"""

    display_name = "Formation Control Enable"


class RecruitmentSensor(DefaultOnToggle):
    """Start with recruitment sensor enabled?
    If false, recruitment sensor will be an item in your game"""

    display_name = "Recruitment Sensor Enable"


class LevelScaling(Choice):
    """Allow for dungeons to scale to the highest level of your party members?
    This will not scale bosses at the end of dungeons, also will not scale Outlaws
    Adjust enemies levels to match the highest party level so you won't have to grind as much.
    Off: Enemy levels are vanilla.
    Easy: Enemies will be bumped down to the highest party level if they're above it.
    Difficult: Enemies will be bumped either down or up to match the party level regardless of their vanilla level
    Regardless of your choice, bosses at the end of dungeons will NOT scale."""

    display_name = "Level Scaling"
    option_off = 0
    option_easy = 1
    option_difficult = 2
    default = 1


class GuestScaling(DefaultOnToggle):
    """Makes the dungeon guests (Bidoof in Cragy Coast, Grovyle in Hidden Land, etc.) scale to your party level
    Does nothing if Level scaling is off"""

    display_name = "Guest Scaling"


class StarterOption(Choice):
    """How would you like your starter and partner to be chosen?
    Vanilla: You do the quiz and are stuck with what the quiz gives you. Choose your partner as normal
    Random: Both your MC and partner will be completely random. This means they can be the same type
            WARNING: game is not balanced for same type team, use at your own risk (until we fix typesanity)
    Override: Do the quiz, but you can override the hero it gives you. Choose your partner as normal
    Choose: Skip the quiz and go straight to choosing your starter and partner
    For both Choose and Override you will be able to pick partner exclusive pokemon for your starter as well as gender
    exclusive pokemon regardless of gender"""

    display_name = "Starter Choice Option"
    option_vanilla = 0
    option_random_starter = 1
    option_override = 2
    option_choose = 3
    default = 2


class TypeSanity(Toggle):
    """Allow for your partner to share a type with your main character
    WARNING: The game is not balanced around this, and we have not done anything to change that.
    Use at your own risk
    """

    display_name = "Type Sanity"


class SpecialEpisodeSanity(Toggle):
    """Start the game with one of the special episodes and NOT the main game.
    Unlock the main game through an item
    Overridden by Excluding Special Episodes"""

    display_name = "Special Episode Sanity"


class ExcludeSpecialEpisodes(Toggle):
    """No special episode items will be added to the game
    Overrides Special Episode Sanity"""

    display_name = "Exclude Special Episodes"


class IqScaling(Range):
    """Do you want to scale IQ to gain IQ faster? What rate? (1x, 2x, 3x, etc.)
    WARNING: 0x WILL NOT GIVE YOU ANY IQ. USE AT YOUR OWN RISK
    """

    display_name = "IQ Scaling"
    range_start = 0
    range_end = 15
    default = 2


class XpScaling(Range):
    """Do you want to scale XP to gain XP faster? What rate? (1x, 2x, 3x, etc.)
    WARNING: 0x WILL NOT GIVE YOU ANY XP. USE AT YOUR OWN RISK
    """

    display_name = "XP Scaling"
    range_start = 0
    range_end = 15
    default = 2


class SkyPeakType(Choice):
    """How do you want sky peak to work?
    1: Progressive (unlock dungeons sequentially when you pick up a sky peak item)
    2. All Random (unlock sky peak dungeons completely at random based on which sky peak item you pick up)
    3: All unlocked from one item (there will be one sky peak item that unlocks all sky peak checks)"""

    display_name = "Sky Peak Type"
    option_progressive = 1
    option_all_random = 2
    option_unlock_all = 3
    default = 1


class DojoDungeons(NamedRange):
    """How many dojo dungeons should be accessible at start?"""

    display_name = "Dojo Dungeons Randomized"
    range_start = 0
    range_end = 10
    special_range_names: dict[str, int] = {
        "all_open": 10,
        "all_random": 0,
        "start_with_three": 3,
        "start_with_one": 1,
    }
    default = 3


class LegendariesInPool(Range):
    """How many Legendary Pokemon should be in the item pool for you to recruit?
    The Legendary will only come post-dialga if you get it early
    Legendaries are disabled if you are going for a dialga goal
    """

    display_name = "Legendaries in Item Pool"
    range_start = 0
    range_end = 21
    default = 3


class AllowedLegendaries(OptionSet):
    """Set which Legendaries will be available for the item pool as recruits.
    NOTE: Legendaries normally found in dungeons are not yet randomized.
    This only includes Legendary recruits at the ends of dungeons
    """

    display_name = "Allowed Legendary Recruits"
    valid_keys: list[str] = [
        "Regirock",
        "Regice",
        "Registeel",
        "Groudon",
        "Uxie",
        "Mesprit",
        "Azelf",
        "Dialga",
        "Palkia",
        "Regigigas",
        "Giratina",
        "Celebi",
        "Articuno",
        "Heatran",
        "Primal Dialga",
        "Mew",
        "Phione",
        "Cresselia",
        "Rayquaza",
        "Kyogre",
        "Shaymin",
    ]
    default = valid_keys.copy()


class DeathLink(Toggle):
    """When you die, everyone who enabled death link dies. Of course, the reverse is true too.
    If you are revived by a Reviver Seed, a deathlink is not sent"""
    display_name = "Death Link"
    rich_text_doc = True


class DeathlinkType(Toggle):
    """What type of deathlink do you want? (This only applies to incoming deaths)
    False - will kill you even if you have reviver seeds
    True -  If you have a reviver seed, it will be used to save you from a deathlink"""
    display_name = "Deathlink Type"


class AllowTraps(Choice):
    """Would you like to allow traps in the filler items of the game?
    0: No traps allowed
    1: regular traps allowed, nothing too crazy
    2: mean traps allowed (possibility of getting two traps at the same time *unown sentry duty*)
    MEAN TRAPS NOT CURRENTLY IMPLEMENTED CURRENTLY 1 AND 2 DO THE SAME THING WHICH IS JUST ENABLE TRAPS"""

    display_name = "Allow Traps"
    option_disabled = 0
    option_regular = 1
    option_mean = 2


class InvisibleTraps(Toggle):
    """Make all traps invisible so when they come in from the client you don't know what happens until you get the trap
    activated
    NOT YET IMPLEMENTED"""

    display_name = "Invisible Traps"


class TrapPercentage(Range):
    """What percentage of filler items should be traps? Range from 0 to 100 (affected by allowed traps)"""

    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 20


class CursedAegisCave(Toggle):
    """Do you want Aegis cave to logically require you to beat a regi you don't have a seal for?"""

    display_name = "Cursed Aegis Cave"


class LongLocationsInclusion(Toggle):
    """Include Rule dungeons, clearing all dojos, final dojo, ludicolo dance,
    and duskull bank checks over 20k in logic"""

    display_name = "Long Locations"


class EarlyMissionFloors(DefaultOnToggle):
    """Allow missions to start on floor 2 of dungeons instead on (floors/2)"""

    display_name = "Mission on Early Floors"


class MoveShortcutMenu(DefaultOnToggle):
    """Enable the Move Shortcut Menu by holding (default L button)
    Disabling this current is not implemented ROMSide"""

    display_name = "Move Shortcut Menu"


class MaxRequiredRank(Choice):
    """What is the maximum required rank you want to be logically necessary
    If your goal is dialga and your max rank is above master rank, your max will be set to master rank
    Ranks will still be included in your game, just any logically collectable ones will be forced filler"""

    display_name = "Max Required Rank"
    option_disabled = 0
    option_bronze = 1
    option_silver = 2
    option_gold = 3
    option_diamond = 4
    option_super = 5
    option_ultra = 6
    option_hyper = 7
    option_master = 8
    option_master_1star = 9
    option_master_2star = 10
    option_master_3star = 11
    option_guildmaster = 12


class RecruitSanity(Toggle):
    """Adds checks for each recruitable pokemon
    If enabled all legendaries will be in the pool and progressive for darkrai goal
    Recruit Sensor becomes a progressive item
    Recruitment becomes a progressive item
    Friend boost items become progressive"""

    display_name = "Recruit Sanity"


class RecruitEvolution(Toggle):
    """If on it is assumed that if a pokemon pre evolution is in logic
    This ties into required story progress for levels
    Recruit Evolution becomes a progressive item
    Luminous Spring becomes a progressive item"""

    display_name = "Evolution Logically Required"


class RecruitLongLocations(Toggle):
    """includes kecleon
    Includes Secret Slab/Mystery Part pokemon
    Includes challenge pokemon
    includes longer location recruits if also enables
    includes fast friend in logic if post game has been reached
    includes level 99-100"""

    display_name = "Long Recruit Location"


class RecruitPercentageRequired(Choice):
    """Sets the minimum recruit rate for something to be in logic
    Easy requires the recruit rate to be 17.5%
    Normal requires the recruit rate to be 12.5%
    Hard requires the recruit rate to be 5%
    Extreme requires the recruit rate to be 0.1%"""

    display_name = "Minimum Recruit Rate Required"
    option_easy = 0
    option_normal = 1
    option_hard = 2
    option_extreme = 3
    default = 1
    

class RecruitProgressiveFriendItems(Choice):
    """Sets if friend items should be progressive item or individual items in the pool"""

    display_name = "Progressive Friend Items"
    option_all_random = 0
    option_progressive = 1


class ItemPool(OptionSet):
    """This allows you to chose which categories of items you want as filler items
    Useful food: Includes food items that restore stamina as well as max elixers and useful berries
    Filler food: Includes food item that are rarely useful but might have some nieches
    Vitamis and gummies: Includes all vitamin items and gummies
    Useful seeds: Includes all high impact seed items that can save the player in a pinch
    Filler seeds: Includes less useful seed items and ones that may have negative effects (not inlcluding lookalike items)
    Useful orbs: Includes orbs that can regularly be used throughout a dungeon playthrough
    Filler orbs: Includes orbs that have very nieche uses and are usually not very useful
    Useful TMs: Includes useful damaging TMs that if able to be taught can be useful
    Filler TMs: Uncludes less useful moves such as moves with large drawback or status moves
    Lookalike: Includes all lookalike items
    Useful held items: Includes strong held items that may see some use across an archiplego run
    Filler held items: Includes less useful held items or held items that are too nieche to be useful commonly
    Evolution items: Includes all evolution items such as stones and link cables
    Throw items: Includes items that deal damage when thrown such as geo pebble
    Money: Includes money into the pool as filler items
    Misc items: A bunch of smaller category of items such as recycle, prize tickets and other small event items
    Box: This includes a lot of other items from all categories however all hidden in boxes
    *** If the list is empty, all filler slots will be filled with an "empty" item
    """
    display_name = "Item pool"
    default = ["Useful food", "Filler food", "Vitamis and gummies", "Useful seeds", "Filler seeds", "Useful orbs", "Filler orbs", "Useful TMs", "Filler TMs", "Lookalike", "Useful held items", "Filler held items", "Evolution items", "Throw items", "Money", "Misc items", "Box"]
    valid_keys = ["Useful food", "Filler food", "Vitamis and gummies", "Useful seeds", "Filler seeds", "Useful orbs", "Filler orbs", "Useful TMs", "Filler TMs", "Lookalike", "Useful held items", "Filler held items", "Evolution items", "Throw items", "Money", "Misc items", "Box"]


class TrapWeights(OptionCounter):
    """Lets you change trap weights and chose which ones are in the item pool
    Inspiration Strikes!: Forces you to rename your team
    Get Unowned!: Makes all text unown for a day resets upon sleeping (some actions may not be available while active)
    Sentry Duty!: Forces you to take on the sentry duty
    Touch Grass: Makes you take a moment to look at the nice scenary 
    Poké x-1000: makes you lose 1000 Poké from your inventory
    Dungeon: Includes multiple lookalike dungeons in to the pool (the weight will be split between them)
    DungeonTrap: Includes a bunch of smaller traps that can occur during a dungeon (the weight will be split between them)
    *** If all trap weights are set to 0 and the trap percentage option is non-zero,
        "empty" items will be placed in the trap slots instead
    """
    display_name = "Trap Weights"
    min = 0
    max = 100
    default = {
        "Inspiration Strikes!": 20,
        "Get Unowned!": 20,
        "Nap Time!": 20,
        "Sentry Duty!": 20,
        "Touch Grass": 20,
        "Poké x-1000": 20,
        "Dungeon": 20,
        "DungeonTrap": 20
    }


@dataclass
class EOSOptions(PerGameCommonOptions):
    start_inventory_from_pool: StartInventoryPool
    goal: Goal
    required_fragments: FragmentShards
    total_shards: ExtraShards
    req_instruments: RequiredInstruments
    total_instruments: ExtraInstruments
    recruit: Recruitment
    recruit_evo: RecruitmentEvolution
    team_form: FullTeamFormationControl
    recruit_sensor: RecruitmentSensor
    hero_evolution: HeroEvolution
    bag_on_start: StartWithBag
    dojo_dungeons: DojoDungeons
    early_mission_checks: EarlyMissionChecks
    late_mission_checks: LateMissionChecks
    early_outlaw_checks: EarlyOutlawChecks
    late_outlaw_checks: LateOutlawChecks
    type_sanity: TypeSanity
    starter_option: StarterOption
    iq_scaling: IqScaling
    xp_scaling: XpScaling
    level_scale: LevelScaling
    guest_scaling: GuestScaling
    deathlink: DeathLink
    deathlink_type: DeathlinkType
    legendaries: LegendariesInPool
    allowed_legendaries: AllowedLegendaries
    special_episode_sanity: SpecialEpisodeSanity
    exclude_special: ExcludeSpecialEpisodes
    sky_peak_type: SkyPeakType
    allow_traps: AllowTraps
    invisible_traps: InvisibleTraps
    trap_percent: TrapPercentage
    long_location: LongLocationsInclusion
    cursed_aegis_cave: CursedAegisCave
    early_mission_floors: EarlyMissionFloors
    move_shortcuts: MoveShortcutMenu
    spinda_drinks: SpindaBasicDrinks
    drink_events: SpindaDrinkEvents
    max_rank: MaxRequiredRank

    recruit_sanity: RecruitSanity
    recruit_sanity_evolution: RecruitEvolution
    recruit_sanity_long_location: RecruitLongLocations
    recruit_sanity_difficulty: RecruitPercentageRequired
    recruit_sanity_progressive_friend_items: RecruitProgressiveFriendItems
    # recruit_sanity_progressive_evolution: RecruitProgressiveEvolution

    item_pool: ItemPool
    trap_weights: TrapWeights


option_name_to_value_dict = {
            "Goal": "goal",
            "ServerVersion": "game_version",
            "BagOnStart": "bag_on_start",
            "Recruitment": "recruit",
            "TeamFormation": "team_form",
            "LevelScaling": "level_scale",
            "RecruitmentEvolution": "recruit_evo",
            "DojoDungeonsRandomization": "dojo_dungeons",
            "ShardFragmentAmount": "required_fragments",
            "ExtraShardsAmount": "total_shards",
            "EarlyMissionsAmount": "early_mission_checks",
            "EarlyOutlawsAmount": "early_outlaw_checks",
            "LateMissionsAmount": "late_mission_checks",
            "LateOutlawsAmount": "late_outlaw_checks",
            "TypeSanity": "type_sanity",
            "StarterOption": "starter_option",
            "IQScaling": "iq_scaling",
            "XPScaling": "xp_scaling",
            "RequiredInstruments": "req_instruments",
            "ExtraInstruments": "total_instruments",
            "HeroEvolution": "hero_evolution",
            "Deathlink": "deathlink",
            "DeathlinkType": "deathlink_type",
            "LegendaryAmount": "legendaries",
            "AllowedLegendaries": "allowed_legendaries",
            "SkyPeakType": "sky_peak_type",
            "SpecialEpisodeSanity": "special_episode_sanity",
            "HintLocationList": "dimensional_scream_list_ints",
            "TrapsAllowed": "allow_traps",
            "InvisibleTraps": "invisible_traps",
            "TrapPercentage": "trap_percent",
            "LongLocations": "long_location",
            "CursedAegisCave": "cursed_aegis_cave",
            "DrinkEvents": "drink_events",
            "SpindaDrinks": "spinda_drinks",
            "ExcludeSpecial": "exclude_special",
            "AllowMissionsEarly": "early_mission_floors",
            "MaxRank": "max_rank",
            "GuestScaling": "guest_scaling",
            "MoveShortcuts": "move_shortcuts",
            "StartInventoryFromPool": "start_inventory_from_pool",
            "RecruitSanity": "recruit_sanity",
            "RecruitEvolution": "recruit_sanity_evolution",
            "RecruitLongLocations": "recruit_sanity_long_location",
            "RecruitPercentageRequired": "recruit_sanity_difficulty",
            "RecruitProgressiveFriendItems": "recruit_sanity_progressive_friend_items",
            # "RecruitProgressiveEvolution": "recruit_sanity_progressive_evolution",
            "RecruitmentSensor": "recruit_sensor",
            "ItemPool": "item_pool",
            "TrapWeights": "trap_weights"
    }
